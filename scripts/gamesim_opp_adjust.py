"""Opponent-adjusted team factors (docs/gamesim_opp_adjust_preregistration.md, Amendment 1). Modes:
  explore <cache dir>   seasons 2015-2021 (2015-2016 history), scored 2017-2021; picks the construction and lambda per target; writes data/backtests/gamesim_oppadj_explore.json
  confirm <cache dir>   2022-2025, once, with everything frozen from explore; refuses to run if its output exists; NOT to be run without Will's go.
Usage: PYTHONPATH=src python scripts/gamesim_opp_adjust.py explore|confirm <nflverse cache dir>"""
import json
import multiprocessing as mp
import sys
from statistics import NormalDist

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import inputs_test as IT, opp_adjust as OA, teams as TM

BT = config.ROOT / "data" / "backtests"
EXPLORE, CONFIRM = [2017, 2018, 2019, 2020, 2021], [2022, 2023, 2024, 2025]
HOLM_TAIL = 0.05 / 2 / 2          # first Holm step in the family of 2 primary arms, two-sided
MODES = ["seq", "joint"]
G = {}


def load(d, last):
    pbp = pl.concat([pl.read_parquet(f"{d}/pbp_{s}.parquet") for s in range(2015, last + 1)], how="diagonal_relaxed")
    T = json.loads((BT / "gamesim_league.json").read_text())
    k = json.loads((BT / "gamesim_constants.json").read_text())
    return TM.game_stats(pbp, T), k["league"]


def _task(a):
    mode, cfg, lam, placebo = a
    st = {}
    fac = OA.factors_adj(G["gs"], G["lg"], float(cfg[0]), float(cfg[1]), float(cfg[2]), lam, mode, placebo, st)
    return a, IT.losses(G["gs"], fac, G["lg"]), st.get("joint_passes")


def settings():
    return {"base": {t: IT.BASE for t in IT.TARGETS}, "partA": TM.part_a_settings()}


def _init(gs, lg):
    G.update(gs=gs, lg=lg)


def run_all(tasks):
    # polars deadlocks in forked workers, so workers are spawned and each loads the data itself
    with mp.get_context("spawn").Pool(4, initializer=_init, initargs=(G["gs"], G["lg"])) as p:
        return {a: (L, ps) for a, L, ps in p.imap_unordered(_task, tasks)}


def unadj(gs, lg, cfgs):
    return {c: IT.losses(gs, TM.factors(gs, lg, float(c[0]), float(c[1]), float(c[2])), lg) for c in cfgs}


def pick_lambda(tot, cfg_of, lams):
    """tot {(cfg, lam): {target: loss}} -> {target: lam with the lowest loss at cfg_of[target]} (ties to the smaller lam)."""
    return {t: min(sorted(lams), key=lambda l: tot[(tuple(cfg_of[t]), l)][t]) for t in OA.TARGETS6}


def compose(Ls, cfg_of, lam_of, base_Ls):
    """Adjusted per-target losses (Ls {(cfg, lam): DF}) vs unadjusted at the same settings (base_Ls {cfg: DF}). proe is unchanged by construction."""
    by = {}
    cmap = {}
    for t in IT.TARGETS:
        cfg = tuple(cfg_of[t])
        if t in OA.TARGETS6 and lam_of[t] > 0:
            key = ("adj", cfg, lam_of[t]); by[key] = Ls[(cfg, lam_of[t])]
        else:
            key = ("un", cfg); by[key] = base_Ls[cfg]
        cmap[t] = key
    new = IT.assemble(by, cmap)
    ucfg = {t: ("un", tuple(cfg_of[t])) for t in IT.TARGETS}
    old = IT.assemble({("un", tuple(cfg_of[t])): base_Ls[tuple(cfg_of[t])] for t in IT.TARGETS}, ucfg)
    return new, old


def spread(gs, lg, seasons):
    """D5: SD across team-seasons of the average opponent factor faced (unadjusted baseline factors, weeks 2-18), per target; offense side (opponent defense factors) and defense side."""
    fac = TM.factors(gs, lg, 8.0, 8.0, 0.7)
    x = gs.select("season", "week", "game_id", "team", "opp").join(fac.select("game_id", pl.col("team").alias("opp"), *[c for c in fac.columns if c[0] in "od" and c != "opp"]),
                                                                   on=["game_id", "opp"], how="inner")
    x = x.filter(pl.col("season").is_in(seasons), pl.col("week") >= 2, pl.col("week") <= 18)
    out = {}
    for t in OA.TARGETS6:
        for side, col in (("offense_faces_opp_defense", "d" + t), ("defense_faces_opp_offense", "o" + t)):
            m = x.group_by("season", "team").agg(pl.col(col).mean().alias("m"))
            out[f"{t}:{side}"] = float(m["m"].std())
    return out


def explore(d):
    gs, lg = load(d, 2021)
    G.update(gs=gs, lg=lg, d=d, last=2021)
    S = settings()
    cfgs = sorted({tuple(c) for s in S.values() for c in s.values()})
    lams = OA.LAMBDA_GRID
    base_Ls = unadj(gs, lg, cfgs)
    res = {m: run_all([(m, c, l, False) for c in cfgs for l in lams if l > 0]) for m in MODES}
    out = {"cfgs": [list(c) for c in cfgs], "selection": {}, "explore": {}, "joint_passes_max": {}}
    for m in MODES:
        Ls = {(a[1], a[2]): v[0] for a, v in res[m].items()}
        out["joint_passes_max"][m] = max((p[0] for v in res[m].values() for p in (v[1] or [])), default=None)
        tot = {(c, 0.0): IT.total_loss(base_Ls[c], EXPLORE) for c in cfgs}
        tot.update({k: IT.total_loss(L, EXPLORE) for k, L in Ls.items()})
        out["selection"][m] = {}
        for name, cfg_of in S.items():
            lam_of = pick_lambda(tot, cfg_of, lams)
            new, old = compose(Ls, cfg_of, lam_of, base_Ls)
            iv = OA.cluster_pct_interval6(new, old, EXPLORE, HOLM_TAIL)
            full = {t: 1.0 for t in OA.TARGETS6}
            nf, of = compose(Ls, cfg_of, full, base_Ls)
            out["selection"][m][name] = {"lambda": lam_of}
            out["explore"][f"{m}:{name}"] = {"selected": iv, "lambda1": OA.cluster_pct_interval6(nf, of, EXPLORE, 0.025)}
    # construction: lower explore mean % change at baseline settings (ties to seq)
    sq, jt = (out["explore"][f"{m}:base"]["selected"]["mean"] for m in MODES)
    chosen = "joint" if jt < sq else "seq"
    out["construction"] = chosen
    # placebo (D4) and schedule spread (D5) for the chosen construction with its selected lambdas
    pres = {}
    for name, cfg_of in S.items():
        lam_of = out["selection"][chosen][name]["lambda"]
        tasks = sorted({(chosen, tuple(cfg_of[t]), lam_of[t], True) for t in OA.TARGETS6 if lam_of[t] > 0})
        pr = run_all(tasks) if tasks else {}
        Ls = {(a[1], a[2]): v[0] for a, v in pr.items()}
        new, old = compose(Ls, cfg_of, lam_of, base_Ls)
        pres[name] = OA.cluster_pct_interval6(new, old, EXPLORE, 0.025)
    out["placebo_explore"] = pres
    out["schedule_spread_explore"] = spread(gs, lg, EXPLORE)
    # power: SE of the explore estimate scaled to the confirm sample (4 seasons x 17 weeks vs 5 x 17), detectable change at the first Holm step with 80% power
    z, z8 = NormalDist().inv_cdf(1 - HOLM_TAIL), NormalDist().inv_cdf(0.8)
    out["power"] = {}
    for name in S:
        se_ex = out["explore"][f"{chosen}:{name}"]["selected"]["boot_se"]
        se_cf = se_ex * (len(EXPLORE) / len(CONFIRM)) ** 0.5
        out["power"][name] = {"se_explore": se_ex, "se_confirm_est": se_cf, "min_detectable_pct_change_80pct": (z + z8) * se_cf, "holm_tail": HOLM_TAIL}
    out["grid_loss"] = {f"{m}|{c}|{l}": IT.total_loss(L, EXPLORE) for m in MODES for (c, l), L in
                        {(a[1], a[2]): v[0] for a, v in res[m].items()}.items()}
    (BT / "gamesim_oppadj_explore.json").write_text(json.dumps(out, indent=1, default=float))
    print("construction chosen:", chosen, {m: out["explore"][f"{m}:base"]["selected"]["mean"] for m in MODES})
    for k, v in out["selection"][chosen].items():
        print(k, v["lambda"], "explore mean % change:", out["explore"][f"{chosen}:{k}"]["selected"]["mean"], "power:", out["power"][k]["min_detectable_pct_change_80pct"])


def confirm(d):
    out_f = BT / "gamesim_oppadj_confirm.json"
    if out_f.exists():
        sys.exit("confirm output exists: the confirm run is spent (docs/gamesim_opp_adjust_preregistration.md)")
    ex = json.loads((BT / "gamesim_oppadj_explore.json").read_text())
    chosen = ex["construction"]
    gs, lg = load(d, 2026)
    G.update(gs=gs, lg=lg, d=d, last=2026)
    S = settings()
    cfgs = sorted({tuple(c) for s in S.values() for c in s.values()})
    base_Ls = unadj(gs, lg, cfgs)
    res = {"construction": chosen, "primary": {}, "descriptive": {}}
    def arm(mode, name, lam_of, placebo=False):
        cfg_of = S[name]
        tasks = sorted({(mode, tuple(cfg_of[t]), lam_of[t], placebo) for t in OA.TARGETS6 if lam_of[t] > 0})
        r = run_all(tasks)
        Ls = {(a[1], a[2]): v[0] for a, v in r.items()}
        return compose(Ls, cfg_of, lam_of, base_Ls)
    for name in ("base", "partA"):
        lam_of = ex["selection"][chosen][name]["lambda"]
        new, old = arm(chosen, name, lam_of)
        res["primary"][name] = {"lambda": lam_of, "result": OA.cluster_pct_interval6(new, old, CONFIRM, HOLM_TAIL),
                                "result_95": OA.cluster_pct_interval6(new, old, CONFIRM, 0.025),
                                "per_season": {str(s): OA.cluster_pct_interval6(new, old, [s], 0.025, reps=2000) for s in CONFIRM},
                                "desc2026_wk2_14": OA.cluster_pct_interval6(new, old, [2026], 0.025, weeks=(2, 14))}
        nf, of = arm(chosen, name, {t: 1.0 for t in OA.TARGETS6})
        res["descriptive"][f"D1_lambda1:{name}"] = OA.cluster_pct_interval6(nf, of, CONFIRM, 0.025)
        npl, opl = arm(chosen, name, lam_of, placebo=True)
        res["descriptive"][f"D4_placebo:{name}"] = OA.cluster_pct_interval6(npl, opl, CONFIRM, 0.025)
        other = [m for m in MODES if m != chosen][0]
        lam_o = ex["selection"][other][name]["lambda"]
        no, oo = arm(other, name, lam_o)
        res["descriptive"][f"unchosen_{other}:{name}"] = OA.cluster_pct_interval6(no, oo, CONFIRM, 0.025)
    res["games_2026_max_week"] = int(gs.filter(pl.col("season") == 2026)["week"].max())
    res["descriptive"]["D5_schedule_spread"] = spread(gs, lg, CONFIRM)
    out_f.write_text(json.dumps(res, indent=1, default=float))
    for name in ("base", "partA"):
        print(name, res["primary"][name]["result"]["mean"], res["primary"][name]["result"]["interval"])


if __name__ == "__main__":
    {"explore": explore, "confirm": confirm}[sys.argv[1]](sys.argv[2])

"""Confirm step of docs/gamesim_wintotal_prior_preregistration.md. Run once (refuses to overwrite its output).
Frozen inputs: data/backtests/wintotal_explore.json (variant and coefficients fitted on 2017-2021 only).
Primary: PA-A, PA-B (Part A loss, 2022-2025 weeks 2-18) and EM-A, EM-B (G2 fair margin, 2022-2025 weeks 1-6); Holm at 0.05 over the four.
Descriptive: D1 (Part A frozen settings), D2 (other variant), D3 (week 1, weeks 2-6, per season, per target), D4 (2025 only; 2026 weeks 2-12), B0.
Usage: PYTHONPATH=src python scripts/wintotal_confirm.py <cache dir> <win_totals.csv> <upstream commit sha>"""
import json
import os
import sys

from pathlib import Path

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import engine as E, inputs_test as IT, run as R, teams as TM, wintotal as WT

BT = config.ROOT / "data" / "backtests"
CONFIRM = [2022, 2023, 2024, 2025]
DRY = os.environ.get("WT_DRYRUN") == "1"     # mechanics check on the explore seasons only: no 2022+ data is loaded, output goes to /tmp
if DRY:
    CONFIRM = [2017, 2018, 2019, 2020, 2021]
LAST = 2021 if DRY else 2026
REPS, SEED = 4000, 7
HOLM_TAILS = [0.05 / (4 - i) / 2 for i in range(4)]


def boot_pct(new, base, seasons, weeks=(2, 18)):
    """Mean over the 7 targets of the percent change in loss with season-week cluster bootstrap draws (same construction as inputs_test.cluster_pct_interval)."""
    keep = (new["season"].is_in(list(seasons)) & (new["week"] >= weeks[0]) & (new["week"] <= weeks[1])).to_numpy()
    cl = new["season"].to_numpy()[keep] * 100 + new["week"].to_numpy()[keep]
    ucl, inv = np.unique(cl, return_inverse=True)
    sn = np.stack([np.bincount(inv, weights=np.nan_to_num(new[t].to_numpy()[keep]), minlength=len(ucl)) for t in IT.TARGETS])
    sb = np.stack([np.bincount(inv, weights=np.nan_to_num(base[t].to_numpy()[keep]), minlength=len(ucl)) for t in IT.TARGETS])

    def pct(a, b):
        return 100.0 * (np.divide(a, b, out=np.ones_like(a, dtype=float), where=b > 0) - 1.0)

    pe = pct(sn.sum(1), sb.sum(1))
    idx = np.random.default_rng(SEED).integers(0, len(ucl), (REPS, len(ucl)))
    est = np.array([pct(sn[:, i].sum(1), sb[:, i].sum(1)) for i in idx])
    return {"point": float(pe.mean()), "per_target": dict(zip(IT.TARGETS, pe.tolist())), "draws": est.mean(1)}


def boot_margin(diff, cl):
    ucl, inv = np.unique(cl, return_inverse=True)
    cs, cw = np.bincount(inv, weights=diff), np.bincount(inv)
    idx = np.random.default_rng(SEED).integers(0, len(ucl), (REPS, len(ucl)))
    return {"point": float(cs.sum() / cw.sum()), "draws": cs[idx].sum(1) / cw[idx].sum(1)}


def interval(draws, tail):
    return [float(np.quantile(draws, tail)), float(np.quantile(draws, 1 - tail))]


def summary(b, better_is_negative):
    """p = one-sided share of draws on the wrong side (0 or the wrong direction), as (count + 1) / (reps + 1); raw share also kept."""
    wrong = (b["draws"] >= 0) if better_is_negative else (b["draws"] <= 0)
    return {"point": b["point"], "interval_95": interval(b["draws"], 0.025), "p_one_sided": float((wrong.sum() + 1) / (REPS + 1)), "wrong_share_raw": float(wrong.mean())}


def holm(tests):
    """tests {name: (p, draws, better_is_negative)}: sort by p, step i uses tail 0.05/(4-i)/2; stop at the first failure."""
    order = sorted(tests, key=lambda n: tests[n][0])
    out, alive = {}, True
    for i, n in enumerate(order):
        p, draws, neg = tests[n]
        lo, hi = interval(draws, HOLM_TAILS[i])
        passed = alive and ((hi < 0) if neg else (lo > 0))
        out[n] = {"step": i + 1, "tail": HOLM_TAILS[i], "interval": [lo, hi], "verdict": "pass" if passed else ("worse" if ((lo > 0) if neg else (hi < 0)) else "inconclusive")}
        alive = alive and passed
    return out


def main(d, csv, sha):
    out_f = Path("/tmp/wintotal_dry.json") if DRY else BT / "wintotal_confirm.json"
    if out_f.exists():
        sys.exit("confirm output exists: the confirm run is spent (docs/gamesim_wintotal_prior_preregistration.md)")
    ex = json.loads((BT / "wintotal_explore.json").read_text())
    assert ex["upstream_commit"] == sha, "win-total file must be the pinned upstream commit"
    variant = ex["variant_choice"]["chosen"]
    coefs = ex["coefficients"]
    k = json.loads((BT / "gamesim_constants.json").read_text())
    T = json.loads((BT / "gamesim_league.json").read_text())
    lg = k["league"]
    wt = WT.load_win_totals(csv)
    if DRY:
        wt = wt.filter(pl.col("season") <= 2021)
    pbp = pl.concat([pl.read_parquet(f"{d}/pbp_{s}.parquet") for s in range(2015, LAST + 1)], how="diagonal_relaxed")
    gs = TM.game_stats(pbp, T)
    teams = sorted(gs["team"].unique().to_list())
    seasons_all = range(2017, LAST + 1)
    base_fac, raw = WT.factors_with_prior(gs, lg, 8.0, 8.0, 0.7)
    base_L = IT.losses(gs, base_fac, lg)
    zv = WT.z_values(wt, variant)

    def arm_fac(arm, zvals, cf, h=8.0, kk=8.0):
        return WT.factors_with_prior(gs, lg, h, kk, 0.7, {s: WT.prior_from_fit(cf, arm, zvals, raw, s, teams) for s in seasons_all})[0]

    facs = {a: arm_fac(a, zv, coefs[a]) for a in ("A", "B", "B0")}
    Ls = {a: IT.losses(gs, f, lg) for a, f in facs.items()}

    # primary Part A
    pa = {a: boot_pct(Ls[a], base_L, CONFIRM) for a in ("A", "B")}
    # primary early-season margin: G2 configuration, 1,000 simulations, seed 101, 2022-2025 weeks 1-6
    sched = pl.read_parquet(f"{d}/schedules.parquet").filter(pl.col("game_type") == "REG", pl.col("season").is_in(CONFIRM), pl.col("week") <= 6,
                                                           pl.col("result").is_not_null())
    games = sched.select("season", "week", "game_id", "home_team", "away_team", "result", (pl.col("location") == "Neutral").alias("neutral"))
    tb = E.Tables(T)
    pbp_c = pbp.filter(pl.col("season") <= min(LAST, 2025))
    kicks, xps = R.kick_pools(pbp_c)
    fair = {}
    for name, fac in (("baseline", base_fac), ("A", facs["A"]), ("B", facs["B"])):
        o, _m = R.simulate_games(games, fac, tb, kicks, xps, k["hfa"], sims=1000, seed=101)
        fair[name] = o.select("game_id", pl.col("fair").alias(name))
    fx = games
    for name in ("baseline", "A", "B"):
        fx = fx.join(fair[name], on="game_id")
    fx.write_parquet(Path("/tmp/wt_dry_fair.parquet") if DRY else BT / "wintotal_confirm_fair.parquet")
    res = fx["result"].to_numpy()
    cl = fx["season"].to_numpy() * 100 + fx["week"].to_numpy()
    em, em_desc = {}, {}
    for a in ("A", "B"):
        diff = np.abs(res - fx["baseline"].to_numpy()) - np.abs(res - fx[a].to_numpy())
        em[a] = boot_margin(diff, cl)
        for lab, msk in (("week1", fx["week"].to_numpy() == 1), ("weeks2_6", fx["week"].to_numpy() >= 2)):
            em_desc[f"{a}_{lab}"] = {"n": int(msk.sum()), "mean": float(diff[msk].mean())}
        em_desc[f"{a}_mae_baseline"] = float(np.abs(res - fx["baseline"].to_numpy()).mean())
        em_desc[f"{a}_mae_arm"] = float(np.abs(res - fx[a].to_numpy()).mean())
    tests = {"PA-A": (summary(pa["A"], True)["p_one_sided"], pa["A"]["draws"], True), "PA-B": (summary(pa["B"], True)["p_one_sided"], pa["B"]["draws"], True),
             "EM-A": (summary(em["A"], False)["p_one_sided"], em["A"]["draws"], False), "EM-B": (summary(em["B"], False)["p_one_sided"], em["B"]["draws"], False)}
    primary = {"PA-A": summary(pa["A"], True), "PA-B": summary(pa["B"], True), "EM-A": summary(em["A"], False), "EM-B": summary(em["B"], False)}
    verdict = holm(tests)
    for n in primary:
        primary[n]["holm"] = verdict[n]
    primary["PA-A"]["per_target"], primary["PA-B"]["per_target"] = pa["A"]["per_target"], pa["B"]["per_target"]

    # descriptive
    desc = {"margin_splits": em_desc, "n_margin_games": int(len(res))}
    for a in ("A", "B", "B0"):
        desc[f"partA_{a}"] = {"week1": summary(boot_pct(Ls[a], base_L, CONFIRM, (1, 1)), True), "weeks2_6": summary(boot_pct(Ls[a], base_L, CONFIRM, (2, 6)), True),
                              "full": summary(boot_pct(Ls[a], base_L, CONFIRM), True),
                              "per_season": {int(s): boot_pct(Ls[a], base_L, [s])["point"] for s in CONFIRM},
                              **({} if DRY else {"season_2025": summary(boot_pct(Ls[a], base_L, [2025]), True),
                                                 "season_2026_weeks_1_12": summary(boot_pct(Ls[a], base_L, [2026], (1, 12)), True),
                                                 "season_2026_weeks_2_12": summary(boot_pct(Ls[a], base_L, [2026], (2, 12)), True)})}
    # D1: Part A frozen per-target settings (h, k, r) for the baseline; the arms use the same (h, k) with their win-total prior
    cfg = {t: tuple(v) for t, v in json.loads((BT / "gamesim_partA_settings.json").read_text())["settings"].items()}
    base_by, arm_by = {}, {a: {} for a in ("A", "B")}
    for c in set(cfg.values()):
        base_by[c] = IT.losses(gs, TM.factors(gs, lg, float(c[0]), float(c[1]), float(c[2])), lg)
        for a in ("A", "B"):
            arm_by[a][c] = IT.losses(gs, arm_fac(a, zv, coefs[a], float(c[0]), float(c[1])), lg)
    base_pa = IT.assemble(base_by, cfg)
    desc["D1_partA_frozen_settings"] = {a: summary(boot_pct(IT.assemble(arm_by[a], cfg), base_pa, CONFIRM), True) for a in ("A", "B")}
    # D2: the variant not chosen, same confirm code; coefficients refit on 2017-2021 by the same code
    other = "z" if variant == "zp" else "zp"
    zo = WT.z_values(wt, other)
    fs = WT.season_factors(gs.filter(pl.col("season") <= 2021), lg)
    d2 = {}
    for a in ("A", "B"):
        cf = WT.fit(WT.build_rows(fs, raw, zo, {2017, 2018, 2019, 2020, 2021}), a)
        d2[a] = summary(boot_pct(IT.losses(gs, arm_fac(a, zo, cf), lg), base_L, CONFIRM), True)
    desc["D2_other_variant"] = {"variant": other, **d2}
    out = {"upstream_commit": sha, "variant": variant, "primary": primary, "descriptive": desc,
           "note": "Holm: ordered by one-sided p; step i uses tail 0.05/(4-i)/2; pass = interval entirely on the improvement side. p_one_sided = (draws on the wrong side + 1) / 4001."}
    out_f.write_text(json.dumps(out, indent=1))
    print(json.dumps({n: {kk: v for kk, v in primary[n].items() if kk != "per_target"} for n in primary}, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])

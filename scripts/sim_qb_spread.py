"""Why the named-player simulators barely tell quarterbacks apart (docs/sim_qb_spread_declaration.md). 2024 and 2025 only.

    PYTHONPATH=src:scripts python scripts/sim_qb_spread.py check <cache>
    PYTHONPATH=src:scripts python scripts/sim_qb_spread.py run <cache> <ftn> <win_totals.csv> <lines dir> <out>
    PYTHONPATH=src:scripts python scripts/sim_qb_spread.py report <out>

<cache> = scripts/gamesim_cache.py files. <lines dir> = lines_2024/2025.parquet from scripts/sim_hit_rate.py."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import polars as pl

import gamesim_players as GPL
import gamesim_props_eval as G
import mix_v2_check as V2
import sim_events as SE
from nflbet import config
from nflbet.gamesim import next_version as NV, package as PK, players as PL, props as GP, run as R, teams as TM, wintotal as WT
from nflbet.gamesim.teams import FRANCHISE

SEASONS = [2024, 2025]
SIMS = 4000
BT = config.ROOT / "data" / "backtests"
MARKETS = ["pass_yds", "pass_cmp", "pass_att", "pass_int"]
C = float(json.loads((BT / "gamesim_players_c.json").read_text())["chosen"])


def logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def passers(S):
    """{(season, week, franchise team): the input row of the roster's passer}."""
    rows = {(r["season"], r["week"], r["player_id"]): r for r in S["rows"].iter_rows(named=True)}
    return {k: rows[(k[0], k[1], ro["qb"])] for k, ro in S["ros"].items()}


def int_rates(S):
    """{(player_id, season, week): the team-split version's interception rate} and the 2024 quarterback rate."""
    stats = SE.td_stats([2023, 2024, 2025])
    k = json.loads(SE.CONFIG.read_text())["chosen_k"]["int"]
    q = stats.filter((pl.col("season") == 2024) & (pl.col("pos") == "QB"))
    base = float(q["passing_interceptions"].sum() / q["attempts"].sum())
    return {key: v["int"] for key, v in SE.rates(stats, 2024, k).items()}, base


def swap(fac: pl.DataFrame, games: pl.DataFrame, qbs: dict, S, which: str, ints=None, base_int=None) -> pl.DataFrame:
    """fac with the passing offense numbers of each team-game replaced by its passer's own (which = 'own' or 'int_own')."""
    pm = S["sim"].pos_mean.filter(pl.col("pos") == "QB").row(0, named=True)
    new = {}
    for s, w, gid, h, a in games.select("season", "week", "game_id", "home_team", "away_team").iter_rows():
        for t in (FRANCHISE.get(h, h), FRANCHISE.get(a, a)):
            r = qbs.get((s, w, t))
            if r is None:
                continue
            if which == "own":
                new[(gid, t)] = {"ocomp": float(logit(r["cmp"]) - logit(pm["m_cmp"])), "oypc": float(np.log(r["ypcmp"] / pm["m_ypcmp"]))}
            else:
                v = ints.get((r["player_id"], s, w))
                if v is not None:
                    new[(gid, t)] = {"oint": float(logit(v) - logit(base_int))}
    cols = ["ocomp", "oypc"] if which == "own" else ["oint"]
    out = fac.to_dicts()
    for row in out:
        for c in cols:
            if (row["game_id"], row["team"]) in new:
                row[c] = new[(row["game_id"], row["team"])][c]
    return pl.DataFrame(out, schema=fac.schema)


def passer_runs(res_g: dict, side: int) -> dict:
    return {"pass_att": res_g["tgt"][:, side].sum(1).astype(float), "pass_cmp": res_g["cmp"][:, side].astype(float),
            "pass_yds": res_g["pyd"][:, side].astype(float), "pass_int": res_g["int"][:, side].astype(float)}


class Keep:
    """Summaries of one version's runs for the quarterback-games that have a DraftKings line."""

    def __init__(self, want: dict):
        self.want, self.rows = want, []

    def add(self, version, key, smp):
        for m, line in self.want.get(key, {}).items():
            x = smp[m]
            p = float((x >= 1).mean()) if m == "pass_int" and line == 0.5 else GP.p_over(x, line)
            self.rows.append({"version": version, "season": key[0], "week": key[1], "player_id": key[2], "market": m,
                              "mean": float(x.mean()), "p": p})


def game_keys(g, i):
    s, w, h, a = (g[c][i] for c in ("season", "week", "home_team", "away_team"))
    return [(s, w, FRANCHISE.get(h, h)), (s, w, FRANCHISE.get(a, a))]


def run_old(S, keep, label, fac, shift, qbs):
    for s in SEASONS:
        games = S["games"].filter(pl.col("season") == s)
        for wk in sorted(games["week"].unique().to_list()):
            gr, res, pairs, _, _ = PL.simulate(games.filter(pl.col("week") == wk), fac, S["tb"], S["kicks"], S["xps"],
                                               S["k"]["hfa"], S["ros"], SIMS, C, seed=505 + wk, shift=shift)
            for i in range(gr.height):
                for side, k in enumerate(game_keys(gr, i)):
                    keep.add(label, (k[0], k[1], qbs[k]["player_id"]), passer_runs(res[i], side))
    print(label, "done", time.strftime("%H:%M:%S"), flush=True)


def next_inputs(cache, ftn_dir, csv):
    pbp = pl.concat([pl.read_parquet(f"{cache}/pbp_{s}.parquet") for s in range(2015, max(SEASONS) + 1)], how="diagonal_relaxed")
    ftn = pl.concat([pl.read_parquet(f"{ftn_dir}/ftn_charting_{s}.parquet") for s in range(2022, max(SEASONS) + 1)], how="diagonal_relaxed")
    sched, inj, snaps, players = (pl.read_parquet(f"{cache}/{n}.parquet") for n in ("schedules", "injuries", "snaps", "players"))
    zv = WT.z_values(WT.load_win_totals(csv), "zp")
    qb = NV.qb_injury_shift(pbp, sched, inj, snaps, players)
    pa = NV.play_action_shift(pbp.filter(pl.col("season") >= 2022), ftn)

    def build(loose=False):
        old = PK.HKR
        PK.HKR = (old[0], 0.001 if loose else old[1], old[2])
        try:
            return {s: PK.build(pbp.filter(pl.col("season") <= s), s - 1, zv) for s in SEASONS}
        finally:
            PK.HKR = old

    games = {s: sched.filter(pl.col("game_type") == "REG", pl.col("season") == s).select(
        "season", "week", "game_id", "home_team", "away_team", (pl.col("location") == "Neutral").alias("neutral")).sort("week", "game_id")
        for s in SEASONS}
    return games, build, qb, pa


def run_next(S, keep, label, games, inp, pa, qb_shift, qbs, how=None, ints=None, base_int=None):
    for s in SEASONS:
        x = dict(inp[s])
        if how:
            x["factors"] = {(True, True): swap(x["factors"][(True, True)], games[s], qbs, S, how, ints, base_int)}
        for i in range(games[s].height):
            g = games[s][i]
            hk, ak = game_keys(g, 0)
            if hk not in S["ros"] or ak not in S["ros"]:
                continue
            roster = PL.draw([(S["ros"][hk], S["ros"][ak])], SIMS, C, np.random.default_rng(303 + i))
            NV.simulate(g, x, pa, qb_shift, sims=SIMS, seed=303 + i, roster=roster)
            for side, k in enumerate((hk, ak)):
                keep.add(label, (k[0], k[1], qbs[k]["player_id"]), passer_runs(roster["out"], side))
    print(label, "done", time.strftime("%H:%M:%S"), flush=True)


def run_split(S, keep, label, volumes, ints):
    games, att, car = volumes
    idx = {}
    for i, (s, w, h, a) in enumerate(zip(games["season"], games["week"], games["home_team"], games["away_team"])):
        idx[(s, w, FRANCHISE.get(h, h))], idx[(s, w, FRANCHISE.get(a, a))] = (i, 0), (i, 1)
    size = json.loads((BT / "gamesim_props_dist.json").read_text())["chosen"]
    rng, erng = np.random.default_rng(31), np.random.default_rng([20261230, 2])
    for r in S["rows"].iter_rows(named=True):
        key = (r["season"], r["week"], r["player_id"])
        if key not in keep.want:
            continue
        gi = idx[(r["season"], r["week"], FRANCHISE.get(r["team"], r["team"]))]
        smp = GP.simulate_row_vol(r, att[gi[0], :, gi[1]], car[gi[0], :, gi[1]], S["sim"].pools, rng, "nb", size)
        smp["pass_int"] = erng.binomial(smp["pass_att"].astype(int), ints[(r["player_id"], r["season"], r["week"])]).astype(float)
        keep.add(label, key, smp)
    print(label, "done", time.strftime("%H:%M:%S"), flush=True)


# ------------------------------------------------------------------------------------------- the known-answer check

def check(cache):
    S = GPL.setup(cache, [2024])
    qbs = passers(S)
    wk = S["games"].filter(pl.col("season") == 2024, pl.col("week") == 5).head(1)
    hk = game_keys(wk, 0)[0]
    qb = qbs[hk]
    rows = S["rows"].filter(pl.col("season") == 2024, pl.col("week") == 5, pl.col("team").replace(TM.FRANCHISE) == hk[2]).to_dicts()

    def run(rows_, fac=None):
        ros = dict(S["ros"])
        ros[hk] = PL.team_roster(rows_, S["f_scr"])
        _, res, _, _, _ = PL.simulate(wk, S["fac"] if fac is None else fac, S["tb"], S["kicks"], S["xps"], S["k"]["hfa"], ros,
                                      SIMS, C, seed=510, shift=S["shift"])
        return passer_runs(res[0], 0)

    base = run(rows)
    edits = {
        "passer's completion rate x1.2 and yards per completion x1.5": lambda r: {**r, "cmp": r["cmp"] * 1.2, "ypcmp": r["ypcmp"] * 1.5} if r["player_id"] == qb["player_id"] else r,
        "passer's completion rate set to 0.3 and yards per completion to 1": lambda r: {**r, "cmp": 0.3, "ypcmp": 1.0} if r["player_id"] == qb["player_id"] else r,
        "every receiver's yards per catch x1.5": lambda r: {**r, "ypr": r["ypr"] * 1.5},
        "every receiver's catch rate +0.10": lambda r: {**r, "catch": r["catch"] + 0.10},
    }
    out = {"game": wk["game_id"][0], "team": hk[2], "named_base": {m: float(v.mean()) for m, v in base.items()}}
    for name, f in edits.items():
        got = run([f(r) for r in rows])
        out[name] = {m: round(float(got[m].mean() - base[m].mean()), 3) for m in base}
    # the swap code itself: with 'own', the passer's rates must now move the result
    better = {hk: {**qb, "ypcmp": qb["ypcmp"] * 1.5, "cmp": qb["cmp"] + 0.05}}
    a = run(rows, swap(S["fac"], wk, {**qbs}, S, "own"))
    b = run(rows, swap(S["fac"], wk, {**qbs, **better}, S, "own"))
    out["swap 'own': effect of the same improvement to the passer"] = {m: round(float(b[m].mean() - a[m].mean()), 3) for m in a}
    # the team-split version on the same quarterback
    size = json.loads((BT / "gamesim_props_dist.json").read_text())["chosen"]
    att, car = np.full(SIMS, 34), np.full(SIMS, 27)
    y = lambda r: float(GP.simulate_row_vol(r, att, car, S["sim"].pools, np.random.default_rng(1), "nb", size)["pass_yds"].mean())
    out["team split: pass yards change for passer yards per completion x1.5"] = round(y({**qb, "ypcmp": qb["ypcmp"] * 1.5}) - y(qb), 2)
    print(json.dumps(out, indent=1))
    return out


# ------------------------------------------------------------------------------------------- run and report

def run(cache, ftn_dir, csv, lines_dir, out_dir):
    out_dir = Path(out_dir)
    S = GPL.setup(cache, SEASONS)
    qbs = passers(S)
    ints, base_int = int_rates(S)
    lines = pl.concat([pl.read_parquet(f"{lines_dir}/lines_{s}.parquet") for s in SEASONS], how="diagonal_relaxed") \
        .filter(pl.col("market").is_in(MARKETS))
    named = {(k[0], k[1], r["player_id"]) for k, r in qbs.items()}
    want: dict = {}
    for r in lines.iter_rows(named=True):
        key = (r["season"], r["week"], r["player_id"])
        if key in named:
            want.setdefault(key, {})[r["market"]] = r["line"]
    lines.write_parquet(out_dir / "qb_lines.parquet")
    keep = Keep(want)
    print(f"{len(want)} quarterback-games with a line and a named passer", flush=True)

    def save():
        pl.DataFrame(keep.rows, infer_schema_length=None).write_parquet(out_dir / "qb_forecasts.parquet")

    pbp = pl.concat([pl.read_parquet(f"{cache}/pbp_{s}.parquet") for s in range(2015, max(SEASONS) + 1)], how="diagonal_relaxed")
    T = json.loads((BT / "gamesim_league.json").read_text())
    k = S["k"]
    loose = TM.factors(TM.game_stats(pbp, T), k["league"], k["h"], 0.001, k["r"])
    allg = S["games"]
    run_old(S, keep, "older, named", S["fac"], S["shift"], qbs)
    run_old(S, keep, "older, named, own", swap(S["fac"], allg, qbs, S, "own"), S["shift"], qbs)
    run_old(S, keep, "older, named, loose", loose, S["shift"], qbs)
    run_old(S, keep, "older, named, noqb", S["fac"], None, qbs)
    run_old(S, keep, "older, named, int_own", swap(S["fac"], allg, qbs, S, "int_own", ints, base_int), S["shift"], qbs)
    save()
    run_split(S, keep, "older, split", G.game_volumes(cache, SEASONS), ints)
    run_split(S, keep, "next, split", V2.next_volumes(cache, ftn_dir, csv, SEASONS, 10000, 101), ints)
    save()
    games, build, qb, pa = next_inputs(cache, ftn_dir, csv)
    inp = build()
    run_next(S, keep, "next, named", games, inp, pa, qb, qbs)
    save()
    run_next(S, keep, "next, named, own", games, inp, pa, qb, qbs, "own")
    save()
    run_next(S, keep, "next, named, loose", games, build(loose=True), pa, qb, qbs)
    save()
    run_next(S, keep, "next, named, noqb", games, inp, pa, {}, qbs)
    save()
    run_next(S, keep, "next, named, int_own", games, inp, pa, qb, qbs, "int_own", ints, base_int)
    save()


def actuals():
    import nflreadpy as nfl
    s = nfl.load_player_stats(seasons=SEASONS).filter(pl.col("season_type") == "REG")
    return s.select("season", "week", "player_id", pl.col("attempts").alias("pass_att"), pl.col("completions").alias("pass_cmp"),
                    pl.col("passing_yards").alias("pass_yds"), pl.col("passing_interceptions").alias("pass_int"))


def corr(a, b):
    return float(np.corrcoef(a, b)[0, 1])


def report(out_dir):
    out_dir = Path(out_dir)
    f = pl.read_parquet(out_dir / "qb_forecasts.parquet")
    lines = pl.read_parquet(out_dir / "qb_lines.parquet").select("season", "week", "player_id", "market", "line", "p_over")
    act = actuals().unpivot(index=["season", "week", "player_id"], variable_name="market", value_name="actual")
    d = f.join(lines, on=["season", "week", "player_id", "market"]).join(act, on=["season", "week", "player_id", "market"])
    res = {"spread": [], "ratios": [], "int": []}
    for (ver, m), g in d.sort("version", "market", "season", "week", "player_id").group_by("version", "market", maintain_order=True):
        mean, line, a, p, dk = (g[c].to_numpy().astype(float) for c in ("mean", "line", "actual", "p", "p_over"))
        res["spread"].append({"version": ver, "market": m, "n": g.height, "sim_mean": mean.mean(), "sim_sd": mean.std(),
                              "line_mean": line.mean(), "line_sd": line.std(), "actual_mean": a.mean(), "corr_sim_line": corr(mean, line),
                              "corr_sim_actual": corr(mean, a), "corr_line_actual": corr(line, a) if line.std() else None,
                              "mae_sim": np.abs(mean - a).mean(), "mae_line": np.abs(line - a).mean(),
                              "corr_p_line": corr(p, line) if line.std() else None, "corr_p_dk": corr(p, dk)})
        if m == "pass_int":
            res["int"].append({"version": ver, "n": g.height, "p_mean": p.mean(), "p_sd": p.std(), "dk_mean": dk.mean(),
                               "corr_p_dk": corr(p, dk), "over60": int((p >= 0.6).sum()), "under60": int((p <= 0.4).sum())})
    w = d.filter(pl.col("market") != "pass_int").pivot(on="market", index=["version", "season", "week", "player_id"], values=["mean", "line"])
    w = w.drop_nulls()
    for (ver,), g in w.sort("version").group_by("version", maintain_order=True):
        for name, num, den in (("completion rate", "pass_cmp", "pass_att"), ("yards per completion", "pass_yds", "pass_cmp")):
            s = g[f"mean_{num}"].to_numpy() / g[f"mean_{den}"].to_numpy()
            ln = g[f"line_{num}"].to_numpy() / g[f"line_{den}"].to_numpy()
            res["ratios"].append({"version": ver, "ratio": name, "n": g.height, "sim_sd": s.std(), "line_sd": ln.std(), "corr_sim_line": corr(s, ln)})
    base = {v: d.filter(pl.col("version") == f"{v}, named", pl.col("market") == "pass_int") for v in ("older", "next")}
    for v, b in base.items():
        j = b.join(d.filter(pl.col("version") == f"{v}, named, int_own", pl.col("market") == "pass_int"), on=["season", "week", "player_id"], suffix="_o")
        side = lambda p: np.where(p >= 0.6, 1, np.where(p <= 0.4, -1, 0))  # noqa: E731
        x, y = side(j["p"].to_numpy()), side(j["p_o"].to_numpy())
        res[f"int_calls_{v}"] = {"60% calls as is": int((x != 0).sum()), "same side under int_own": int(((x != 0) & (x == y)).sum()),
                                 "new calls under int_own": int(((x == 0) & (y != 0)).sum()), "side flips at 50%": int(((j["p"] > 0.5) != (j["p_o"] > 0.5)).sum()), "n": j.height}
    (out_dir / "report.json").write_text(json.dumps(res, indent=1) + "\n")
    with pl.Config(tbl_rows=100, tbl_cols=20, tbl_width_chars=220, float_precision=3, tbl_hide_dataframe_shape=True):
        for k_ in ("spread", "ratios", "int"):
            print(k_)
            print(pl.DataFrame(res[k_]))
    print(res["int_calls_older"], res["int_calls_next"])


if __name__ == "__main__":
    {"check": check, "run": run, "report": report}[sys.argv[1]](*sys.argv[2:])

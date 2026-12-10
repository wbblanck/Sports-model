"""Simulator vs closing spread and total on 2022-2025 (docs/gamesim_close_compare_preregistration.md).
  sim <row 1-6> <cache dir>   simulates one configuration, writes data/backtests/gamesim_close_row<k>.parquet
  report <cache dir>          reads the six files, writes data/backtests/gamesim_close_compare.json
Usage: PYTHONPATH=src python scripts/gamesim_close_compare.py sim 1 <cache>"""
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).parent))
from nflbet import config  # noqa: E402
from nflbet.ats import rating as A  # noqa: E402
from nflbet.gamesim import closing as CL, engine as E, fix as FX, personnel as P, rules as RU, run as R, teams as TM  # noqa: E402

BT = config.ROOT / "data" / "backtests"
SEASONS = [2022, 2023, 2024, 2025]
ROWS = {1: "G2", 2: "G2 + Part A", 3: "G3", 4: "G3 + Part A", 5: "Step C engine", 6: "Step C engine + Part A",
        7: "Step C engine, factors centered on 2025", 8: "Step C engine + Part A, factors centered on 2025"}
SIMS = 1000


def games_frame(d):
    g = A.games(SEASONS).filter(pl.col("week") >= 2)
    s = pl.read_parquet(f"{d}/schedules.parquet").select("game_id", "total", "total_line", "over_odds", "under_odds")
    return g.join(s, on="game_id", how="left")


def sim(k, d):
    kk = json.loads((BT / "gamesim_constants.json").read_text())
    pbp = pl.concat([pl.read_parquet(f"{d}/pbp_{s}.parquet") for s in range(2015, 2026)], how="diagonal_relaxed")
    kicks, xps = R.kick_pools(pbp)
    games = games_frame(d)
    part_a = k in (2, 4, 6, 8)
    if k <= 4:
        T = json.loads((BT / "gamesim_league.json").read_text())
    else:
        T = json.loads((BT / "gamesim_league_2025_26_full.json").read_text())
    tb = E.Tables(T)
    T_orig = json.loads((BT / "gamesim_league.json").read_text())
    gs = TM.game_stats(pbp, T_orig)                                  # factor inputs as in the registered confirm
    lg = TM.league_rates(gs.filter(pl.col("season") == 2025)) if k in (7, 8) else kk["league"]     # rows 7-8: amendment 1
    fac = TM.factors_by_target(gs, lg, TM.part_a_settings()) if part_a else TM.factors(gs, lg, kk["h"], kk["k"], kk["r"])
    shift = ext = None
    if k in (3, 4):
        sched = pl.read_parquet(f"{d}/schedules.parquet")
        qg = P.qb_games(pbp)
        pk = kk["personnel"]
        rater = P.QBRater(qg, pk["replacement"])
        qbd = P.qb_delta(sched, qg, rater)
        inj = P.injury_loss(pl.read_parquet(f"{d}/injuries.parquet"), pl.read_parquet(f"{d}/snaps.parquet"), pl.read_parquet(f"{d}/players.parquet"), sched)
        inp = P.inputs(qbd, inj, sched).filter(pl.col("game_id").is_in(games["game_id"].implode()))
        shift = P.shifts(inp, pk["coefs"])
    if k in (5, 6, 7, 8):
        rules = json.loads((BT / "gamesim_rules_2025_26_fix.json").read_text())
        F = json.loads((BT / "gamesim_fix_2025_26.json").read_text())
        ext = RU.Ext(rules, fix=FX.Fix(F, far=True, pshift=False, fumble=False))
    out, _ = R.simulate_games(games, fac, tb, kicks, xps, kk["hfa"], sims=SIMS, seed=101, shift=shift, ext=ext)
    x = games.join(out.select("game_id", "fair", "sim_total"), on="game_id")
    x.write_parquet(BT / f"gamesim_close_row{k}.parquet")
    print("row", k, ROWS[k], x.height, "games; mean sim total", float(x["sim_total"].mean()), "MAE spread", float((x["fair"] - x["result"]).abs().mean()), flush=True)


def report(d):
    res = {}
    for k, name in ROWS.items():
        x = pl.read_parquet(BT / f"gamesim_close_row{k}.parquet").filter(pl.col("total_line").is_not_null())
        r = {"spread": CL.spread_metrics(x), "total": CL.total_metrics(x)}
        for s in SEASONS:
            y = x.filter(pl.col("season") == s)
            r[f"total_{s}"] = {"n": y.height, "mean_sim": float(y["sim_total"].mean()), "mean_actual": float(y["total"].mean()), "mean_close": float(y["total_line"].mean())}
        if k in (5, 6, 7, 8):
            r["spread_2022_24"] = CL.spread_metrics(x.filter(pl.col("season") <= 2024))
            r["total_2022_24"] = CL.total_metrics(x.filter(pl.col("season") <= 2024))
        res[name] = r
    (BT / "gamesim_close_compare.json").write_text(json.dumps(res, indent=1, default=str))
    print("wrote", BT / "gamesim_close_compare.json")


if __name__ == "__main__":
    if sys.argv[1] == "sim":
        sim(int(sys.argv[2]), sys.argv[3])
    else:
        report(sys.argv[2])

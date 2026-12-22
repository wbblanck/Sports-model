"""Known-answer test 6 (docs/week1_term_preregistration.md, Amendment 2): re-simulate explore week-2 fair margins with the pinned cache and compare
with gamesim_inputs_fair_explore.parquet (fair margins only). Usage: PYTHONPATH=src python scripts/week1_repro.py <cache dir> <reference parquet>"""
import json
import sys

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import engine as E, run as R, teams as TM

BT = config.ROOT / "data" / "backtests"


def main(d, ref):
    k = json.loads((BT / "gamesim_constants.json").read_text())
    T = json.loads((BT / "gamesim_league.json").read_text())
    pbp = pl.concat([pl.read_parquet(f"{d}/pbp_{s}.parquet") for s in range(2015, 2022)], how="diagonal_relaxed")
    kicks, xps = R.kick_pools(pbp)
    fac = TM.factors(TM.game_stats(pbp, T), k["league"], k["h"], k["k"], k["r"])
    ref = pl.read_parquet(ref).filter(pl.col("week") == 2)
    s = pl.read_parquet(f"{d}/schedules.parquet")
    g = s.filter(pl.col("game_id").is_in(ref["game_id"].to_list())).select(
        "season", "week", "game_id", "home_team", "away_team", (pl.col("location") == "Neutral").alias("neutral")).sort("game_id")
    out, _ = R.simulate_games(g, fac, E.Tables(T), kicks, xps, k["hfa"], sims=1000, seed=101)
    x = out.select("game_id", "fair").join(ref.select("game_id", pl.col("fair").alias("ref")), on="game_id")
    d_ = (x["fair"] - x["ref"]).to_numpy()
    print(json.dumps({"n": int(len(d_)), "mean_abs_diff": float(np.abs(d_).mean()), "abs_mean_diff": float(abs(d_.mean())),
                      "pass": bool(np.abs(d_).mean() <= 0.60 and abs(d_.mean()) <= 0.15)}))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

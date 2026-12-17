"""G3 on the 2022-2025 confirm games with a chosen seed (docs/nfelo_benchmark_preregistration.md, Amendment 3): measures how much
the G3 margin MAE moves between runs of 1,000 simulations. Same frozen constants and inputs as scripts/gamesim_confirm.py; only `seed` varies.
Usage: python scripts/nfelo_g3_noise.py <cache dir> <seed> <out csv>   (reads no outcome other than for the printed MAE)"""
from __future__ import annotations

import json
import sys

import polars as pl

from nflbet import config
from nflbet.ats import rating as A
from nflbet.gamesim import engine as EN, personnel as P, run as R, teams as TM


def main(d, seed, out_csv):
    k = json.loads((config.ROOT / "data" / "backtests" / "gamesim_constants.json").read_text())
    T = json.loads((config.ROOT / "data" / "backtests" / "gamesim_league.json").read_text())
    pbp = pl.concat([pl.read_parquet(f"{d}/pbp_{s}.parquet") for s in range(2015, 2026)], how="diagonal_relaxed")
    kicks, xps = R.kick_pools(pbp)
    fac = TM.factors(TM.game_stats(pbp, T), k["league"], k["h"], k["k"], k["r"])
    games = A.games([2022, 2023, 2024, 2025]).filter(pl.col("week") >= 2)
    sched = pl.read_parquet(f"{d}/schedules.parquet")
    qg = P.qb_games(pbp)
    pk = k["personnel"]
    qbd = P.qb_delta(sched, qg, P.QBRater(qg, pk["replacement"]))
    inj = P.injury_loss(pl.read_parquet(f"{d}/injuries.parquet"), pl.read_parquet(f"{d}/snaps.parquet"),
                        pl.read_parquet(f"{d}/players.parquet"), sched)
    inp = P.inputs(qbd, inj, sched).filter(pl.col("game_id").is_in(games["game_id"].implode()))
    o, _ = R.simulate_games(games, fac, EN.Tables(T), kicks, xps, k["hfa"], sims=1000, seed=seed, shift=P.shifts(inp, pk["coefs"]))
    x = o.select("game_id", pl.col("fair").alias("g3")).join(games.select("game_id", "result"), on="game_id")
    x.select("game_id", "g3").write_csv(out_csv)
    print("seed", seed, "n", x.height, "MAE", float((x["g3"] - x["result"]).abs().mean()))


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), sys.argv[3])

"""Frozen simulator G3 on 2026 regular season games with results (docs/nfelo_benchmark_preregistration.md, H2).
Same frozen constants, seed 101 and 1,000 simulations per game as scripts/gamesim_confirm.py; only the game set changes.
Usage: python scripts/nfelo_g3_2026.py <cache dir with pbp 2015-2026, schedules, injuries, snaps, players> <out csv>
The cache's injuries and snaps must include 2026 (scripts/gamesim_cache.py loads 2015-2025 only; add 2026 first)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import polars as pl

sys.path.insert(0, str(Path(__file__).parent))
from nflbet import config
from nflbet.ats import rating as A
from nflbet.gamesim import engine as EN, personnel as P, run as R, teams as TM


def main(d, out_csv):
    k = json.loads((config.ROOT / "data" / "backtests" / "gamesim_constants.json").read_text())
    T = json.loads((config.ROOT / "data" / "backtests" / "gamesim_league.json").read_text())
    tb = EN.Tables(T)
    pbp = pl.concat([pl.read_parquet(f"{d}/pbp_{s}.parquet") for s in range(2015, 2027)], how="diagonal_relaxed")
    kicks, xps = R.kick_pools(pbp)
    gs = TM.game_stats(pbp, T)
    fac = TM.factors(gs, k["league"], k["h"], k["k"], k["r"])
    games = A.games([2026]).filter(pl.col("week") >= 2)
    sched = pl.read_parquet(f"{d}/schedules.parquet")
    qg = P.qb_games(pbp)
    pk = k["personnel"]
    rater = P.QBRater(qg, pk["replacement"])
    qbd = P.qb_delta(sched, qg, rater)
    inj = P.injury_loss(pl.read_parquet(f"{d}/injuries.parquet"), pl.read_parquet(f"{d}/snaps.parquet"),
                        pl.read_parquet(f"{d}/players.parquet"), sched)
    inp = P.inputs(qbd, inj, sched).filter(pl.col("game_id").is_in(games["game_id"].implode()))
    out3, _ = R.simulate_games(games, fac, tb, kicks, xps, k["hfa"], sims=1000, seed=101, shift=P.shifts(inp, pk["coefs"]))
    out3.select("game_id", pl.col("fair").alias("g3")).write_csv(out_csv)
    print("games", out3.height)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

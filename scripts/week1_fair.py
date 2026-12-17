"""Simulated week-1 fair margins (docs/week1_term_preregistration.md): G2 configuration (team factors only; gamesim_league.json,
gamesim_constants.json h/k/r/hfa), 1,000 simulations per game, seed 101, regular-season week 1 of each season, week-1 games in their own call.
Usage: PYTHONPATH=src python scripts/week1_fair.py explore|confirm|desc2026 <cache dir>
Writes data/backtests/week1_fair_<mode>.parquet: season, week, game_id, home_team, away_team, result, neutral, spread_line, fair, p_home.
Reads the schedule's result only to attach it; no outcome is used to build the fair margin."""
import json
import sys

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import engine as E, run as R, teams as TM

BT = config.ROOT / "data" / "backtests"
MODES = {"explore": ([2017, 2018, 2019, 2020, 2021], 2021), "confirm": ([2022, 2023, 2024, 2025], 2025), "desc2026": ([2026], 2026)}
SIMS = 1000


def week1_games(sched: pl.DataFrame, seasons: list[int]) -> pl.DataFrame:
    return sched.filter(pl.col("game_type") == "REG", pl.col("week") == 1, pl.col("season").is_in(seasons)).select(
        "season", "week", "game_id", "home_team", "away_team", "result", "spread_line",
        (pl.col("location") == "Neutral").alias("neutral")).sort("game_id")


def main(mode, d):
    out_path = BT / f"week1_fair_{mode}.parquet"
    if out_path.exists():
        raise SystemExit(f"{out_path} exists; refusing to overwrite")
    seasons, last = MODES[mode]
    k = json.loads((BT / "gamesim_constants.json").read_text())
    T = json.loads((BT / "gamesim_league.json").read_text())
    tb = E.Tables(T)
    pbp = pl.concat([pl.read_parquet(f"{d}/pbp_{s}.parquet") for s in range(2015, last + 1)], how="diagonal_relaxed")
    kicks, xps = R.kick_pools(pbp)
    gs = TM.game_stats(pbp, T)
    fac = TM.factors(gs, k["league"], k["h"], k["k"], k["r"])
    games = week1_games(pl.read_parquet(f"{d}/schedules.parquet"), seasons)
    out, margins = R.simulate_games(games, fac, tb, kicks, xps, k["hfa"], sims=SIMS, seed=101)
    ph = ((margins > 0).mean(1) + 0.5 * (margins == 0).mean(1)).astype(float)
    x = out.select("game_id", "fair").join(games.drop("home_team", "away_team", "week", "season"), on="game_id").join(
        games.select("game_id", "season", "week", "home_team", "away_team"), on="game_id").with_columns(pl.Series("p_home", ph))
    x = x.select("season", "week", "game_id", "home_team", "away_team", "result", "neutral", "spread_line", "fair", "p_home").sort("game_id")
    x.write_parquet(out_path)
    print(mode, x.height, "games written")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

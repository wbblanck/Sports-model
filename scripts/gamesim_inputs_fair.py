"""Simulated fair margins for Part B/C of docs/gamesim_inputs_preregistration.md: G2 configuration (team factors only; gamesim_league.json,
gamesim_constants.json h/k/r/hfa), 1,000 simulations per game, seed 101, regular season weeks 2-18 (2026: weeks 2-12).
Usage: PYTHONPATH=src python scripts/gamesim_inputs_fair.py explore|confirm|desc2026 <cache dir>
Writes data/backtests/gamesim_inputs_fair_<mode>.parquet: season, week, game_id, home_team, away_team, result, neutral, fair, p_home (share of simulated margins > 0, half for 0)."""
import json
import sys

import numpy as np
import polars as pl

from nflbet import config
from nflbet.ats import rating as A
from nflbet.gamesim import engine as E, run as R, teams as TM

BT = config.ROOT / "data" / "backtests"
MODES = {"explore": ([2017, 2018, 2019, 2020, 2021], 2021), "confirm": ([2022, 2023, 2024, 2025], 2025), "desc2026": ([2026], 2026)}
SIMS = 1000


def main(mode, d):
    seasons, last = MODES[mode]
    k = json.loads((BT / "gamesim_constants.json").read_text())
    T = json.loads((BT / "gamesim_league.json").read_text())
    tb = E.Tables(T)
    pbp = pl.concat([pl.read_parquet(f"{d}/pbp_{s}.parquet") for s in range(2015, last + 1)], how="diagonal_relaxed")
    kicks, xps = R.kick_pools(pbp)
    gs = TM.game_stats(pbp, T)
    fac = TM.factors(gs, k["league"], k["h"], k["k"], k["r"])
    games = A.games(seasons).filter(pl.col("week") >= 2)
    if mode == "desc2026":
        games = games.filter(pl.col("week") <= 12)
    out, margins = R.simulate_games(games, fac, tb, kicks, xps, k["hfa"], sims=SIMS, seed=101)
    ph = ((margins > 0).mean(1) + 0.5 * (margins == 0).mean(1)).astype(float)
    x = out.select("game_id", "fair").join(games.select("season", "week", "game_id", "home_team", "away_team", "result", "neutral"), on="game_id") \
        .with_columns(pl.Series("p_home", ph))
    x.write_parquet(BT / f"gamesim_inputs_fair_{mode}.parquet")
    print(mode, x.height, "games; mean fair", float(x["fair"].mean()), "MAE", float((x["fair"] - x["result"]).abs().mean()))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

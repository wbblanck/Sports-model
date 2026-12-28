"""Market Hawk's research features (matchup, availability, pace) for check 1 (docs/data_checks_preregistration.md, G-B),
built by Market Hawk's own code. Its 2025 holdout stays locked: its loaders leave the season out.

    PYTHONPATH=<market-hawk>/src python scripts/data_checks_mh_inputs.py <out.parquet>

Run the Market Hawk downloads first (nflverse_ext, nflverse_snaps, nflverse_depth, nflverse_charting) in that checkout."""
import sys

import pandas as pd

from nfl_market.data.games import load_games
from nfl_market.data.nflverse_charting import load_charting
from nfl_market.data.nflverse_ext import load_pace_panel, load_panels
from nfl_market.features.availability import AvailabilityFeatures
from nfl_market.features.matchup import MatchupFeatures, team_game_table
from nfl_market.features.pace import PaceFeatures


def build(games: pd.DataFrame) -> pd.DataFrame:
    rows = games[games["season"] >= 2010]
    parts = [rows[["game_id"]],
             MatchupFeatures(games, team_game_table(load_charting())).features(rows).add_prefix("matchup:"),
             AvailabilityFeatures(games, prefixes=("inj", "miss")).features(rows).add_prefix("availability:"),
             PaceFeatures(games, load_pace_panel(), load_panels()["team"]).features(rows).add_prefix("pace:")]
    return pd.concat(parts, axis=1)


if __name__ == "__main__":
    games = load_games()
    assert 2025 not in set(games["season"]), "the locked season must stay out"
    out = build(games)
    out.to_parquet(sys.argv[1], index=False)
    print(out.shape, sorted(set(games["season"]))[-3:])

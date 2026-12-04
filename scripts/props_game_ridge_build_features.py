"""Build the Engine feature table for seasons 2010-2023 only (docs/props_game_ridge_preregistration.md: nothing from
2024+ is fetched or read). Same pipeline as scripts/engine_feature_check.py (`features`), without its 2024-2025 seasons
and without its leakage scramble (run on the full warehouse in docs/engine/feature_check.md)."""
import sys

import polars as pl

import engine_feature_check as FC
from nflbet.engine.data import nflverse as N
from nflbet.engine.features import build as B, facts as F


def main() -> int:
    seasons = list(range(2010, 2024))
    players, games = N.read("players"), F.games(N.read("schedules"))
    raw = FC.load(seasons)
    base, rep = FC.features(raw, players, games)
    assert base["season"].max() <= 2023, base["season"].max()
    N.DIR.joinpath("features").mkdir(parents=True, exist_ok=True)
    base.write_parquet(N.DIR / "features" / "player_game.parquet")
    print(f"{base.height:,} player-games, seasons {base['season'].min()}-{base['season'].max()}, hash {B.snapshot_hash(base)[:16]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

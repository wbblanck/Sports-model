"""Writes the coverage inputs of docs/props_coverage_preregistration.md (scripts/coverage_inputs.py).

python scripts/coverage_inputs_build.py <pbp dir> <participation dir> <positions cache dir> <out.parquet>
pbp dir: nflverse pbp_2018..2025.parquet; participation dir: p2018..p2021.parquet (nflverse pbp_participation files);
positions cache dir: gamesim_shells.positions, which also holds participation_2022_2025.parquet."""
from __future__ import annotations

import sys
from pathlib import Path

import coverage_inputs as CI
import gamesim_shells as GS
import polars as pl

KEYS = ["player_id", "game_id", "season", "week", "team", "opponent", "position"]


def labels(path: Path) -> pl.DataFrame:
    return pl.read_parquet(path).filter(pl.col("defense_coverage_type").is_not_null()).select(
        "nflverse_game_id", pl.col("play_id").cast(pl.Int64), "defense_coverage_type")


def main(pbp_dir: str, part_dir: str, cache: str, out: str) -> None:
    part = pl.concat([*(labels(Path(part_dir) / f"p{y}.parquet") for y in range(2018, 2022)),
                      labels(Path(cache) / "participation_2022_2025.parquet")])
    pbp = pl.concat([pl.read_parquet(Path(pbp_dir) / f"pbp_{y}.parquet") for y in range(2018, 2026)], how="diagonal_relaxed")
    frame = pl.read_parquet("data/cache/edge_audit/frame.parquet", columns=KEYS).filter(pl.col("season") < 2026)
    CI.build(frame, pbp, part, GS.positions(cache)).write_parquet(out)


if __name__ == "__main__":
    main(*sys.argv[1:5])

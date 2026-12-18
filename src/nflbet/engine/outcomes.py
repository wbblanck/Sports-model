"""Outcomes of the eight event and combined markets used by engine paper fills at Novig (docs/engine/paper_rules_events.md).

Sums come from the player-week table (engine.data.player_week); the three longest-play markets come from play-by-play
(regular season, no two-point tries, as scripts/engine_a_events.py scored them). How a book grades a longest market for a
player with no such play is not confirmed: the fill record marks those rows `unconfirmed` instead of grading them.
"""
from __future__ import annotations

import polars as pl

SUMS = {"tds": ("rushing_tds", "receiving_tds", "special_teams_tds", "fumble_recovery_tds"),
        "pass_td": ("passing_tds",), "pass_int": ("passing_interceptions",),
        "pass_rush_yds": ("passing_yards", "rushing_yards"), "rush_rec_yds": ("rushing_yards", "receiving_yards")}
LONGEST = ("long_rec", "long_rush", "long_cmp")
EVENT_MARKETS = tuple(SUMS) + LONGEST


def longest(pbp: pl.DataFrame) -> pl.DataFrame:
    """game_id, player_id, long_rec, long_rush, long_cmp: the player's longest catch, carry and completion (by yards on
    the play); a column is null for a player with no such play."""
    reg = pbp.filter((pl.col("season_type") == "REG") & (pl.col("two_point_attempt") == 0))
    comp = reg.filter((pl.col("complete_pass") == 1) & pl.col("receiving_yards").is_not_null())
    parts = [comp.group_by("game_id", pl.col("receiver_player_id").alias("player_id")).agg(pl.col("receiving_yards").max().alias("long_rec")),
             reg.filter((pl.col("rush_attempt") == 1) & pl.col("rushing_yards").is_not_null())
                .group_by("game_id", pl.col("rusher_player_id").alias("player_id")).agg(pl.col("rushing_yards").max().alias("long_rush")),
             comp.group_by("game_id", pl.col("passer_player_id").alias("player_id")).agg(pl.col("receiving_yards").max().alias("long_cmp"))]
    out = parts[0]
    for p in parts[1:]:
        out = out.join(p, on=["game_id", "player_id"], how="full", coalesce=True)
    return out.filter(pl.col("player_id").is_not_null())


def outcome(market: str, stats: dict, long_row: dict | None) -> tuple[int | None, bool]:
    """(value, rule_unconfirmed). stats: the player's player-week row. A longest market with no such play is value 0 and
    rule_unconfirmed True (how a book grades it is not confirmed)."""
    if market in SUMS:
        return int(sum(stats[c] for c in SUMS[market])), False
    v = (long_row or {}).get(market)
    return (0, True) if v is None else (int(v), False)


def with_longest(pw: pl.DataFrame | None, pbp: pl.DataFrame | None) -> pl.DataFrame | None:
    """The player-week table plus long_rec, long_rush and long_cmp from play-by-play; null where the player had no such play.
    Without play-by-play the table is returned as it is (longest-play sides then stay pending in the Agreement ledger)."""
    if pw is None or pbp is None or not pbp.height or not pw.height:
        return pw
    return pw.join(longest(pbp), on=["game_id", "player_id"], how="left")

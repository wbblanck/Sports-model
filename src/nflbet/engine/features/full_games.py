"""Player windows that leave out brief appearances (docs/full_games_preregistration.md).

`build.build` counts every game with a snap as one full game, so a backup's one-snap appearances drag down his per-game
averages once he starts. Here the same window builder runs on the same rows, with a brief appearance counted as not played,
and the result replaces the p_* columns of a feature table. The originals stay as all_p_*: eligibility, the share of the
team's volume held by the listed players and the baselines read them, so who is scored does not change with the rule.
A row with no earlier qualifying game keeps its original values.
"""
from __future__ import annotations

import polars as pl

from nflbet.engine.features import build as B

# name -> (minimum offense snap share for a game to count or None, share of the player's usual snap share or None, rows it applies to)
RULES = {
    "K1": (0.10, None, "all"),            # under 10% of snaps does not count
    "K2": (0.25, None, "all"),            # under 25%
    "K3": (None, 0.5, "all"),             # under half his usual share (median of his previous 8 games)
    "K4": (0.50, None, "qb_starter"),     # quarterback listed first on the depth chart: games under 50% do not count
    "K5": (0.50, None, "qb"),             # every quarterback row: games under 50% do not count
    # Added after K1-K5 were scored (all worse than K0): the rule applies only to a player whose role is a starter's NOW.
    "K6": (0.50, None, "expected_qb"),    # the quarterback expected to start: games under 50% do not count
    "K7": (0.25, None, "now_starter"),    # snap share of 50% or more over his last 3 games: games under 25% do not count
    "K8": (0.10, None, "now_starter"),    # the same players: games under 10% do not count
}
WINDOWS = (*[f"w{w}" for w in B.WINDOWS], "std", "prev")
COLS = [c for c in B.PLAYER if c not in ("db_on_field", "team_db_charted")]     # participation is not used by any live version
NAMES = [f"p_{c}_{w}" for c in COLS for w in WINDOWS] + [f"p_n_{w}" for w in WINDOWS]


def counts(player_week: pl.DataFrame, kickoffs: pl.DataFrame, rule: str) -> pl.DataFrame:
    """(player_id, game_id, counts) for every played row. player_week: offense_pct per player-game; kickoffs:
    game_id, team, kickoff. A game with no snap share on record counts. Only that game and earlier ones are read."""
    floor, usual, _ = RULES[rule]
    d = (player_week.select("player_id", "game_id", "team", "offense_pct")
         .join(kickoffs.select("game_id", "team", "kickoff"), on=["game_id", "team"], how="inner")
         .sort("player_id", "kickoff"))
    if floor is not None:
        ok = pl.col("offense_pct") >= floor
    else:
        ok = pl.col("offense_pct") >= usual * pl.col("offense_pct").shift(1).rolling_median(8, min_samples=1).over("player_id")
    return d.select("player_id", "game_id", ok.fill_null(True).alias("counts"))


def listed_rank(features: pl.DataFrame, listed: pl.DataFrame) -> pl.DataFrame:
    """The table with depth_rank counted among the quarterbacks on the list only, so the next one up is number 1 when
    the chart's starter has been ruled out. A quarterback the chart does not name (9) stays 9; other rows are unchanged.
    listed: the feature rows of the players on the pregame list. The count is read from these rows alone: a table that
    lacks a game-day inactive's row must not move the next quarterback up, since that is not known before kickoff."""
    on = (listed.filter(pl.col("position") == "QB", pl.col("depth_rank") < 9)
          .with_columns(pl.col("depth_rank").rank("ordinal").over("game_id", "team").cast(pl.Int64).alias("_rank"))
          .select("player_id", "game_id", "_rank"))
    return (features.join(on, on=["player_id", "game_id"], how="left", maintain_order="left")
            .with_columns(pl.coalesce("_rank", "depth_rank").cast(features.schema["depth_rank"]).alias("depth_rank")).drop("_rank"))


def expected_qbs(listed: pl.DataFrame) -> pl.DataFrame:
    """(player_id, game_id) of the quarterback expected to start, one per team-game, from a feature table of the listed
    players: first one who played in his team's previous game and threw over half its passes in his last 3, then the
    depth chart's rank, then passes over his last 8 games. Read on the original windows, before any rule."""
    d = listed.filter(pl.col("position") == "QB").with_columns(
        ((pl.col("p_last_kickoff") == pl.col("o_last_kickoff")).fill_null(False)
         & (pl.col("p_attempts_w3") > 0.5 * pl.col("p_team_att_w3"))).alias("recent"))
    return (d.sort(["recent", "depth_rank", "p_attempts_w8"], descending=[True, False, True], maintain_order=True)
            .unique(["game_id", "team"], keep="first", maintain_order=True).select("player_id", "game_id"))


def recent_share(player_week: pl.DataFrame, features: pl.DataFrame, team_game: pl.DataFrame) -> pl.DataFrame:
    """(player_id, game_id, recent): mean snap share over the player's last 3 games with a snap before this row."""
    past = (player_week.select("player_id", "game_id", "team", "offense_pct")
            .join(team_game.select("game_id", "team", "kickoff"), on=["game_id", "team"], how="inner")
            .sort("player_id", "kickoff")
            .with_columns(pl.col("offense_pct").rolling_mean(3, min_samples=1).over("player_id").alias("recent"))
            .select("player_id", "kickoff", "recent").sort("kickoff"))
    return (features.select("player_id", "game_id", "kickoff").sort("kickoff")
            .join_asof(past, on="kickoff", by="player_id", strategy="backward", allow_exact_matches=False, check_sortedness=False)
            .select("player_id", "game_id", "recent"))


def apply(features: pl.DataFrame, player_week: pl.DataFrame, team_game: pl.DataFrame, rule: str,
          starters: pl.DataFrame | None = None) -> pl.DataFrame:
    """The feature table with its p_* windows rebuilt from qualifying games only, originals kept as all_p_*."""
    flag = counts(player_week, team_game.select("game_id", "team", "kickoff"), rule)
    own = [c for c in COLS if c in player_week.columns]
    base = (features.select("player_id", "game_id", "team", "season", "kickoff", "played")
            .join(player_week.select("player_id", "game_id", *own), on=["player_id", "game_id"], how="left")
            .join(team_game.select("game_id", "team", *[c for c in COLS if c not in own]), on=["game_id", "team"], how="left")
            .join(flag, on=["player_id", "game_id"], how="left")
            .with_columns((pl.col("played") & pl.col("counts").fill_null(True)).alias("played")))
    new = B._windows(base.select("player_id", "game_id", "season", "kickoff", "played", *COLS), ["player_id"], COLS, "p_")
    new = new.select("player_id", "game_id", *[pl.col(n).alias(f"new_{n}") for n in NAMES])
    who = RULES[rule][2]
    on = pl.lit(True) if who == "all" else pl.col("position") == "QB"
    if who == "qb_starter":
        on = on & (pl.col("depth_rank") == 1)
    out = features.join(new, on=["player_id", "game_id"], how="left", maintain_order="left")
    if who == "expected_qb":
        assert starters is not None, f"{rule} needs expected_qbs of the listed players"
        out = out.join(starters.with_columns(pl.lit(True).alias("_on")), on=["player_id", "game_id"], how="left", maintain_order="left")
        on = pl.col("_on").fill_null(False)
    if who == "now_starter":
        out = out.join(recent_share(player_week, features, team_game).with_columns((pl.col("recent") >= 0.5).alias("_on")).drop("recent"),
                       on=["player_id", "game_id"], how="left", maintain_order="left")
        on = pl.col("_on").fill_null(False)
    any_full = sum(pl.col(f"new_p_n_{w}") for w in WINDOWS) > 0
    use = on & any_full
    out = out.with_columns([pl.col(n).alias(f"all_{n}") for n in NAMES])
    out = out.with_columns([pl.when(use).then(pl.col(f"new_{n}")).otherwise(pl.col(n)).cast(out.schema[n]).alias(n) for n in NAMES])
    return out.drop([f"new_{n}" for n in NAMES] + [c for c in ("_on",) if c in out.columns])


def changed(df: pl.DataFrame) -> pl.Series:
    """Rows where the rule changed which volume sits in any of the player's windows."""
    return df.select(pl.any_horizontal([pl.col(n) != pl.col(f"all_{n}") for n in NAMES
                                        if any(k in n for k in ("p_n_", "attempts_", "carries_", "targets_"))]).alias("changed"))["changed"]

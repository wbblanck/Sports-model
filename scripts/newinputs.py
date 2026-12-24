"""Target depth and red-zone work, added to every prop model that reads Engine B's inputs
(docs/props_depth_redzone_preregistration.md). Research only. No price is read.

Each column is a ratio of sums over the player's EARLIER games (the engine's own running-total builder), so nothing from
the game itself or a later one can enter a row. `patch()` appends the columns to `design.matrix`, which every one of
those models calls; engine code on disk is not changed."""
from __future__ import annotations

import numpy as np
import polars as pl

from nflbet.engine.challenger import design as D
from nflbet.engine.data import nflverse as N
from nflbet.engine.features.build import _windows

WINDOWS = ("w8", "prev")
COUNTS = ("air", "air_tgt", "deep", "qb_air", "qb_throws", "rz_car", "rz_tgt", "gl", "rz_att", "team_rz")
DEEP, RED, GOAL = 20, 20, 5
NAMES = [n for w in WINDOWS for n in (
    f"nx_adot_{w}", f"nx_adot_{w}_missing", f"nx_deep_share_{w}", f"nx_qb_adot_{w}", f"nx_qb_adot_{w}_missing",
    f"nx_rz_car_pg_{w}", f"nx_rz_tgt_pg_{w}", f"nx_goal_pg_{w}", f"nx_rz_att_pg_{w}", f"nx_rz_share_{w}", f"nx_no_games_{w}")]


def per_game(pbp: pl.DataFrame) -> tuple[pl.DataFrame, pl.DataFrame]:
    """(player, game) counts and (team, game) red-zone rushes plus targets, from play-by-play. Two-point tries, kneels
    and spikes are left out."""
    p = pbp.filter(pl.col("two_point_attempt").fill_null(0) == 0, pl.col("qb_kneel").fill_null(0) == 0, pl.col("qb_spike").fill_null(0) == 0)
    yl, air = pl.col("yardline_100"), pl.col("air_yards")
    tgt = p.filter(pl.col("pass_attempt") == 1, pl.col("sack").fill_null(0) == 0, pl.col("receiver_player_id").is_not_null())
    thrown = p.filter(pl.col("pass_attempt") == 1, pl.col("sack").fill_null(0) == 0, pl.col("passer_player_id").is_not_null())
    run = p.filter(pl.col("rush_attempt") == 1, pl.col("rusher_player_id").is_not_null())
    rec = tgt.group_by(pl.col("receiver_player_id").alias("player_id"), "game_id").agg(
        air.sum().alias("air"), air.is_not_null().sum().alias("air_tgt"), (air >= DEEP).sum().alias("deep"),
        (yl <= RED).sum().alias("rz_tgt"), (yl <= GOAL).sum().alias("gl_t"))
    qb = thrown.group_by(pl.col("passer_player_id").alias("player_id"), "game_id").agg(
        air.sum().alias("qb_air"), air.is_not_null().sum().alias("qb_throws"), (yl <= RED).sum().alias("rz_att"))
    ru = run.group_by(pl.col("rusher_player_id").alias("player_id"), "game_id").agg(
        (yl <= RED).sum().alias("rz_car"), (yl <= GOAL).sum().alias("gl_c"))
    out = rec.join(qb, on=["player_id", "game_id"], how="full", coalesce=True).join(ru, on=["player_id", "game_id"], how="full", coalesce=True)
    out = out.with_columns([pl.col(c).fill_null(0) for c in ("air", "air_tgt", "deep", "rz_tgt", "gl_t", "qb_air", "qb_throws", "rz_att", "rz_car", "gl_c")])
    out = out.with_columns((pl.col("gl_t") + pl.col("gl_c")).alias("gl")).drop("gl_t", "gl_c")
    team = pl.concat([tgt.select("game_id", pl.col("posteam").alias("team"), yl), run.select("game_id", pl.col("posteam").alias("team"), yl)])
    return out, team.filter(yl <= RED).group_by("game_id", "team").len("team_rz")


def table(feats: pl.DataFrame, counts: pl.DataFrame, team: pl.DataFrame) -> pl.DataFrame:
    """feats: rows of the feature table (player_id, game_id, team, season, kickoff, played). One row each with NAMES."""
    df = (feats.select("player_id", "game_id", "team", "season", "kickoff", "played")
          .join(counts, on=["player_id", "game_id"], how="left").join(team, on=["game_id", "team"], how="left")
          .with_columns([pl.col(c).fill_null(0).cast(pl.Float64) for c in COUNTS]))
    w = _windows(df.drop("team"), ["player_id"], list(COUNTS), "x_")

    def ratio(num: np.ndarray, den: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        return np.where(den > 0, num / np.maximum(den, 1e-9), 0.0), (den <= 0).astype(float)

    cols = {}
    for k in WINDOWS:
        v = {c: w[f"x_{c}_{k}"].to_numpy().astype(float) for c in COUNTS}
        n = w[f"x_n_{k}"].to_numpy().astype(float)
        cols[f"nx_adot_{k}"], cols[f"nx_adot_{k}_missing"] = ratio(v["air"], v["air_tgt"])
        cols[f"nx_deep_share_{k}"] = ratio(v["deep"], v["air_tgt"])[0]
        cols[f"nx_qb_adot_{k}"], cols[f"nx_qb_adot_{k}_missing"] = ratio(v["qb_air"], v["qb_throws"])
        for name, c in (("rz_car", "rz_car"), ("rz_tgt", "rz_tgt"), ("goal", "gl"), ("rz_att", "rz_att")):
            cols[f"nx_{name}_pg_{k}"] = ratio(v[c], n)[0]
        cols[f"nx_rz_share_{k}"] = ratio(v["rz_car"] + v["rz_tgt"], v["team_rz"])[0]
        cols[f"nx_no_games_{k}"] = (n <= 0).astype(float)
    return w.select("player_id", "game_id").with_columns([pl.Series(n, cols[n]) for n in NAMES])


def build() -> pl.DataFrame:
    parts = []
    for name in ("player_game.parquet", "player_game_b12.parquet"):
        feats = pl.read_parquet(N.DIR / "features" / name)
        seasons = sorted(feats["season"].unique().to_list())
        counts, team = per_game(N.read("pbp", seasons))
        parts.append(table(feats, counts, team))
    both = pl.concat(parts).unique(["player_id", "game_id", *NAMES], maintain_order=True)
    assert both.select("player_id", "game_id").is_duplicated().sum() == 0, "the two feature tables give different values"
    return both


_original = D.matrix


def patch(extra: pl.DataFrame) -> None:
    """Every later call of design.matrix returns its own columns followed by NAMES, looked up by player and game."""
    index = {k: i for i, k in enumerate(zip(extra["player_id"].to_list(), extra["game_id"].to_list()))}
    values = extra.select(NAMES).to_numpy().astype(float)

    def matrix(df, vol, route_share=True, use_list_share=False):
        X, names = _original(df, vol, route_share, use_list_share)
        at = [index[k] for k in zip(df["player_id"].to_list(), df["game_id"].to_list())]      # a missing row is an error
        return np.column_stack([X, values[at]]), [*names, *NAMES]

    D.matrix = matrix


def unpatch() -> None:
    D.matrix = _original

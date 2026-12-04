"""Game-level ridge forecasts as extra Engine B features (docs/props_game_ridge_preregistration.md).

Research layer only: it wraps `engine.challenger.design.matrix` for one scripted run and changes nothing in the frozen
engine. Rows that carry the columns `g_margin` and `g_total` get them appended; rows without them are untouched, so the
B-1.1 comparator runs the same code with the columns left off.
"""
from __future__ import annotations

from contextlib import contextmanager

import numpy as np
import polars as pl

from nflbet.engine.challenger import design as D

GAME_NAMES = ["g_margin", "g_total_missing", "g_total"]
FRANCHISE = {"OAK": "LV", "SD": "LAC", "STL": "LA"}      # relocated franchises: player rows carry the current code


def attach(feats: pl.DataFrame, fc: pl.DataFrame) -> pl.DataFrame:
    """Add g_margin (forecast margin for the player's team: home margin for a home player, its negative for an away
    player) and g_total to feature rows. fc: game_id, home_team, away_team, pred_margin, pred_total. A row whose
    game has no forecast, or whose team is neither side, gets nulls (the missing flag)."""
    fc = fc.select("game_id", pl.col("home_team").replace(FRANCHISE), pl.col("away_team").replace(FRANCHISE),
                   "pred_margin", "pred_total")
    j = feats.join(fc, on="game_id", how="left")
    team = pl.col("team").replace(FRANCHISE)
    side = (pl.when(team == pl.col("home_team")).then(1.0).when(team == pl.col("away_team")).then(-1.0).otherwise(None))
    return j.with_columns((side * pl.col("pred_margin")).alias("g_margin"),
                          pl.when(side.is_not_null()).then(pl.col("pred_total")).otherwise(None).alias("g_total")
                          ).drop("home_team", "away_team", "pred_margin", "pred_total")


def shuffled(fc: pl.DataFrame, seed: int = 0) -> pl.DataFrame:
    """Placebo: the (margin, total) pairs permuted across games within each season-week; home and away teams stay with
    their game, so only the link between a forecast and its own game is broken."""
    rng = np.random.default_rng(seed)
    out = fc.sort("game_id")
    idx = np.arange(out.height)
    key = (out["season"] * 100 + out["week"]).to_numpy()
    for k in np.unique(key):
        pos = np.flatnonzero(key == k)
        idx[pos] = pos[rng.permutation(len(pos))]
    return out.with_columns(pl.Series("pred_margin", out["pred_margin"].to_numpy()[idx]),
                            pl.Series("pred_total", out["pred_total"].to_numpy()[idx]))


@contextmanager
def game_columns():
    """Within the block, design.matrix appends GAME_NAMES for frames that have g_margin and g_total."""
    orig = D.matrix

    def matrix(df, vol, route_share=True):
        X, names = orig(df, vol, route_share)
        if "g_total" not in df.columns:
            return X, names
        gm = df["g_margin"].cast(pl.Float64).fill_null(float("nan")).to_numpy()
        gt = df["g_total"].cast(pl.Float64).fill_null(float("nan")).to_numpy()
        extra = np.column_stack([np.nan_to_num(gm), np.isnan(gt).astype(float), np.nan_to_num(gt)])
        return np.column_stack([X, extra]), list(names) + GAME_NAMES

    D.matrix = matrix
    try:
        yield
    finally:
        D.matrix = orig

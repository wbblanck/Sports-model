"""The simulator's next version (docs/gamesim_next_version.md): step C, the four-piece package and play action.

Nothing live calls it, and every frozen test keeps its own configuration.

    inp = package.build(pbp, league_season, zv)             # zv = preseason win totals, required
    shift = play_action_shift(pbp, ftn)                     # ftn = nflverse FTN charting, 2022 on
    out, margins = simulate(games, inp, shift)
"""
from __future__ import annotations

import json

import polars as pl

from nflbet import config

from . import ftn_test as F, league as L, package as PK

PIECES = ("pace", "opponent", "win_total", "punting")        # the timeout repair was dropped before the package was tested
BASE = (2022, 2023)                                          # seasons the play-action coefficient and league values come from


def play_action_shift(pbp: pl.DataFrame, ftn: pl.DataFrame) -> dict:
    """{(game_id, team): {"ypc": shift}} from each team's play-action rate in strictly earlier games
    (docs/ftn_pa_preregistration.md). pbp and ftn must both start at 2022. Covers games that have play-by-play."""
    frozen = json.loads((config.ROOT / "data" / "backtests" / "ftn_pa_effect.json").read_text())
    league_pa = frozen["league_pa_2022_23"]
    pbp = pbp.filter(pl.col("season") >= BASE[0]).with_columns(pl.col("play_id").cast(pl.Int64))
    ftn = ftn.with_columns(pl.col("nflverse_play_id").cast(pl.Int64).alias("play_id"), pl.col("nflverse_game_id").alias("game_id"))
    plays = L.scrimmage(pbp).join(ftn.drop("season", "week"), on=["game_id", "play_id"], how="left")
    off, _ = F.ftn_counts(plays)
    order = pbp.select("game_id", "season", "week").unique()
    base = off.join(order.filter(pl.col("season").is_in(BASE)), on="game_id", how="semi")
    pre = F.pre_rates(off.select("game_id", "team", "pa", "db"), "pa", "db", league_pa, float(base["db"].mean()), order)
    return F.pa_shift(pre.with_columns((pl.col("pre") - league_pa).alias("pa_off")), frozen["ypc_league"])


def simulate(games: pl.DataFrame, inp: dict, shift: dict, sims: int = 4000, seed: int = 101, draws: dict | None = None):
    """As package.simulate, with all four pieces and the play-action shift."""
    if (True, True) not in inp["factors"]:
        raise ValueError("the next version needs preseason win totals: build the inputs with zv")
    return PK.simulate(games, inp, on=PIECES, sims=sims, seed=seed, draws=draws, shift=shift)

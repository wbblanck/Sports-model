"""The simulator's next version (docs/gamesim_next_version.md): step C, the four-piece package, play action and the
quarterback and injury layer.

Nothing live calls it, and every frozen test keeps its own configuration.

    inp = package.build(pbp, league_season, zv)             # zv = preseason win totals, required
    pa = play_action_shift(pbp, ftn)                        # ftn = nflverse FTN charting, 2022 on
    qb = qb_injury_shift(pbp, schedules, injuries, snaps, players)    # pbp from 2015 on
    out, margins = simulate(games, inp, pa, qb)
"""
from __future__ import annotations

import json

import polars as pl

from nflbet import config

from . import engine as E, ftn_test as F, league as L, package as PK, personnel as P, run as R, teams as TM

PIECES = ("pace", "opponent", "win_total", "punting")        # the timeout repair was dropped before the package was tested
BASE = (2022, 2023)                                          # seasons the play-action coefficient and league values come from


def play_action_shift(pbp: pl.DataFrame, ftn: pl.DataFrame, upcoming: pl.DataFrame | None = None) -> dict:
    """{(game_id, team): {"ypc": shift}} from each team's play-action rate in strictly earlier games
    (docs/ftn_pa_preregistration.md). pbp and ftn must both start at 2022. Covers games that have play-by-play, plus those
    in `upcoming` (season, week, game_id, home_team, away_team). A game FTN has not charted yet is left out of the rates."""
    frozen = json.loads((config.ROOT / "data" / "backtests" / "ftn_pa_effect.json").read_text())
    league_pa = frozen["league_pa_2022_23"]
    pbp = pbp.filter(pl.col("season") >= BASE[0]).with_columns(pl.col("play_id").cast(pl.Int64))
    ftn = ftn.with_columns(pl.col("nflverse_play_id").cast(pl.Int64).alias("play_id"), pl.col("nflverse_game_id").alias("game_id"))
    charted = pbp.filter(pl.col("game_id").is_in(ftn["game_id"].unique().implode()))       # charting can lag a few days
    plays = L.scrimmage(charted).join(ftn.drop("season", "week"), on=["game_id", "play_id"], how="left")
    off, _ = F.ftn_counts(plays)
    order = pbp.select("game_id", "season", "week").unique()
    base = off.join(order.filter(pl.col("season").is_in(BASE)), on="game_id", how="semi")
    off = off.select("game_id", "team", "pa", "db")
    if upcoming is not None and upcoming.height:
        extra = TM.with_upcoming(off.join(order, on="game_id", how="left").select("season", "week", "game_id", "team", "pa", "db"), upcoming)
        order = extra.select(order.columns).unique()
        off = extra.select("game_id", "team", "pa", "db")
    pre = F.pre_rates(off, "pa", "db", league_pa, float(base["db"].mean()), order)
    return F.pa_shift(pre.with_columns((pl.col("pre") - league_pa).alias("pa_off")), frozen["ypc_league"])


def qb_injury_shift(pbp: pl.DataFrame, schedules: pl.DataFrame, injuries: pl.DataFrame, snaps: pl.DataFrame, players: pl.DataFrame) -> dict:
    """{(game_id, team): {rate: shift}} from the starting quarterback and players listed Out or Doubtful (docs/gamesim_confirm.md),
    with the frozen 2016-2020 coefficients. A game whose schedule row names no quarterback gets no quarterback shift."""
    k = json.loads((config.ROOT / "data" / "backtests" / "gamesim_constants.json").read_text())["personnel"]
    qg = P.qb_games(pbp)
    qbd = P.qb_delta(schedules, qg, P.QBRater(qg, k["replacement"]))
    return P.shifts(P.inputs(qbd, P.injury_loss(injuries, snaps, players, schedules), schedules), k["coefs"])


def add(*shifts: dict) -> dict:
    """Sum per team-game input shifts, rate by rate."""
    out: dict = {}
    for shift in shifts:
        for key, rates in shift.items():
            cell = out.setdefault(key, {})
            for rate, v in rates.items():
                cell[rate] = cell.get(rate, 0.0) + v
    return out


def simulate(games: pl.DataFrame, inp: dict, play_action: dict, qb_injury: dict, sims: int = 4000, seed: int = 101, draws: dict | None = None,
             want_counts: bool = False, plays: list | None = None, roster: dict | None = None,
             sample: dict | None = None):
    """As package.simulate, with all four pieces, the play-action shift and the quarterback and injury shift."""
    if (True, True) not in inp["factors"]:
        raise ValueError("the next version needs preseason win totals: build the inputs with zv")
    return PK.simulate(games, inp, on=PIECES, sims=sims, seed=seed, draws=draws, shift=add(play_action, qb_injury), want_counts=want_counts, plays=plays,
                       roster=roster, sample=sample)


def older_simulate(games: pl.DataFrame, pbp: pl.DataFrame, qb_injury: dict, sims: int = 4000, seed: int = 101, draws: dict | None = None):
    """The older simulator with the quarterback and injury layer (docs/gamesim_confirm.md), set up as row 3 of
    scripts/gamesim_close_compare.py: the comparison for the next version. pbp from 2015 on."""
    bt = config.ROOT / "data" / "backtests"
    kk = json.loads((bt / "gamesim_constants.json").read_text())
    tables = json.loads((bt / "gamesim_league.json").read_text())
    fac = TM.factors(TM.game_stats(pbp, tables), kk["league"], kk["h"], kk["k"], kk["r"])
    kicks, xps = R.kick_pools(pbp)
    return R.simulate_games(games, fac, E.Tables(tables), kicks, xps, kk["hfa"], sims=sims, seed=seed, shift=qb_injury, draws=draws)

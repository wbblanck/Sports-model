"""Hand cases for engine.features.full_games (docs/full_games_preregistration.md)."""
import datetime as dt

import numpy as np
import polars as pl

from nflbet.engine import baselines as BL
from nflbet.engine.challenger import design as D
from nflbet.engine.features import build as B, full_games as FG


def day(w):
    return dt.datetime(2026, 9, 1) + dt.timedelta(weeks=w)


def tables():
    """A quarterback with two full games (30, 40 passes), then two relief games (1, 1 passes at 5% of snaps), and a row
    for week 5. A second quarterback is the team's chart starter."""
    att, pct = [30, 40, 1, 1, 33], [1.0, 1.0, 0.05, 0.05, 1.0]
    pw = pl.DataFrame({"player_id": ["q"] * 5, "game_id": [f"g{w}" for w in range(1, 6)], "team": ["NO"] * 5,
                       "position": ["QB"] * 5, "attempts": att, "carries": [0] * 5, "targets": [0] * 5, "offense_pct": pct,
                       **{c: [0] * 5 for c in ("offense_snaps", "completions", "passing_yards", "sacks_suffered", "rushing_yards", "receptions", "receiving_yards")}})
    tg = pl.DataFrame({"game_id": [f"g{w}" for w in range(1, 6)], "team": ["NO"] * 5, "opponent": ["ATL"] * 5, "season": [2026] * 5,
                       "week": list(range(1, 6)), "kickoff": [day(w) for w in range(1, 6)], **{c: [40] * 5 for c in B.TEAM}})
    return pw, tg


def features():
    pw, tg = tables()
    return B.build(pw.drop("offense_pct"), tg), pw, tg


def week5(df):
    return df.filter(pl.col("game_id") == "g5")


def test_relief_games_leave_the_average_and_the_originals_are_kept():
    f, pw, tg = features()
    r = week5(FG.apply(f, pw, tg, "K1"))
    assert (r["p_n_w8"][0], r["p_attempts_w8"][0]) == (2, 70)          # 30 and 40
    assert (r["all_p_n_w8"][0], r["all_p_attempts_w8"][0]) == (4, 72)
    assert FG.changed(r).to_list() == [True]


def test_eligibility_reads_the_original_windows():
    f, pw, tg = features()
    g = FG.apply(f, pw, tg, "K1")
    for market in ("pass_att", "rush_att", "rec"):
        assert BL.eligible(g, market).to_list() == BL.eligible(f, market).to_list()


def test_the_listed_players_share_reads_the_original_windows():
    f, pw, tg = features()
    g = FG.apply(f, pw, tg, "K1")
    assert np.allclose(D.active_share(g, "attempts"), D.active_share(f, "attempts"), equal_nan=True)


def test_a_player_with_only_relief_games_keeps_them():
    f, pw, tg = features()
    r = week5(FG.apply(f, pw.with_columns(pl.lit(0.05).alias("offense_pct")), tg, "K1"))
    assert (r["p_n_w8"][0], r["p_attempts_w8"][0]) == (4, 72)


def test_listed_rank_moves_the_backup_up_when_the_starter_is_off_the_list():
    f = pl.DataFrame({"player_id": ["shough", "rattler", "wilson", "wr"], "game_id": ["g"] * 4, "team": ["NO"] * 4,
                      "position": ["QB", "QB", "QB", "WR"], "depth_rank": [1, 2, 3, 9]})
    listed = f.filter(pl.col("player_id") != "shough")
    out = dict(zip(*FG.listed_rank(f, listed).select("player_id", "depth_rank").to_dict(as_series=False).values()))
    assert out == {"shough": 1, "rattler": 1, "wilson": 2, "wr": 9}


def test_listed_rank_does_not_learn_who_was_inactive_from_a_table_without_his_row():
    listed = pl.DataFrame({"player_id": ["starter", "backup"], "game_id": ["g"] * 2, "team": ["NO"] * 2, "position": ["QB"] * 2, "depth_rank": [1, 2]})
    table = listed.filter(pl.col("player_id") == "backup")          # the starter was inactive on game day, so no row
    assert FG.listed_rank(table, listed)["depth_rank"].to_list() == [2]

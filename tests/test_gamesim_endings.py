"""Known answers for docs/gamesim_endings_declaration.md."""
import json

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import endings as EN, engine as E

COLS = ["game", "order", "sec", "qtr", "off", "lead", "kind", "td", "fg", "gave"]
# game 1: A leads by 3 late, runs 40 s, kneels 40 s, clock runs out. game 2: tied, goes to overtime, B kicks the winner.
HAND = [
    (1, 0, 200.0, 4, 0, 10.0, "snap", False, False, False),   # ahead 9+: next snap same team, 38 s
    (1, 1, 162.0, 4, 0, 10.0, "kick", False, False, True),    # punt: possession over
    (1, 2, 150.0, 4, 1, -10.0, "snap", True, False, False),   # behind 9+, touchdown: no value
    (1, 3, 140.0, 4, 0, 3.0, "snap", False, False, False),    # ahead 1-8, 40 s
    (1, 4, 100.0, 4, 0, 3.0, "snap", False, False, False),    # kneel: no next row
    (2, 0, 30.0, 4, 1, -3.0, "snap", False, False, False),    # behind 1-8, 6 s
    (2, 1, 24.0, 4, 1, -3.0, "kick", False, True, False),     # tying field goal
    (2, 2, 600.0, 5, 0, 0.0, "snap", False, False, True),
    (2, 3, 500.0, 5, 1, 0.0, "kick", False, True, False),     # winner
]


def hand():
    return pl.DataFrame(HAND, schema=COLS, orient="row")


def test_hand_cases():
    s = hand()
    assert EN.last_possession(s).sort("game")["end"].to_list() == ["clock ran out", "field goal"]
    ls = EN.late_seconds(s).sort("game", "seconds")
    assert ls.rows() == [(1, "ahead 9+", 38.0), (1, "ahead 1-8", 40.0), (2, "behind 1-8", 6.0)]
    g = EN.per_game(s, pl.DataFrame({"game": [1, 2], "margin": [-3.0, 3.0]}))
    m = EN.measure(g)
    assert m["Decided by 3"] == 1.0 and m["Went to overtime"] == 0.5 and m["Overtime games decided by 3"] == 1.0
    assert m["Last possession: clock ran out"] == 0.5 and m["3-point games, last possession: field goal"] == 0.5
    assert m["Seconds per snap, ahead 9+"] == 38.0 and m["Seconds per snap, behind 1-8"] == 6.0


def test_real_parser():
    base = dict(season_type="REG", game_id="g", qtr=4, posteam="A", score_differential=3, two_point_attempt=0, penalty=0,
                timeout=0, touchdown=0, field_goal_result=None, interception=0, fumble_lost=0, fourth_down_failed=0, safety=0,
                game_seconds_remaining=100, quarter_seconds_remaining=100)
    rows = [dict(base, play_id=1, play_type="run"),
            dict(base, play_id=2, play_type="no_play", timeout=1),                       # timeout: skipped
            dict(base, play_id=3, play_type="no_play", penalty=1, game_seconds_remaining=60),
            dict(base, play_id=4, play_type="field_goal", field_goal_result="missed", game_seconds_remaining=20),
            dict(base, play_id=5, play_type="kickoff", game_seconds_remaining=10),       # no touchdown: skipped
            dict(base, play_id=6, play_type="extra_point")]                              # skipped
    s = EN.real_snaps(pl.DataFrame(rows, infer_schema_length=None))
    assert s["kind"].to_list() == ["snap", "snap", "kick"] and s["gave"].to_list() == [False, False, True]
    assert EN.late_seconds(s)["seconds"].to_list() == [40.0, 40.0]


def _inputs(N):
    off = {f: np.zeros((N, 2)) for f in E.FACTORS}
    dfn = {f: np.zeros((N, 2)) for f in E.FACTORS}
    tb = E.Tables(json.loads((config.ROOT / "data" / "backtests" / "gamesim_league.json").read_text()))
    return tb, off, dfn, ([np.full(100, 75.0)], np.zeros(N, int)), np.full(N, 0.95), np.full(N, 2025)


def test_trace_changes_no_score_and_matches_margins():
    N = 2000
    tb, off, dfn, kick, xp, season = _inputs(N)
    a = E.simulate(tb, off, dfn, kick, xp, season, 0.0, seed=3)
    tr = []
    b = E.simulate(tb, off, dfn, kick, xp, season, 0.0, seed=3, trace=tr)
    assert np.array_equal(a[0], b[0]) and np.array_equal(a[1], b[1])
    s = EN.sim_snaps(tr, np.arange(N))
    assert s["game"].n_unique() == N                                     # every game has a late snap
    end = EN.last_possession(s).sort("game")["end"].to_numpy()
    margin = np.abs(a[0] - a[1])
    assert not np.any((end == "field goal") & (margin == 0) & ~np.isin(np.arange(N), s.filter(pl.col("qtr") == 5)["game"].to_numpy()))


def test_interceptions_go_to_the_team_that_threw_them():
    N = 1000
    tb, off, dfn, kick, xp, season = _inputs(N)
    off["int"][:, 0], off["int"][:, 1] = 2.0, -2.0
    roster = dict(tcum=np.tile([0.5, 1.0], (N, 2, 1)), cshift=np.zeros((N, 2, 2)), yscale=np.ones((N, 2, 2)),
                  rcum=np.tile([0.5, 1.0], (N, 2, 1)), rscale=np.ones((N, 2, 2)))
    counts = {}
    E.simulate(tb, off, dfn, kick, xp, season, 0.0, seed=1, roster=roster, counts=counts)
    ints = roster["out"]["int"]
    assert ints[:, 0].mean() > 10 * ints[:, 1].mean()
    assert np.array_equal(roster["out"]["tgt"].sum(2), counts["att"])     # every throw is a target of the thrower's own team

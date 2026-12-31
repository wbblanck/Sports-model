"""Known-answer checks for scripts/coverage_inputs.py and scripts/props_coverage.py."""
import sys
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
sys.path.insert(0, str(Path(__file__).parent))
import coverage_inputs as CI  # noqa: E402
import props_coverage as PC  # noqa: E402
import test_gamesim_shells as TG  # noqa: E402
from nflbet.gamesim import shells as SH  # noqa: E402


def frame(week, pid="wr1"):
    return pl.DataFrame({"player_id": [pid], "season": [2022], "week": [week], "team": ["A"], "opponent": ["B"], "position": ["WR"]})


def test_no_earlier_games_is_flagged_and_zero():
    d = TG.plays()
    st = SH.states(SH.ledger(d, {}), [(int(d["season"][0]), int(d["week"].min()))])
    f = frame(1).with_columns(pl.lit(d["season"][0]).cast(pl.Int64).alias("season"), pl.lit(int(d["week"].min())).cast(pl.Int64).alias("week"))
    v = CI.rows(f, st)
    assert v[0, -1] == 1 and not v[0, :-1].any()


def test_own_and_later_games_do_not_enter():
    d = TG.plays()
    y, w = int(d["season"][0]), 10
    team, opp = d["posteam"][0], d["defteam"][0]
    pid = d.filter(pl.col("posteam") == team)["receiver_player_id"].drop_nulls()[0]
    f = pl.DataFrame({"player_id": [pid], "season": [y], "week": [w], "team": [team], "opponent": [opp], "position": ["WR"]})
    full = CI.rows(f, SH.states(SH.ledger(d, {}), [(y, w)]))
    cut = CI.rows(f, SH.states(SH.ledger(d.filter(pl.col("week") < w), {}), [(y, w)]))
    ok = np.isfinite(full[0])                                           # the made-up season has no Cover 3 plays, so some are undefined
    assert full[0, -1] == 0 and ok.sum() >= 5 and np.allclose(full, cut, equal_nan=True)


def test_logistic_finds_a_planted_effect_and_not_noise():
    rng = np.random.default_rng(0)
    X, off = rng.normal(size=(20000, 3)), rng.normal(size=20000) * 0.3
    b, se = PC.logistic(X, off, (rng.random(20000) < PC.sig(off + 0.5 * X[:, 0] + 0.1)).astype(float))
    assert abs(b[0] - 0.5) < 0.06 and (np.abs(b[1:]) < 4 * se[1:]).all()


def lines(n):
    return pl.DataFrame({"season": [2024 + i % 2 for i in range(n)], "week": [1 + i % 18 for i in range(n)], "over": [0.5] * n, "under": [0.5] * n})


def test_sides_by_hand():
    over = np.array([True, False, True, False] * 50)
    p0, p1 = np.full(200, 0.4), np.where(over, 0.6, 0.4)                # always under, then always right
    r = PC.sides(lines(200), over, p0, p1)
    assert (r["without"], r["with"], r["diff"], r["changed"]) == (50.0, 100.0, 50.0, 100)
    assert r["return_without"] == 0.0 and r["return_with"] == 100.0 and r["chance_up"] == 1.0
    same = PC.sides(lines(200), over, p0, p0)
    assert same["diff"] == 0 and same["chance_up"] == 0.5 and same["p"] == 1.0


def test_f1_needs_price_and_model_and_makes_one_bet():
    o = pl.DataFrame({"game_id": ["g"] * 4, "player_id": ["p", "p", "q", "r"], "venue": ["A", "B", "A", "A"], "side": ["under", "under", "over", "over"],
                      "line": [4.5] * 4, "be": [0.50, 0.48, 0.50, 0.50], "bettable": [True] * 4, "n_ind": [2, 2, 2, 1], "_a": [0.4, 0.4, 0.45, 0.6],
                      **{f"fair_{k}": [0.52, 0.52, 0.52, 0.52] for k in ("proportional", "additive", "power", "shin")}})
    b = PC.f1(o, "_a")
    assert b.select("player_id", "venue").rows() == [("p", "B")]        # best price; q: model below break-even; r: one other book


def test_shuffle_keeps_each_season_s_rows():
    x = pl.DataFrame({"player_id": list("abcdef"), "game_id": list("uvwxyz"), "season": [1, 1, 1, 2, 2, 2], **{n: np.arange(6.0) for n in CI.NAMES}})
    s = CI.shuffled(x, 3)
    for y in (1, 2):
        assert sorted(s.filter(pl.col("season") == y)["cv_man"]) == sorted(x.filter(pl.col("season") == y)["cv_man"])

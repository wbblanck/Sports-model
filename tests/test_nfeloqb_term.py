"""Known answers for docs/nfeloqb_term_preregistration.md, on synthetic data only."""
import numpy as np
import polars as pl

from nflbet.ats import elo as E
from nflbet.gamesim import nfeloqb_term as T
from nflbet.gamesim import personnel as P

D0 = P._day("2020-09-01")


def states(rows):
    return T.with_day(pl.DataFrame(rows, schema={"player_id": pl.Utf8, "last_game_date": pl.Utf8, "current_value": pl.Float64,
                                                  "value_pre": pl.Float64, "last_game_season": pl.Int64}, orient="row"))


def test_hand_case_delta_and_elo_gain():
    # team HOME played game g1 with QBs a (30 dropbacks) and b (10); starter s today. Values: s 60, a 50, b 40.
    st = states([("s", "2020-08-20", 60.0, 60.0, 2020), ("a", "2020-08-20", 50.0, 50.0, 2020),
                 ("b", "2020-08-20", 40.0, 40.0, 2020)])
    rater = T.NQBRater(st, debut=0.0)
    qg = pl.DataFrame({"qb": ["a", "b"], "game_id": ["g1", "g1"], "team": ["HOM", "HOM"], "day": [D0 - 7, D0 - 7], "n": [30, 10]})
    sched = pl.DataFrame({"game_id": ["g2"], "game_type": ["REG"], "gameday": ["2020-09-01"], "home_team": ["HOM"],
                          "away_team": ["AWY"], "home_qb_id": ["s"], "away_qb_id": [None]})
    out = P.qb_delta(sched, qg, rater)
    got = dict(zip(out["team"], out["qb_delta"]))
    assert abs(got["HOM"] - 12.5) < 1e-9 and got["AWY"] == 0.0  # missing starter id -> delta 0
    games = pl.DataFrame({"game_id": ["g2"], "season": [2020], "week": [1], "home_team": ["HOM"], "away_team": ["AWY"],
                          "result": [3], "neutral": [True]})
    r = E.run(games, 25, 35, 0.5, {("g2", "HOM"): 12.5, ("g2", "AWY"): 0.0}, 2.0)
    assert abs(r["d"][0] - (E.START - E.START + 25.0)) < 1e-9


def test_no_lookahead_strictly_before_and_deleting_later_rows():
    st = states([("a", "2020-08-01", 10.0, 9.0, 2020), ("a", "2020-09-01", 99.0, 10.0, 2020), ("a", "2020-09-08", 77.0, 99.0, 2020)])
    r = T.NQBRater(st, debut=-1.0)
    assert r.rating("a", P._day("2020-09-01")) == 10.0  # a row dated the same day is never used
    assert r.rating("a", P._day("2020-09-02")) == 99.0
    assert r.rating("a", P._day("2020-07-31")) == -1.0  # debut
    cut = T.NQBRater(st.filter(pl.col("last_game_date") < "2020-09-01"), debut=-1.0)
    assert cut.rating("a", P._day("2020-08-15")) == r.rating("a", P._day("2020-08-15"))
    assert r.rating("zz", D0) == -1.0  # unknown quarterback -> debut


def test_debut_level_uses_first_rows_in_fit_seasons_only():
    st = states([("a", "2016-09-10", 5.0, 20.0, 2016), ("a", "2017-09-10", 6.0, 99.0, 2017),
                 ("b", "2018-09-10", 5.0, 30.0, 2018), ("c", "2012-09-10", 5.0, 500.0, 2012), ("d", "2022-09-10", 5.0, 700.0, 2022)])
    assert abs(T.debut_level(st, list(range(2016, 2021))) - 25.0) < 1e-12


def test_pick_vintage():
    cm = [("a", 100 * T.DAY), ("b", 103 * T.DAY + 5), ("c", 109 * T.DAY)]
    assert T.pick_vintage(cm, 105) == "b"          # newest before 00:00 of day 105
    assert T.pick_vintage(cm, 103) == "a"          # b is committed after midnight of day 103
    assert T.pick_vintage(cm, 120) is None         # newest is more than 8 days older
    assert T.pick_vintage(cm, 90) is None          # none before


def _sim(n, rng, kind):
    cl = np.repeat(np.arange(n // 10), 10)
    O, N = rng.normal(0, 3, n), None
    if kind == "mix":                               # margin = 0.7 O + 0.3 N + noise, both ratings informative
        N = 0.6 * O + rng.normal(0, 3, n)
        m = 0.7 * O + 0.3 * N + rng.normal(0, 8, n)
    elif kind == "O_only":                          # truth is O; N = O + noise
        N = O + rng.normal(0, 3, n)
        m = O + rng.normal(0, 8, n)
    else:                                           # truth is O; N is pure noise unrelated to anything
        N = rng.normal(0, 3, n)
        m = O + rng.normal(0, 8, n)
    return O, N, m, cl


def test_planted_signal_recovered():
    rng = np.random.default_rng(1)
    ok1 = ok2 = near = 0
    for _ in range(200):
        O, N, m, cl = _sim(3000, rng, "mix")
        s1, d1 = T.slope_boot(m - O, N - O, cl, B=300)
        s2, d2 = T.slope_boot(m - N, O - N, cl, B=300)
        near += abs(s1 - 0.3) < 0.15 and abs(s2 - 0.7) < 0.15
        ok1 += np.quantile(d1, 0.05) > 0
        ok2 += np.quantile(d2, 0.05) > 0
    assert near >= 180 and ok1 >= 180 and ok2 >= 180


def test_only_the_informative_rating_adds():
    rng = np.random.default_rng(2)
    p1 = p2 = 0
    for _ in range(200):
        O, N, m, cl = _sim(3000, rng, "O_only")
        s1, d1 = T.slope_boot(m - O, N - O, cl, B=300)
        s2, d2 = T.slope_boot(m - N, O - N, cl, B=300)
        p1 += np.quantile(d1, 0.05) > 0    # false positive: N adds to O
        p2 += np.quantile(d2, 0.05) > 0
    assert p1 <= 20 and p2 >= 190


def test_noise_not_found_and_same_rating_twice():
    rng = np.random.default_rng(3)
    hits = 0
    for _ in range(200):
        O, N, m, cl = _sim(3000, rng, "none")
        s, d = T.slope_boot(m - O, N - O, cl, B=300)
        lo, hi = np.quantile(d, [0.025, 0.975])
        hits += lo <= 0 <= hi
    assert hits >= 180
    s, d = T.slope_boot(m - O, O - O, cl, B=50)
    assert np.isnan(s) and np.isnan(d).all()


def test_holm_and_mean_boot():
    h = T.holm({"a": 0.001, "b": 0.03, "c": 0.5})
    assert h["a"] == (0.05 / 3, True) and h["b"][1] is False and h["c"][1] is False
    v = np.arange(100.0)
    mu, d = T.mean_boot(v, np.repeat(np.arange(10), 10), B=500)
    assert abs(mu - 49.5) < 1e-12 and 40 < d.mean() < 59

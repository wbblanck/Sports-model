"""Known answers for Test N's scoring (docs/engine_newmarkets_preregistration.md): hand cases, a planted better engine
found, noise not found, and a planted worse engine called worse."""
import sys

import numpy as np
import polars as pl

from nflbet.config import ROOT
from nflbet.engine import newtest as NT, outcomes as OC

sys.path.insert(0, str(ROOT / "scripts"))
import engine_test_new as TN  # noqa: E402


def test_scores_by_hand():
    # Distribution 0 or 2 with equal chance, outcome 1: E|X - y| = 1, E|X - X'| = 1, so CRPS = 0.5.
    cdf = np.array([[0.5, 0.5, 1.0]])
    assert np.allclose(NT.score_cdf("pass_td", cdf, np.array([1])), 0.5)
    assert np.allclose(NT.score_samples("pass_td", np.array([[0, 2] * 500]), np.array([1])), 0.5, atol=1e-3)
    # Anytime TD: P(1 or more) = 0.25; hit costs -ln 0.25, miss costs -ln 0.75.
    cdf = np.array([[0.75, 1.0], [0.75, 1.0]])
    assert np.allclose(NT.score_cdf("tds", cdf, np.array([2, 0])), [-np.log(0.25), -np.log(0.75)])
    x = np.array([[1, 0, 0, 0], [1, 0, 0, 0]])
    assert np.allclose(NT.score_samples("tds", x, np.array([1, 0])), [-np.log(0.25), -np.log(0.75)])


def test_means_fall_back_in_order():
    h = {"prev": [0.0, 4.0], "n_prev": [0, 2], "std": [0.0, 0.0], "n_std": [0, 0], "w8": [0.0, 3.0], "n_w8": [0, 1]}
    m = NT.means(h, mu_fit=1.0, b5=np.array([0.7, 0.9]))
    assert np.allclose(m["B1"], [0.7, 2.0])        # no last season: B3, then the band
    assert np.allclose(m["B2"], [0.7, 3.0])        # no games this season: last 8
    assert np.allclose(m["B3"], [0.7, 3.0])
    assert np.allclose(m["BS"], [1.0, 8 / 6])      # (0 + 4 + 4 x 1) / (0 + 2 + 4)


def test_empirical_cells_fall_back_when_thin():
    y = np.r_[np.zeros(100, int), np.full(5, 3)]
    t = NT.empirical(y, ["WR|1"] * 100 + ["WR|2"] * 5, ["WR"] * 105, kmax=4)
    cdf = NT.empirical_cdf(t, ["WR|1", "WR|2", "TE|0"], ["WR", "WR", "TE"])
    assert np.allclose(cdf[0], 1.0)                 # the full cell: all zeros
    assert np.isclose(cdf[1][0], 100 / 105)         # thin cell: the position's rows
    assert np.isclose(cdf[2][0], 100 / 105)         # unknown position: every row


def test_longest_outcome_by_hand():
    pbp = pl.DataFrame({"season_type": ["REG"] * 3, "two_point_attempt": [0, 0, 0], "game_id": ["g"] * 3,
                        "complete_pass": [1, 1, 0], "rush_attempt": [0, 0, 1], "receiver_player_id": ["wr", "wr", None],
                        "passer_player_id": ["qb", "qb", None], "rusher_player_id": [None, None, "rb"],
                        "receiving_yards": [12, 31, None], "rushing_yards": [None, None, -2]})
    d = {r["player_id"]: r for r in OC.longest(pbp).iter_rows(named=True)}
    assert d["wr"]["long_rec"] == 31 and d["qb"]["long_cmp"] == 31 and d["rb"]["long_rush"] == -2


def _noise(rng, weeks=36, rows=40):
    week = np.repeat(np.arange(weeks), rows)
    return rng.normal(0, 1, weeks * rows) + rng.normal(0, 0.1, weeks)[week], week


def test_planted_signal_found_and_noise_not():
    rng = np.random.default_rng(5)
    d, w = _noise(rng)
    assert NT.p_value(d - 0.3, w) < 0.001
    hits = sum(NT.p_value(*_noise(rng), n=2000) <= 0.05 for _ in range(200))
    assert hits <= 24                                # about 5% of 200; 24 is far in the tail
    tests = {"better": (0.0002, -0.3), "worse": (0.0002, 0.3), "noise": (0.6, -0.01), "close": (0.02, -0.1)}
    v = NT.verdicts(tests)
    assert [v[k][1] for k in tests] == ["PASS", "WORSE", "NOT SHOWN", "PASS"]
    assert np.isclose(v["better"][0], 0.05 / 4) and np.isclose(v["noise"][0], 0.05)


def test_holm_stops_at_the_first_failure():
    v = NT.verdicts({"a": (0.001, -1), "b": (0.04, -1), "c": (0.045, -1)})
    assert [v[k][1] for k in "abc"] == ["PASS", "NOT SHOWN", "NOT SHOWN"]


def test_p_value_uses_the_interval_draws():
    d, w = _noise(np.random.default_rng(2))
    m = NT.boot_means(d, w)
    from nflbet.engine import scoring as S
    _, lo, hi = S.paired_bootstrap(d, w)
    assert np.isclose(lo, np.quantile(m, 0.025)) and np.isclose(hi, np.quantile(m, 0.975))


def test_family_is_ten_and_samples_respect_position_and_usage():
    assert len(TN.TESTS) == 10
    base = {"p_n_w3": [3, 3, 3], "p_attempts_w3": [90, 0, 0], "p_carries_w3": [21, 45, 0], "p_targets_w3": [0, 0, 24],
            "position": ["QB", "RB", "WR"], "played": [True, True, False]}
    df = pl.DataFrame(base)
    assert TN.sample(df, "A", "pass_td").tolist() == [True, False, False]
    assert TN.sample(df, "A", "tds").tolist() == [True, True, False]          # the WR did not play
    assert TN.sample(df, "A", "rush_rec_yds").tolist() == [False, True, False]
    assert TN.sample(df, "B", "pass_rush_yds").tolist() == [True, False, False]
    assert TN.sample(df, "B", "rush_rec_yds").tolist() == [False, False, False]   # the RB has no targets

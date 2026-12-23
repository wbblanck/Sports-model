"""Hand cases for scripts/line_plus_model.py: chance over a line, side bets, the split of the level, and a planted model."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
L = pytest.importorskip("line_plus_model")


def test_chance_over_a_half_point_line():
    cdf = np.array([[0.2, 0.5, 0.9, 1.0]] * 4)
    assert L.over_from_cdf(cdf, np.array([0.5, 1.5, 2.5, np.nan]))[:3] == pytest.approx([0.8, 0.5, 0.1])
    runs = np.array([[0, 1, 2, 3], [-4, 0, 7, 9]])
    assert L.over_from_runs(runs, np.array([1.5, 6.5])).tolist() == [0.5, 0.5]
    assert np.isnan(L.over_from_cdf(cdf, np.array([np.nan] * 4))).all() and np.isnan(L.over_from_runs(runs, np.array([np.nan, np.nan]))).all()


def test_side_bets():
    ev, over = L.side_bets(np.array([0.60, 0.45, 0.30]), np.array([0.5, 0.5, 0.25]), np.array([0.55, 0.50, np.nan]))
    assert ev == pytest.approx([0.2, 0.1, 0.2]) and over.tolist() == [True, False, True]


def test_the_42_get_the_averages_half_only_if_it_passes():
    rng = np.random.default_rng(0)
    S = rng.normal(0, 1, (4, 1, 34)) + np.array([1.5, 0, 0, 0])[:, None, None]
    assert L.decide(S, 2000)[2] == L.LEVEL
    S[0] -= 1.5
    first, rest, level = L.decide(S, 2000)
    assert level == L.LEVEL / 2 and first > level and len(rest) == 3


class Fake(L.Props):
    def __init__(self, c, seed, n=9000):
        rng = np.random.default_rng(seed)
        self.stat = np.array(L.MARKETS)[rng.integers(0, len(L.MARKETS), n)]
        self.season, w = np.where(rng.random(n) < 0.5, 2024, 2025), rng.integers(2, 19, n)
        self.week = self.season * 100 + w
        self.weeks = np.unique(self.week)
        fair = L.LT.expit(rng.normal(0, 0.2, n))
        self.over, self.under = fair * 1.03, np.where(self.stat == "tds", np.nan, (1 - fair) * 1.03)
        self.price = {m: np.where(np.isnan(self.under), self.over, fair) for m in L.DEVIG}
        x, own = L.LT.logit(fair), rng.normal(0, 0.5, (3, n))
        self.view = {"constant_v1": x + own[0], "good": x + own[1], "gaps": np.where(rng.random(n) < 0.3, np.nan, x + own[2])}
        self.y = (rng.random(n) < L.LT.expit(x + c * own[1])).astype(float)


def test_planted_model_is_found_and_described():
    P = Fake(0.6, 1)
    p = L.LT.p_value(P.scores(P.y, ("constant_v1", "good", "gaps")))
    assert p[1].max() < 1e-4 < p[0].min() and p[2].min() > 1e-4
    d = L.describe(P, P.y, "good")
    assert d["c"]["power"] == pytest.approx(0.6, abs=0.15) and d["c_beside_constant_v1"] == pytest.approx(0.6, abs=0.15)
    assert d["logloss_2025"] < 0 and d["replay_2025"]["return"] > 0 and d["worth"]["share"] > 0.3
    assert L.describe(P, P.y, "gaps")["props"] == int(np.isfinite(P.view["gaps"]).sum())

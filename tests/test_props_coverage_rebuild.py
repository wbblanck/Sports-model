import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
R = pytest.importorskip("props_coverage_rebuild")

TS, P, Y = np.array([0.3, 0.5, 0.2]), np.array([0.6, 0.7, 0.65]), np.array([12.0, 8.0, 10.0])


def test_no_coverage_changes_nothing():
    for a, b in zip(R.split(TS, P, Y, np.zeros((3, 3)), (0.0, 0.0)), (TS, P, Y)):
        assert np.allclose(a, b, atol=1e-12)


def test_first_piece_moves_the_player_and_keeps_the_team():
    m = np.zeros((3, 3))
    m[0] = np.log([1.2, 1.05, 1.1])
    t, p, y = R.split(TS, P, Y, m, (0.0, 0.0))
    assert t[0] == pytest.approx(0.36 / 1.06) and t.sum() == pytest.approx(1)
    assert p[0] > P[0] and p[1] < P[1] and y[0] > Y[0] and y[1] < Y[1]
    assert (t * p).sum() == pytest.approx((TS * P).sum())
    assert (t * p * y).sum() == pytest.approx((TS * P * Y).sum())


def test_second_piece_moves_everyone():
    t, p, y = R.split(TS, P, Y, np.zeros((3, 3)), (0.1, 0.05))
    assert np.allclose(t, TS) and np.allclose(np.log(p / (1 - p)) - np.log(P / (1 - P)), 0.1) and np.allclose(y / Y, np.exp(0.05))


def test_simulator_rows():
    base = {"week": 5, "team": "LA", "catch": 0.7, "ypr": 10.0, "tgt_share": 0.2, "cmp": 0.65, "ypcmp": 11.0, "pos": "WR"}
    rows = [dict(base, player_id="a"), dict(base, player_id="b"), dict(base, player_id="q", pos="QB", tgt_share=0.0)]
    tab = {("a", "g"): (0.1, 0.0, 0.0, 0.2, 0.0), ("b", "g"): (0.0, 0.0, 0.0, 0.2, 0.0), ("q", "g"): (0.0, 0.0, 0.0, 0.2, 0.0)}
    x = R.moved_rows(rows, 2024, tab, {(5, R.SH.FRANCHISE.get("LA", "LA")): "g"})
    assert x[("a", 5)]["tgt_share"] > 0.2 > x[("b", 5)]["tgt_share"]
    assert x[("q", 5)]["cmp"] > 0.65 and x[("q", 5)]["ypcmp"] == 11.0 and rows[0]["tgt_share"] == 0.2


def test_catch_draw_mean_moves():
    draw = R.Beta(np.random.default_rng(0), np.array([0.4])).beta(np.array([60.0]), np.array([40.0]), size=(20000, 1)).mean()
    assert draw == pytest.approx(R.sig(np.log(1.5) + 0.4), abs=0.002)

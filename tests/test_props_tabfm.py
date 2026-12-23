"""TabFM arms (docs/props_tabfm_preregistration.md): hand cases, and planted signal found / noise not with the real weights."""
import sys
from pathlib import Path

import numpy as np
import pytest

from nflbet.engine import scoring as S
from nflbet.propsml import tabfm as F

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


def test_class_edges_few_values_each_its_own_class():
    y = np.array([0.0] * 6 + [1.0] * 3 + [2.0])
    assert F.class_edges(y).tolist() == [0.0, 1.0]
    assert F.labels(y, F.class_edges(y)).tolist() == [0] * 6 + [1] * 3 + [2]


def test_class_edges_many_values_cut_at_tenths_and_no_empty_class():
    y = np.arange(100, dtype=float)
    e = F.class_edges(y)
    assert e.tolist() == [9, 19, 29, 39, 49, 59, 69, 79, 89]
    assert np.bincount(F.labels(y, e)).tolist() == [10] * 10
    heavy = np.r_[np.zeros(60), np.arange(1.0, 41)]                    # six of the nine cuts fall on 0 and merge
    e = F.class_edges(heavy)
    assert e[0] == 0 and len(e) < 9 and np.bincount(F.labels(heavy, e)).min() > 0
    top = np.r_[np.arange(12.0), np.full(100, 12.0)]                   # a cut at the maximum would leave a class empty
    assert np.bincount(F.labels(top, F.class_edges(top))).min() > 0


def test_cls_cdf_hand_case():
    y_ctx = np.array([0.0, 0.0, 1.0, 3.0])                             # three classes: {0}, {1}, {3}
    F_ = F.cls_cdf(np.array([[0.5, 0.2, 0.3], [0.0, 0.0, 1.0]]), y_ctx, 4)
    assert np.allclose(F_, [[0.5, 0.7, 0.7, 1, 1], [0, 0, 0, 1, 1]])


def test_within_class_mass_below_zero_counts_at_zero():
    y = np.array([-3.0, 2.0])
    assert np.allclose(F.within_cdfs(y, np.array([]), 3), [[0.5, 0.5, 1, 1]])


def test_point_cdf_yards_and_counts():
    w = {"edges": np.array([]), "q": np.array([[-2.0, 0.0, 2.0, 4.0]])}
    assert np.allclose(F.point_cdf("rec_yds", w, np.array([1.0]), 5, ()), [[0.25, 0.5, 0.5, 0.75, 0.75, 1.0]])   # runs -1, 1, 3, 5
    got = F.point_cdf("rec", {"size": 50.0}, np.array([2.0]), 10, ("rec",))
    assert np.allclose(got, S.nb_cdf(np.array([2.0]), 50.0, 10))


def test_family_size_and_holm():
    import props_tabfm as P
    assert len(P.MARKETS) == 15 and P.FAMILY == 44
    assert P.engine_of("pass_cmp") is None and P.engine_of("pass_att") == "B-1.2 live"
    assert P.holm({"a": 0.001, "b": 0.02, "c": 0.04}, 3) == {"a", "b", "c"}
    assert P.holm({"a": 0.001, "b": 0.03}, 44) == {"a"}


def test_boot_finds_a_planted_difference_and_not_noise():
    import props_tabfm as P
    rng = np.random.default_rng(0)
    week = np.repeat(np.arange(30), 40)
    assert P.boot(rng.normal(-0.5, 1, 1200), week, draws=4000)["p"] < 0.001
    assert P.boot(rng.normal(0.0, 1, 1200), week, draws=4000)["p"] > 0.05


needs_weights = pytest.mark.skipif(not (F.WEIGHTS / "regression" / "model.safetensors").exists(), reason="TabFM weights absent")


@needs_weights
@pytest.mark.parametrize("signal", [True, False])
def test_planted_signal_found_noise_not(signal):
    pytest.importorskip("tabfm")
    rng = np.random.default_rng(3)
    X = rng.normal(size=(900, 8)).astype("float32")
    mean = np.exp(1.0 + 0.6 * X[:, 0] - 0.4 * X[:, 1]) if signal else np.full(900, 3.0)
    y = rng.negative_binomial(5, 5 / (5 + mean)).astype(float)
    Xc, yc, Xt, yt = X[:600], y[:600], X[600:], y[600:]
    free = S.crps(np.tile(np.searchsorted(np.sort(yc), np.arange(41), side="right") / len(yc), (300, 1)), yt)
    reg = F.point_cdf("rec", {"size": 5.0}, F.reg_means(F.load("regression"), Xc, yc, Xt, 1), 40, ("rec",))
    cls = F.cls_cdf(F.cls_probs(F.load("classification"), Xc, yc, Xt, 1), yc, 40)
    for cdf in (reg, cls):
        d, lo, hi = S.paired_bootstrap(S.crps(cdf, yt) - free, np.arange(300) % 30)
        assert (hi < 0) if signal else (d > -0.01 * free.mean())

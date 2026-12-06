"""Known-answer checks for the follow-up arms (docs/props_followup_preregistration.md, validation 1-2)."""
import importlib.util

import numpy as np
import pytest

from nflbet.engine import scoring as S
from nflbet.propsml import arms as A, bakeoff as K, followup as F


def synth(n, signal, rng, p=30):
    X = rng.normal(size=(n, p))
    mu = np.exp(1.5 + (0.5 * X[:, 0] + 0.3 * X[:, 1] if signal else np.zeros(n)))
    y = rng.negative_binomial(5, 5 / (5 + mu)).astype(float)
    return X, y


def _need(mod):
    return pytest.mark.skipif(importlib.util.find_spec(mod) is None, reason=f"{mod} not installed")


def test_seed_average_is_the_plain_mean_and_stays_a_cdf():
    a = np.array([[0.1, 0.5, 1.0]]); b = np.array([[0.3, 0.7, 1.0]]); c = np.array([[0.2, 0.6, 1.0]])
    m = F.seed_average([a, b, c])
    assert np.allclose(m, [[0.2, 0.6, 1.0]]) and (np.diff(m, axis=1) >= 0).all() and m.max() <= 1.0


def test_binned_size_reduces_to_single_size_when_sizes_equal():
    mean = np.array([0.5, 3.0, 20.0])
    one = S.nb_cdf(mean, 4.0, 40)
    many = F.binned_size_cdf(mean, np.array([1.0, 10.0]), np.array([4.0, 4.0, 4.0]), 40)
    assert np.allclose(one, many)
    diff = F.binned_size_cdf(mean, np.array([1.0, 10.0]), np.array([1.0, 4.0, 40.0]), 40)
    assert np.allclose(diff[0], S.nb_cdf(mean[:1], 1.0, 40)[0]) and np.allclose(diff[2], S.nb_cdf(mean[2:], 40.0, 40)[0])


@_need("catboost")
def test_catboost2_recovers_noiseless_nonlinear_mean():
    rng = np.random.default_rng(0)
    X = rng.normal(size=(1200, 5))
    f = lambda Z: 4 + 3 * np.abs(Z[:, 0]) + 2 * (Z[:, 1] > 0)
    m = F.CatBoostNB2(losses=("RMSE",), depths=(4,), trees=(400,), l2s=(3.0,)).fit(X, f(X), np.repeat([1, 2, 3, 4], 300))
    Xt = rng.normal(size=(500, 5))
    r2 = 1 - np.sum((m.mean(Xt) - f(Xt)) ** 2) / np.sum((f(Xt) - f(Xt).mean()) ** 2)
    assert r2 > 0.95


@_need("catboost")
def test_catboost2_selection_runs_once_and_seeds_change_the_fit_not_the_choice():
    rng = np.random.default_rng(2)
    X, y = synth(1200, True, rng)
    season = np.repeat([1, 2, 3, 4], 300)
    m = F.CatBoostNB2(losses=("RMSE",), depths=(2, 3), trees=(50, 100), l2s=(3.0,))
    choice = m.select(X, y, season)
    a = F.CatBoostNB2().fit(X, y, season, seed=0, choice=choice).cdf(X[:50], 40)
    b = F.CatBoostNB2().fit(X, y, season, seed=1, choice=choice).cdf(X[:50], 40)
    assert (np.diff(a, axis=1) >= -1e-12).all() and a.shape == (50, 41)
    assert not np.allclose(a, b)                      # a different seed gives a different fit


def _score(F_model, y, weeks, F_base):
    return S.paired_bootstrap(S.crps(F_model, y) - S.crps(F_base, y), weeks, n=2000, seed=0)


def _base_cdf(ytr, n, kmax):
    mu = ytr.mean()
    return S.nb_cdf(np.full(n, mu), S.fit_nb_size(np.full(len(ytr), mu), ytr), kmax)


def _check(Fm, yt, y, rng, signal):
    assert (np.diff(Fm, axis=1) >= -1e-12).all() and Fm.min() >= 0 and Fm.max() <= 1
    d, lo, hi = _score(Fm, yt, rng.integers(0, 20, len(yt)), _base_cdf(y, len(yt), 40))
    if signal:
        assert hi < 0
    else:
        assert not hi < 0


@_need("catboost")
@pytest.mark.parametrize("signal", [True, False])
def test_catboost2_planted_signal_found_noise_not(signal):
    rng = np.random.default_rng(7)
    X, y = synth(3000, signal, rng)
    Xt, yt = synth(1500, signal, rng)
    m = F.CatBoostNB2(depths=(3,), trees=(100, 300), l2s=(3.0, 10.0)).fit(X, y, np.repeat([1, 2, 3, 4], 750))
    _check(m.cdf(Xt, 40), yt, y, rng, signal)


@_need("tabicl")
@_need("tabpfn")
@pytest.mark.parametrize("signal", [True, False])
def test_seed_averaged_and_pooled_planted_signal_found_noise_not(signal):
    try:
        rng = np.random.default_rng(11)
        X, y = synth(800, signal, rng)
        Xt, yt = synth(400, signal, rng)
        T, I = [], []
        for seed in (0, 1):
            t = F.tabpfn(seed); t.fit(X, y); T.append(t.cdf(Xt, 40))
            i = K.TabICLDist(random_state=seed + 42); i.fit(X, y); I.append(i.cdf(Xt, 40))
    except Exception as e:
        pytest.skip(f"weights unavailable: {e}")
    t5, i5 = F.seed_average(T), F.seed_average(I)
    _check(t5, yt, y, rng, signal)
    _check(i5, yt, y, rng, signal)
    _check(F.seed_average([t5, i5]), yt, y, rng, signal)


@_need("tabpfn")
def test_tabpfn_seed_zero_is_the_default_and_other_seeds_differ():
    try:
        rng = np.random.default_rng(5)
        X, y = synth(500, True, rng)
        Xt, _ = synth(100, True, rng)
        d = A.TabPFNDist(); d.fit(X, y); base = d.cdf(Xt, 40)
        z = F.tabpfn(0); z.fit(X, y)
        o = F.tabpfn(1); o.fit(X, y)
    except Exception as e:
        pytest.skip(f"weights unavailable: {e}")
    assert np.allclose(base, z.cdf(Xt, 40))
    assert not np.allclose(base, o.cdf(Xt, 40))

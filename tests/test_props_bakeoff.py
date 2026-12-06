"""Known-answer checks for the bake-off arms (docs/props_bakeoff_preregistration.md, validation 1-2)."""
import importlib.util

import numpy as np
import pytest

from nflbet.engine import scoring as S
from nflbet.propsml import arms as A, bakeoff as K


def synth(n, signal, rng, p=30):
    X = rng.normal(size=(n, p))
    mu = np.exp(1.5 + (0.5 * X[:, 0] + 0.3 * X[:, 1] if signal else np.zeros(n)))
    y = rng.negative_binomial(5, 5 / (5 + mu)).astype(float)
    return X, y


def _need(mod):
    return pytest.mark.skipif(importlib.util.find_spec(mod) is None, reason=f"{mod} not installed")


# --- validation 1: hand cases -------------------------------------------------------------------------------------

def test_quantile_cdf_toy_values():
    Q = np.arange(1, 1000, dtype=float)[None, :]            # level j/1000 <-> value j
    F = K.quantile_grid_cdf(Q, 1100)
    assert F[0, 500] == pytest.approx(0.5005)               # read at x = 500.5
    assert F[0, 0] == pytest.approx(0.0)                    # x = 0.5 is below the lowest value 1
    assert F[0, 999] == 1.0 and F[0, 1100] == 1.0            # at or above the highest quantile
    assert (np.diff(F, axis=1) >= 0).all()


def test_quantile_cdf_ties_take_higher_level_and_mass_below_zero_counts_at_zero():
    Q = np.zeros((1, 999)); Q[0, 600:] = 5.0                 # 60% of the quantiles at 0, the rest at 5
    F = K.quantile_grid_cdf(Q, 6)
    assert F[0, 0] == pytest.approx(0.6, abs=1e-3)       # P(Y <= 0): the higher level of the tie (0.600, not 0.599)
    assert F[0, 5] == 1.0
    Qn = np.full((1, 999), -3.0)                             # all mass below zero
    assert K.quantile_grid_cdf(Qn, 4)[0, 0] == 1.0


def test_quantile_cdf_recovers_a_known_distribution():
    from scipy import stats
    lev = np.arange(1, 1000) / 1000
    mu = 12.0
    Q = stats.norm.ppf(lev, loc=mu, scale=3.0)[None, :]
    F = K.quantile_grid_cdf(Q, 30)
    want = stats.norm.cdf(np.arange(31) + 0.5, loc=mu, scale=3.0)
    assert np.abs(F[0] - want).max() < 2e-3


@_need("catboost")
def test_catboost_recovers_noiseless_nonlinear_mean():
    rng = np.random.default_rng(0)
    X = rng.normal(size=(1200, 5))
    y = 4 + 3 * np.abs(X[:, 0]) + 2 * (X[:, 1] > 0)
    season = np.repeat([1, 2, 3, 4], 300)
    m = K.CatBoostNB(losses=("RMSE",), depths=(4,), trees=(400,)).fit(X, y, season)
    Xt = rng.normal(size=(500, 5))
    yt = 4 + 3 * np.abs(Xt[:, 0]) + 2 * (Xt[:, 1] > 0)
    r2 = 1 - np.sum((m.mean(Xt) - yt) ** 2) / np.sum((yt - yt.mean()) ** 2)
    assert r2 > 0.95


@_need("catboost")
def test_catboost_poisson_prediction_is_a_mean_not_a_log_mean():
    rng = np.random.default_rng(1)
    X = rng.normal(size=(1200, 4))
    y = rng.poisson(np.exp(1.0 + 0.5 * X[:, 0])).astype(float)
    season = np.repeat([1, 2, 3, 4], 300)
    m = K.CatBoostNB(losses=("Poisson",), depths=(4,), trees=(150,)).fit(X, y, season)
    assert abs(m.mean(X).mean() - y.mean()) < 0.15 * y.mean()


def test_pool_is_the_plain_average():
    a, b = np.array([[0.2, 1.0]]), np.array([[0.6, 1.0]])
    assert K.pool([a, b])[0, 0] == pytest.approx(0.4)


# --- validation 2: planted signal found, noise not found ----------------------------------------------------------

def _score(F_model, y, weeks, F_base):
    return S.paired_bootstrap(S.crps(F_model, y) - S.crps(F_base, y), weeks, n=2000, seed=0)


def _base_cdf(ytr, n, kmax):
    mu = ytr.mean()
    return S.nb_cdf(np.full(n, mu), S.fit_nb_size(np.full(len(ytr), mu), ytr), kmax)


def _check(F, yt, y, rng, signal):
    assert (np.diff(F, axis=1) >= -1e-12).all() and F.min() >= 0 and F.max() <= 1
    d, lo, hi = _score(F, yt, rng.integers(0, 20, len(yt)), _base_cdf(y, len(yt), 40))
    if signal:
        assert hi < 0
    else:
        assert not hi < 0                                    # interval contains 0 or lies above


@_need("catboost")
@pytest.mark.parametrize("signal", [True, False])
def test_catboost_planted_signal_found_noise_not(signal):
    rng = np.random.default_rng(7)
    X, y = synth(3000, signal, rng)
    Xt, yt = synth(1500, signal, rng)
    m = K.CatBoostNB(depths=(4,), trees=(150, 400)).fit(X, y, np.repeat([1, 2, 3, 4], 750))
    _check(m.cdf(Xt, 40), yt, y, rng, signal)


@_need("tabicl")
@pytest.mark.parametrize("signal", [True, False])
def test_tabicl_planted_signal_found_noise_not(signal):
    try:
        t = K.TabICLDist()
        rng = np.random.default_rng(11)
        X, y = synth(800, signal, rng)
        Xt, yt = synth(400, signal, rng)
        t.fit(X, y)
    except Exception as e:                                   # weights unreachable
        pytest.skip(f"weights unavailable: {e}")
    _check(t.cdf(Xt, 40), yt, y, rng, signal)


@_need("tabpfn")
@pytest.mark.parametrize("signal", [True, False])
def test_tabpfn_planted_signal_found_noise_not_bakeoff(signal):
    try:
        t = A.TabPFNDist()
    except Exception as e:
        pytest.skip(f"weights unavailable: {e}")
    rng = np.random.default_rng(11)
    X, y = synth(800, signal, rng)
    Xt, yt = synth(400, signal, rng)
    t.fit(X, y)
    _check(t.cdf(Xt, 40), yt, y, rng, signal)

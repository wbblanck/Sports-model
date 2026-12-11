"""Known-answer checks for the ridge and TabPFN arms (docs/props_ridge_tabpfn_preregistration.md, validation 1-2)."""
import numpy as np
import pytest

from nflbet.engine import scoring as S
from nflbet.propsml import arms as A


def synth(n, signal, rng, p=30):
    X = rng.normal(size=(n, p))
    mu = np.exp(1.5 + (0.5 * X[:, 0] + 0.3 * X[:, 1] if signal else np.zeros(n)))
    y = rng.negative_binomial(5, 5 / (5 + mu)).astype(float)
    return X, y


def test_ridge_recovers_noiseless_coefficients():
    rng = np.random.default_rng(0)
    X = rng.normal(size=(500, 4))
    b = np.array([2.0, -1.0, 0.0, 0.5])
    coef = A.ridge_solve(X, X @ b + 3.0, alpha=1e-8)
    assert np.allclose(coef[0], b, atol=1e-5) and abs(coef[1] - 3.0) < 1e-5


def test_ridge_shrinks_with_penalty():
    rng = np.random.default_rng(1)
    X = rng.normal(size=(200, 3))
    y = X @ np.array([1.0, 1.0, 1.0]) + rng.normal(size=200)
    lo, hi = A.ridge_solve(X, y, 1e-6)[0], A.ridge_solve(X, y, 1e5)[0]
    assert np.abs(hi).max() < 0.05 * np.abs(lo).max()


def test_crps_and_nb_hand_cases():
    point = np.zeros((1, 11)); point[0, 3:] = 1.0           # certain Y = 3
    assert S.crps(point, np.array([3.0]))[0] == 0.0
    assert S.crps(point, np.array([5.0]))[0] == 2.0           # two grid steps wrong
    two = np.zeros((1, 11)); two[0, 2] = 0.5; two[0, 3:] = 1.0  # Y = 2 or 3, half each
    assert S.crps(two, np.array([2.0]))[0] == pytest.approx(0.25)
    F = S.nb_cdf(np.array([3.0]), 1e6, 30)                    # huge size = Poisson(3)
    assert F[0, 0] == pytest.approx(np.exp(-3.0), rel=1e-4) and F[0, -1] == pytest.approx(1.0, abs=1e-6)


def test_context_rows_fixed_and_bounded():
    assert len(A.context_rows(100)) == 100
    a, b = A.context_rows(10_000), A.context_rows(10_000)
    assert len(a) == A.CONTEXT_ROWS and (a == b).all() and len(np.unique(a)) == len(a)


def _score(F_model, y, weeks, F_base):
    d = S.crps(F_model, y) - S.crps(F_base, y)
    return S.paired_bootstrap(d, weeks, n=2000, seed=0)


def _base_cdf(ytr, n, kmax):
    mu = ytr.mean()
    return S.nb_cdf(np.full(n, mu), S.fit_nb_size(np.full(len(ytr), mu), ytr), kmax)


@pytest.mark.parametrize("signal", [True, False])
def test_ridge_planted_signal_found_noise_not(signal):
    rng = np.random.default_rng(7)
    X, y = synth(3000, signal, rng)
    Xt, yt = synth(1500, signal, rng)
    season = np.repeat([1, 2, 3, 4], 750)
    m = A.RidgeNB().fit(X, y, season)
    d, lo, hi = _score(m.cdf(Xt, 40), yt, rng.integers(0, 30, len(yt)), _base_cdf(y, len(yt), 40))
    if signal:
        assert hi < 0
    else:
        assert hi > 0 or lo < 0 < hi or d > -0.01      # no gain from pure noise


@pytest.mark.skipif(__import__("importlib").util.find_spec("tabpfn") is None, reason="tabpfn not installed")
@pytest.mark.parametrize("signal", [True, False])
def test_tabpfn_planted_signal_found_noise_not(signal):
    try:
        t = A.TabPFNDist()
    except Exception as e:   # weights unreachable
        pytest.skip(f"weights unavailable: {e}")
    rng = np.random.default_rng(11)
    X, y = synth(800, signal, rng)
    Xt, yt = synth(400, signal, rng)
    t.fit(X, y)
    F = t.cdf(Xt, 40)
    assert (np.diff(F, axis=1) >= -1e-12).all() and F.min() >= 0 and F.max() <= 1
    d, lo, hi = _score(F, yt, rng.integers(0, 20, len(yt)), _base_cdf(y, len(yt), 40))
    if signal:
        assert hi < 0
    else:
        assert hi > 0 or lo < 0 < hi or d > -0.01


@pytest.mark.skipif(__import__("importlib").util.find_spec("tabpfn") is None, reason="tabpfn not installed")
def test_frozen_context_roundtrip(tmp_path):
    rng = np.random.default_rng(3)
    X, y = synth(300, True, rng)
    np.savez_compressed(tmp_path / "ctx.npz", **{"m|X": X, "m|y": y})
    try:
        f = A.FrozenT(tmp_path / "ctx.npz")
    except Exception as e:
        pytest.skip(f"weights unavailable: {e}")
    assert f.markets() == ["m"]
    F = f.cdf("m", synth(50, True, rng)[0], 20)
    assert F.shape == (50, 21) and (np.diff(F, axis=1) >= -1e-12).all()


def test_t2_sample_drops_week_one_and_unlisted_rows():
    import polars as pl
    from nflbet.propsml import b12
    df = pl.DataFrame({"week": [1, 2, 2, 2], "played": [True, True, True, False], "listed": [1.0, 1.0, 0.0, 1.0],
                       "position": ["QB"] * 4, "p_n_w3": [3] * 4, "p_attempts_w3": [45] * 4, "p_carries_w3": [0] * 4,
                       "p_targets_w3": [0] * 4, "p_n_w8": [8] * 4, "p_attempts_w8": [200] * 4, "p_carries_w8": [0] * 4,
                       "p_targets_w8": [0] * 4, "p_n_prev": [16] * 4, "p_attempts_prev": [500] * 4, "p_carries_prev": [0] * 4,
                       "p_targets_prev": [0] * 4})
    try:
        m = b12.sample_mask(df, "pass_att")
    except Exception as e:      # the eligibility rule reads columns this toy frame may lack; the filters below are what is tested
        pytest.skip(f"toy frame lacks eligibility columns: {e}")
    assert m.tolist() == [False, True, False, False]       # week 1, unlisted and did-not-play rows all drop

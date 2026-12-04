import numpy as np

from nflbet.props import calibration as C


def test_grid_and_zero_is_current():
    assert C.K_GRID[0] == -0.30 and C.K_GRID[-1] == 0.30 and 0.0 in C.K_GRID
    p = np.array([10.0, 20.0, 30.0])
    assert np.allclose(C.adjust(p, 0.0), p)


def test_hand_case_exact_scale():
    p = np.array([10.0, 20.0, 40.0])
    assert C.fit_k(p, p * np.exp(-0.05)) == -0.05           # outcomes exactly 5% lower: grid point -0.05
    assert C.fit_k(p, p) == 0.0


def test_planted_bias_found_and_noise_not():
    rng = np.random.default_rng(5)
    n = 6000
    p = rng.uniform(30, 150, n)
    k = C.fit_k(p, p * np.exp(-0.06) + rng.normal(0, 10, n))
    assert -0.08 <= k <= -0.04
    k0 = C.fit_k(p, p + rng.normal(0, 10, n))
    assert abs(k0) <= 0.02


def test_ties_prefer_smaller_abs():
    p = np.array([10.0, 10.0])
    y = np.array([10.0 * np.exp(0.01), 10.0 * np.exp(-0.01)])   # mean is exactly proj: k = 0 beats both +/-0.01
    assert C.fit_k(p, y) == 0.0

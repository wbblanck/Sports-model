"""Known-answer checks for src/nflbet/quant/paired.py (docs/nfelo_benchmark_preregistration.md, checks 1, 4, 5)."""
import numpy as np

from nflbet.quant import paired as P
from nflbet.quant.stats import holm


def test_hand_case_and_sign_convention():
    # nfelo line -3.0 (home favored by 3) -> predicted margin +3; actual +10; Elo fair +1
    nfelo = P.line_to_margin([-3.0])
    assert nfelo[0] == 3.0
    d = P.abs_err_diff([1.0], nfelo, [10.0])
    assert d[0] == 2.0  # |1-10| - |3-10| = 9 - 7
    assert P.line_to_margin([2.5])[0] == -2.5  # home underdog


def test_exact_p_small_n():
    # all four differences positive: only 2 of 16 sign vectors reach |mean| (all + or all -) -> p = 2/16
    assert abs(P.sign_flip_p([1.0, 2.0, 3.0, 4.0]) - 2 / 16) < 1e-12
    assert P.sign_flip_p([1.0, -1.0]) == 1.0


def _sim(rng, n, sd_a, sd_b, rho=0.8):
    m = rng.normal(0, 13.5, n)
    base = rng.normal(0, 1, n)
    ea = sd_a * (rho * base + np.sqrt(1 - rho ** 2) * rng.normal(0, 1, n))
    eb = sd_b * (rho * base + np.sqrt(1 - rho ** 2) * rng.normal(0, 1, n))
    return m + ea, m + eb, m


def test_noise_not_found():
    rng = np.random.default_rng(11)
    runs, rej = 1000, 0
    for _ in range(runs):
        a, b, m = _sim(rng, 250, 9.0, 9.0)
        rej += P.sign_flip_p(P.abs_err_diff(a, b, m), n_flips=2000, seed=int(rng.integers(1_000_000_000))) < 0.05
    assert 0.03 <= rej / runs <= 0.07


def test_planted_signal_found():
    rng = np.random.default_rng(12)
    runs, rej = 200, 0
    for _ in range(runs):
        a, b, m = _sim(rng, 250, 10.0, 7.0, rho=0.9)
        d = P.abs_err_diff(a, b, m)
        rej += P.sign_flip_p(d, n_flips=2000, seed=1) < 0.05
    assert rej / runs >= 0.8


def test_label_and_holm():
    assert P.label(0.2, True, "Elo", "nfelo") == "nfelo smaller error"
    assert P.label(-0.2, True, "Elo", "nfelo") == "Elo smaller error"
    assert P.label(0.2, False, "Elo", "nfelo") == "no difference shown"
    assert holm({"H1": 0.02, "H2": 0.04}) == {"H1": True, "H2": True}
    assert holm({"H1": 0.03, "H2": 0.04}) == {"H1": False, "H2": False}


def test_power_table():
    assert abs(P.min_detectable(250, 3.06, 0.05) - 0.542) < 0.001


def test_brier_hand_case():
    # forecast A says 0.7, B says 0.6, home won: A loss 0.09, B loss 0.16, diff = -0.07 (A better)
    assert abs(P.brier_diff([0.7], [0.6], [1])[0] - (-0.07)) < 1e-12


def test_encompassing_recovers_known_weight():
    rng = np.random.default_rng(5)
    n = 4000
    base = rng.normal(0, 4, n)
    other = base + rng.normal(0, 3, n)
    m = base + 0.5 * (other - base) + rng.normal(0, 13, n)
    r = P.encompass(m, base, other)
    assert abs(r["lam"] - 0.5) < 0.2
    # planted: truth is exactly `other` (lam = 1): lam=1 not rejected, lam=0 rejected
    m2 = other + rng.normal(0, 5, n)
    r2 = P.encompass(m2, base, other)
    assert r2["p_lam0"] < 1e-6 and r2["p_lam1"] > 0.01


def test_encompassing_null_size():
    rng = np.random.default_rng(6)
    rej0 = rej1 = 0
    runs = 1000
    for _ in range(runs):
        n = 250
        base = rng.normal(0, 4, n)
        other = base + rng.normal(0, 3, n)
        m0 = base + rng.normal(0, 13, n)  # lam = 0
        m1 = other + rng.normal(0, 13, n)  # lam = 1
        rej0 += P.encompass(m0, base, other)["p_lam0"] < 0.05
        rej1 += P.encompass(m1, base, other)["p_lam1"] < 0.05
    assert 0.03 <= rej0 / runs <= 0.075 and 0.03 <= rej1 / runs <= 0.075


def test_dm_hln_matches_permutation_on_normal_noise():
    rng = np.random.default_rng(8)
    d = rng.normal(0.3, 3, 250)
    _, p_dm, df = P.dm_hln(d)
    assert df == 249 and abs(p_dm - P.sign_flip_p(d, n_flips=50_000)) < 0.03

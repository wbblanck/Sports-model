"""Known answers for docs/data_checks_preregistration.md: hand cases, then a planted signal found and noise not."""
import numpy as np

from nflbet.audit import datachecks as D


def test_association_matches_hand_numbers():
    x = np.tile([0.0, 1.0], 150)
    r = x * 2 + np.tile([-1.0, -1.0, 1.0, 1.0], 75)          # slope 2, noise uncorrelated with x
    a = D.association(x, r, np.arange(x.size))
    assert abs(a["r"] - 1 / np.sqrt(2)) < 1e-12              # var(signal) = var(noise) = 1
    assert a["n"] == 300 and a["t"] > D.FLAG_T


def test_not_run_when_too_few_or_nearly_constant():
    rng = np.random.default_rng(0)
    r = rng.normal(size=1000)
    assert D.association(r[:199], r[:199], np.arange(199)) is None
    x = np.zeros(1000)
    x[:19] = 1
    assert D.association(x, r, np.arange(1000)) is None


def test_missing_rows_are_dropped():
    rng = np.random.default_rng(1)
    x, r = rng.normal(size=500), rng.normal(size=500)
    x[:100] = np.nan
    r[100:150] = np.nan
    assert D.association(x, r, np.arange(500))["n"] == 350


def test_planted_leak_found_and_noise_not():
    rng = np.random.default_rng(2)
    n = 3000
    margin = rng.normal(0, 13, n)                            # what the line missed
    past = rng.normal(0, 13, (n, 4))
    leaky = (past.sum(1) + margin) / 5                       # last-5 average that includes this game
    assert D.association(leaky, margin, np.arange(n))["t"] > D.FLAG_T
    flags = sum(abs(D.association(rng.normal(size=n), margin, np.arange(n))["t"]) >= D.FLAG_T for _ in range(2000))
    assert flags <= 1


def test_clustering_widens_the_error_when_rows_repeat():
    rng = np.random.default_rng(3)
    x, r = rng.normal(size=300), rng.normal(size=300)
    once = D.association(x, r, np.arange(300))
    ten = D.association(np.repeat(x, 10), np.repeat(r, 10), np.repeat(np.arange(300), 10))
    assert abs(ten["t"] - once["t"]) < 0.02 * abs(once["t"]) + 0.02      # copies add no information


def test_holm():
    assert D.holm_adjusted([0.01, 0.04, 0.03]).round(10).tolist() == [0.03, 0.06, 0.06]


def test_agreement():
    a = D.agreement([1, 2, 3, np.nan], [1, 2, 4, 5])
    assert (a["n"], a["agree"], a["ours_minus_official"], a["passes"]) == (3, 2, -1.0, False)
    assert D.agreement(np.ones(1000), np.ones(1000))["passes"]

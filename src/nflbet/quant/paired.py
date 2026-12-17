"""Paired forecast comparison used by docs/nfelo_benchmark_preregistration.md. Pure functions: no data, no I/O.

d_g = |A_g - m_g| - |B_g - m_g| (positive: forecast B has the smaller error). Verdict test: two-sided sign-flip
permutation test on d. Intervals: game-level and cluster bootstrap, descriptive."""
from __future__ import annotations

import numpy as np


def abs_err_diff(a, b, margin) -> np.ndarray:
    a, b, m = (np.asarray(x, float) for x in (a, b, margin))
    return np.abs(a - m) - np.abs(b - m)


def line_to_margin(home_line):
    """nfelo/lines.csv lines are negative when the home team is favored: predicted home margin = minus the line."""
    return -np.asarray(home_line, float)


def sign_flip_p(d, n_flips: int = 100_000, seed: int = 7) -> float:
    """Two-sided p for mean(d) = 0: share of random sign vectors whose |mean| is at least the observed |mean|
    (observed included, so p > 0). Exact enumeration when 2**n is at most n_flips."""
    d = np.asarray(d, float)
    n = len(d)
    obs = abs(d.mean())
    tol = 1e-12 * max(1.0, float(np.abs(d).max()) if n else 1.0)
    if n <= 16 and 2 ** n <= n_flips:
        bits = (np.arange(2 ** n)[:, None] >> np.arange(n)) & 1
        means = np.abs(((2 * bits - 1) * d).mean(axis=1))
        return float((means >= obs - tol).mean())
    rng = np.random.default_rng(seed)
    hits = 0
    done = 0
    while done < n_flips:
        k = min(5000, n_flips - done)
        s = rng.integers(0, 2, size=(k, n), dtype=np.int8) * 2 - 1
        hits += int((np.abs((s * d).mean(axis=1)) >= obs - tol).sum())
        done += k
    return (hits + 1) / (n_flips + 1)


def boot_ci(d, clusters=None, level: float = 0.95, b: int = 2000, seed: int = 7):
    """Percentile interval for mean(d); resamples games, or whole clusters when `clusters` is given."""
    d = np.asarray(d, float)
    rng = np.random.default_rng(seed)
    if clusters is None:
        ms = np.array([d[rng.integers(0, len(d), len(d))].mean() for _ in range(b)])
    else:
        c = np.asarray(clusters)
        ids = np.unique(c)
        grp = [d[c == i] for i in ids]
        ms = np.array([np.concatenate([grp[j] for j in rng.integers(0, len(ids), len(ids))]).mean() for _ in range(b)])
    lo = (1 - level) / 2
    return float(np.quantile(ms, lo)), float(np.quantile(ms, 1 - lo))


def label(mean_d: float, rejected: bool, a_name: str, b_name: str) -> str:
    if not rejected:
        return "no difference shown"
    return f"{b_name} smaller error" if mean_d > 0 else f"{a_name} smaller error"


def min_detectable(n: int, sd: float, alpha: float = 0.05, power: float = 0.8) -> float:
    from statistics import NormalDist
    z = NormalDist().inv_cdf
    return (z(1 - alpha / 2) + z(power)) * sd / n ** 0.5

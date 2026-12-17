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


def brier_diff(p_a, p_b, home_win) -> np.ndarray:
    """Per-game (p_a - y)^2 - (p_b - y)^2; positive: forecast B has the smaller Brier loss. Ties are dropped by the caller."""
    p_a, p_b, y = (np.asarray(x, float) for x in (p_a, p_b, home_win))
    return (p_a - y) ** 2 - (p_b - y) ** 2


def encompass(m, base, other):
    """Fair-Shiller encompassing: (m - base) = a + lam * (other - base) + e. Returns lam, a, and two-sided p-values
    (HC3 robust standard errors, normal reference) for lam = 0 (other adds nothing beyond base) and
    lam = 1 (base adds nothing beyond other)."""
    from statistics import NormalDist
    m, base, other = (np.asarray(x, float) for x in (m, base, other))
    y, x = m - base, other - base
    X = np.c_[np.ones_like(x), x]
    xtx_inv = np.linalg.inv(X.T @ X)
    beta = xtx_inv @ X.T @ y
    e = y - X @ beta
    h = np.einsum("ij,jk,ik->i", X, xtx_inv, X)
    meat = (X * (e / (1 - h))[:, None]).T @ (X * (e / (1 - h))[:, None])
    se = np.sqrt(np.diag(xtx_inv @ meat @ xtx_inv))
    nd = NormalDist()
    p0 = 2 * (1 - nd.cdf(abs(beta[1] / se[1])))
    p1 = 2 * (1 - nd.cdf(abs((beta[1] - 1) / se[1])))
    return {"lam": float(beta[1]), "a": float(beta[0]), "se_lam": float(se[1]), "p_lam0": float(p0), "p_lam1": float(p1)}


def dm_hln(d):
    """Diebold-Mariano statistic for one-step forecasts with the Harvey-Leybourne-Newbold small-sample correction,
    independent code path used only as a cross-check of the permutation test. Returns (statistic, two-sided p, t reference n-1)."""
    from scipy import stats
    d = np.asarray(d, float)
    n = len(d)
    stat = d.mean() / np.sqrt(d.var(ddof=0) / n) * np.sqrt((n - 1) / n)
    return float(stat), float(2 * (1 - stats.t.cdf(abs(stat), n - 1))), n - 1

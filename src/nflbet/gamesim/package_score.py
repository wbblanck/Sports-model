"""Scoring of the five-piece package test (docs/gamesim_five_piece_preregistration.md): S1 spread error, S2 total-points error with each
arm's level removed, season-week clustered t-test, Holm over the two, registered verdict."""
from __future__ import annotations

import numpy as np
from scipy.stats import norm, t as tdist

ALPHA = 0.05


def cluster_t(d: np.ndarray, cl: np.ndarray) -> dict:
    """Mean of d with a cluster-robust standard error; two-sided p and 95% interval on (clusters - 1) degrees of freedom."""
    d = np.asarray(d, float)
    u, ix = np.unique(cl, return_inverse=True)
    n, G, m = len(d), len(u), float(d.mean())
    s = np.bincount(ix, d - m, minlength=G)
    se = float(np.sqrt(G / (G - 1) * (s ** 2).sum()) / n)
    p = float(2 * tdist.sf(abs(m) / se, G - 1)) if se > 0 else 1.0
    q = float(tdist.ppf(0.975, G - 1)) * se
    return {"mean": m, "se": se, "lo": m - q, "hi": m + q, "p": p, "n": n, "clusters": G, "sd": float(d.std(ddof=1)),
            "mde": float((tdist.ppf(1 - ALPHA / 4, G - 1) + norm.ppf(0.8)) * se)}


def bootstrap(d: np.ndarray, cl: np.ndarray, reps: int = 4000, seed: int = 7) -> list[float]:
    u, ix = np.unique(cl, return_inverse=True)
    s, c = np.bincount(ix, d), np.bincount(ix)
    i = np.random.default_rng(seed).integers(0, len(u), (reps, len(u)))
    return [float(v) for v in np.quantile(s[i].sum(1) / c[i].sum(1), [0.025, 0.975])]


def level_removed(pred: np.ndarray, actual: np.ndarray, season: np.ndarray) -> np.ndarray:
    """pred - actual minus the median of pred - actual over the other seasons."""
    e = np.asarray(pred, float) - np.asarray(actual, float)
    out = np.empty_like(e)
    for s in np.unique(season):
        out[season == s] = e[season == s] - np.median(e[season != s])
    return out


def crps(draws: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Per-row CRPS of the empirical distribution of draws (rows = games)."""
    x = np.sort(np.asarray(draws, float), axis=1)
    m = x.shape[1]
    w = 2 * np.arange(1, m + 1) - m - 1
    return np.abs(x - np.asarray(y, float)[:, None]).mean(1) - (x * w).sum(1) / m ** 2


def holm2(p: dict) -> dict:
    out, alive = {}, True
    for i, k in enumerate(sorted(p, key=p.get)):
        alive = alive and p[k] <= ALPHA / (len(p) - i)
        out[k] = alive
    return out


def verdict(stats: dict) -> str:
    """stats {'S1': cluster_t(...), 'S2': cluster_t(...)}, package minus base, negative = package closer. Registered table; 'worse' wins ties."""
    rej = holm2({k: v["p"] for k, v in stats.items()})
    better = [k for k in stats if rej[k] and stats[k]["mean"] < 0]
    if any(rej[k] and stats[k]["mean"] > 0 for k in stats):
        return "worse"
    if better:
        return "mixed" if any(stats[k]["lo"] > 0 for k in stats) else "pass"
    return "can't tell"


def differences(base: dict, new: dict, result: np.ndarray, total: np.ndarray, season: np.ndarray) -> dict:
    """Per-game absolute-error differences, new minus base. base / new: {'fair': margins, 'total': totals}."""
    return {"S1": np.abs(new["fair"] - result) - np.abs(base["fair"] - result),
            "S2": np.abs(level_removed(new["total"], total, season)) - np.abs(level_removed(base["total"], total, season)),
            "S2_uncorrected": np.abs(new["total"] - total) - np.abs(base["total"] - total)}

"""Test N (docs/engine_newmarkets_preregistration.md): the pure parts. Simple baselines that give a whole predicted
distribution, their per-row scores, the week-clustered bootstrap p-value and the Holm verdicts. Nothing here reads a
file or a price."""
from __future__ import annotations

import numpy as np

from nflbet.engine import scoring as S
from nflbet.quant.stats import holm_levels

CANDIDATES = ("B1", "B2", "B3", "BS", "B5", "E3", "E5")   # the order also breaks a tie
MIN_CELL = 100                                            # an empirical cell with fewer fit rows falls back
CLIP = 1e-4                                               # probabilities are kept inside [CLIP, 1 - CLIP]
KMAX = {"tds": 15, "pass_td": 15, "pass_int": 15, "long_rec": 130, "long_rush": 130, "long_cmp": 130,
        "pass_rush_yds": 800, "rush_rec_yds": 500}
BINARY = ("tds",)                                         # scored as "1 or more" by log loss; the rest by CRPS
COUNTS = ("tds", "pass_td", "pass_int")                   # parametric candidates use Poisson; the rest negative binomial
FLOOR = 0.01                                              # smallest mean a parametric baseline may use


def means(h: dict, mu_fit: float, b5: np.ndarray) -> dict[str, np.ndarray]:
    """Per-row means from the player's history. h: n_prev, n_std, n_w8 games and the sums prev, std, w8 before the game.
    b5: the fit-season mean of the row's position and volume band. A candidate with no history falls back."""
    def per(total, n):
        n = np.asarray(n, float)
        return np.where(n > 0, np.asarray(total, float) / np.maximum(n, 1), np.nan)
    def chain(*xs):
        out = xs[0].copy()
        for x in xs[1:]:
            out = np.where(np.isnan(out), x, out)
        return np.maximum(out, FLOOR)
    b1, b2, b3 = per(h["prev"], h["n_prev"]), per(h["std"], h["n_std"]), per(h["w8"], h["n_w8"])
    bs = (np.asarray(h["std"], float) + np.asarray(h["prev"], float) + 4 * mu_fit) / (np.asarray(h["n_std"], float) + np.asarray(h["n_prev"], float) + 4)
    b5 = np.asarray(b5, float)
    return {"B1": chain(b1, b3, b5), "B2": chain(b2, b3, b1, b5), "B3": chain(b3, b1, b5),
            "BS": np.maximum(bs, FLOOR), "B5": np.maximum(b5, FLOOR)}


def histogram(y: np.ndarray, kmax: int) -> list[int]:
    """Counts of 0..kmax; a negative outcome counts at 0 and one above the grid at kmax."""
    return np.bincount(np.clip(np.asarray(y, int), 0, kmax), minlength=kmax + 1).tolist()


def empirical(y: np.ndarray, keys: list[str], pos: list[str], kmax: int) -> dict:
    """Cells of fit-season outcomes: {"cell": {key: counts}, "pos": {position: counts}, "all": counts}. A cell or a
    position with fewer than MIN_CELL rows is left out, so a lookup falls back to the next level."""
    y, keys, pos = np.asarray(y), np.asarray(keys), np.asarray(pos)
    level = lambda labels: {str(k): histogram(y[labels == k], kmax) for k in np.unique(labels) if (labels == k).sum() >= MIN_CELL}
    return {"cell": level(keys), "pos": level(pos), "all": histogram(y, kmax)}


def empirical_cdf(table: dict, keys: list[str], pos: list[str]) -> np.ndarray:
    """CDF matrix [rows, kmax + 1] of each row's cell."""
    out = np.array([table["cell"].get(k) or table["pos"].get(p) or table["all"] for k, p in zip(keys, pos)], dtype=float)
    return np.cumsum(out, axis=1) / out.sum(axis=1, keepdims=True)


def parametric_cdf(market: str, mean: np.ndarray, size: float | None) -> np.ndarray:
    if market in COUNTS:
        from scipy import stats
        return stats.poisson.cdf(np.arange(KMAX[market] + 1)[None, :], np.asarray(mean, float)[:, None])
    return S.nb_cdf(mean, size, KMAX[market])


def log_loss(p: np.ndarray, hit: np.ndarray) -> np.ndarray:
    p = np.clip(np.asarray(p, float), CLIP, 1 - CLIP)
    hit = np.asarray(hit, float)
    return -(hit * np.log(p) + (1 - hit) * np.log(1 - p))


def score_cdf(market: str, cdf: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Per-row score of a predicted distribution: log loss of "1 or more" for a binary market, else CRPS."""
    if market in BINARY:
        return log_loss(1 - cdf[:, 0], np.asarray(y) > 0)
    return S.crps(cdf, y)


def score_samples(market: str, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """The same score from simulated outcomes x [rows, sims]."""
    if market in BINARY:
        return log_loss((np.asarray(x) > 0).mean(axis=1), np.asarray(y) > 0)
    return S.crps_samples(x, y)


def boot_means(diff: np.ndarray, cluster: np.ndarray, n: int = 10_000, seed: int = 0) -> np.ndarray:
    """Bootstrap means of diff, resampling whole weeks (the draws of scoring.paired_bootstrap)."""
    ids, inv = np.unique(cluster, return_inverse=True)
    sums, counts = np.bincount(inv, weights=diff), np.bincount(inv).astype(float)
    pick = np.random.default_rng(seed).integers(0, len(ids), size=(n, len(ids)))
    return sums[pick].sum(axis=1) / counts[pick].sum(axis=1)


def p_value(diff: np.ndarray, cluster: np.ndarray, n: int = 10_000, seed: int = 0) -> float:
    """Two-sided bootstrap p-value of "mean difference is zero": twice the smaller share of resampled means on one
    side of 0, with 1 added to the count and to n so it is never 0."""
    m = boot_means(diff, cluster, n, seed)
    return float(min(1.0, 2 * (min((m <= 0).sum(), (m >= 0).sum()) + 1) / (n + 1)))


def verdicts(tests: dict, alpha: float = 0.05) -> dict:
    """{name: (Holm level, verdict)} for {name: (p, mean difference engine minus baseline)}. PASS: rejected and the
    engine's score is lower. WORSE: rejected and it is higher. NOT SHOWN: not rejected."""
    levels = holm_levels({k: v[0] for k, v in tests.items()}, alpha)
    return {k: (lv, "NOT SHOWN" if not rej else "PASS" if tests[k][1] < 0 else "WORSE") for k, (lv, rej) in levels.items()}


def mde(diff: np.ndarray, cluster: np.ndarray, level: float, power: float = 0.8) -> float:
    """Smallest true mean difference a two-sided test at `level` would detect with the given power, taking the
    week-clustered bootstrap standard error of these rows (normal approximation)."""
    from scipy import stats
    se = boot_means(diff, cluster).std(ddof=1)
    return float((stats.norm.ppf(1 - level / 2) + stats.norm.ppf(power)) * se)

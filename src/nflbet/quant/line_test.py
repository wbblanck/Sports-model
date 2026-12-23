"""Does a second chance add to a price? Logistic regression of the over on controls Z (the price, intercepts) plus weight c on the second chance's
log-odds. Weeks are the independent units. The test is the week-clustered t statistic of the score for c at c = 0 with the controls fitted, t with
weeks - 1 degrees of freedom; `stepdown` is Romano and Wolf's step-down over many models, which uses how alike they are."""
import numpy as np
from scipy.stats import t as student


def logit(p) -> np.ndarray:
    p = np.asarray(p, float)
    return np.log(p / (1 - p))


def expit(x) -> np.ndarray:
    return 1 / (1 + np.exp(-np.asarray(x, float)))


def controls(price: np.ndarray, group: np.ndarray, own_slope: bool = True) -> np.ndarray:
    """An intercept per group and the price's log-odds, with one slope per group or one for all."""
    d = (np.asarray(group)[:, None] == np.unique(group)[None, :]).astype(float)
    x = logit(price)[:, None]
    return np.column_stack([d, d * x if own_slope else x])


def fit(Z: np.ndarray, y: np.ndarray) -> np.ndarray:
    b = np.zeros(Z.shape[1])
    for _ in range(50):
        p = expit(Z @ b)
        step = np.linalg.solve(Z.T @ (Z * (p * (1 - p))[:, None]), Z.T @ (y - p))
        b += step
        if np.abs(step).max() < 1e-9:
            return b
    raise ValueError("logistic fit did not converge")


def weight(Z: np.ndarray, v: np.ndarray, y: np.ndarray) -> float:
    """The fitted weight c."""
    return float(fit(np.column_stack([Z, v]), y)[-1])


def week_scores(Z: np.ndarray, v: np.ndarray, y: np.ndarray, week: np.ndarray, weeks: np.ndarray) -> np.ndarray:
    """Per week, the sum of the score for c at c = 0: v cleaned of the controls, times actual minus expected. v [props] gives [weeks];
    v [props, models] gives [models, weeks]."""
    p = expit(Z @ fit(Z, y))
    V = v.reshape(len(y), -1)
    w = (p * (1 - p))[:, None]
    q = (V - Z @ np.linalg.solve(Z.T @ (Z * w), Z.T @ (V * w))) * (y - p)[:, None]
    at = np.searchsorted(weeks, week)
    S = np.stack([np.bincount(at, weights=q[:, j], minlength=len(weeks)) for j in range(V.shape[1])])
    return S if v.ndim == 2 else S[0]


def tstat(S: np.ndarray) -> np.ndarray:
    """Studentized sum over the last axis (weeks)."""
    G = S.shape[-1]
    sd = np.sqrt(G / (G - 1) * np.sum((S - S.mean(-1, keepdims=True)) ** 2, axis=-1))
    return S.sum(-1) / np.where(sd > 0, sd, np.inf)


def p_value(S: np.ndarray) -> np.ndarray:
    """One-sided, for c above zero."""
    return student.sf(tstat(S), S.shape[-1] - 1)


def stepdown(S: np.ndarray, draws: int = 100_000, seed: int = 0) -> np.ndarray:
    """Adjusted one-sided p-values of the models in S [models, methods, weeks]. A model's statistic is its smallest over the methods, and it is held
    against the largest of all methods of all models still in play, so a pass needs every method. Weeks get random signs, the same for every model."""
    S = np.asarray(S, float)
    M, K, G = S.shape
    rng = np.random.default_rng(seed)
    t = tstat(S).min(1)
    order = np.argsort(-t)
    C = (S - S.mean(-1, keepdims=True)).reshape(M * K, G)
    over = np.zeros(M)
    for start in range(0, draws, 5000):
        n = min(5000, draws - start)
        sign = rng.integers(0, 2, (n, G)) * 2.0 - 1
        tot, sq = sign @ C.T, (C ** 2).sum(1)
        var = G / (G - 1) * (sq - tot ** 2 / G)
        b = (tot / np.sqrt(np.where(var > 0, var, np.inf))).reshape(n, M, K).max(2)[:, order]
        top = np.maximum.accumulate(b[:, ::-1], axis=1)[:, ::-1]             # largest among the models from this step on
        over += (top >= t[order]).sum(0)
    p = np.maximum.accumulate((over + 1) / (draws + 1))
    out = np.empty(M)
    out[order] = p
    return out

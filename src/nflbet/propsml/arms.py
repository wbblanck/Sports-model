"""Ridge + negative binomial (R-props-1) and TabPFN (T-props-1) predictive distributions on the integer grid.

Both return a CDF matrix F[i, k] = P(Y_i <= k), k = 0..kmax, scored with `engine.scoring.crps` like every other arm.
"""
from __future__ import annotations

import numpy as np

from nflbet.engine import scoring as S

ALPHAS = (0.1, 1.0, 10.0, 100.0, 1000.0, 10000.0)
MEAN_FLOOR = 0.05
CONTEXT_ROWS = 4000
CONTEXT_SEED = 1


def ridge_solve(X: np.ndarray, y: np.ndarray, alpha: float) -> tuple[np.ndarray, float]:
    """Ridge on centred data: (X'X + alpha I) b = X'y; the intercept is the mean of y and is not penalized."""
    xm, ym = X.mean(axis=0), float(y.mean())
    Xc = X - xm
    b = np.linalg.solve(Xc.T @ Xc + alpha * np.eye(X.shape[1]), Xc.T @ (y - ym))
    return b, ym - float(xm @ b)


def ridge_predict(coef: tuple[np.ndarray, float], X: np.ndarray) -> np.ndarray:
    return X @ coef[0] + coef[1]


class RidgeNB:
    """Mean: ridge regression of the raw outcome (floored). Spread: one negative binomial size fitted on the
    leave-one-season-out predictions of the fit seasons. Penalty chosen by leave-one-season-out squared error."""

    def __init__(self, alphas=ALPHAS):
        self.alphas = alphas

    def fit(self, X: np.ndarray, y: np.ndarray, season: np.ndarray) -> "RidgeNB":
        self.mu, sd = X.mean(axis=0), X.std(axis=0)
        self.sd = np.where(sd > 1e-9, sd, 1.0)
        Z = (X - self.mu) / self.sd
        seasons = np.unique(season)

        def oof(alpha):
            out = np.empty(len(y))
            for s in seasons:
                te = season == s
                out[te] = ridge_predict(ridge_solve(Z[~te], y[~te], alpha), Z[te])
            return out

        cv = {a: oof(a) for a in self.alphas}
        mse = {a: float(np.mean((cv[a] - y) ** 2)) for a in self.alphas}
        self.alpha = min(self.alphas, key=lambda a: mse[a])
        self.cv_mse = mse
        self.coef = ridge_solve(Z, y, self.alpha)
        self.size = S.fit_nb_size(np.maximum(cv[self.alpha], MEAN_FLOOR), y)
        return self

    def mean(self, X: np.ndarray) -> np.ndarray:
        return np.maximum(ridge_predict(self.coef, (X - self.mu) / self.sd), MEAN_FLOOR)

    def cdf(self, X: np.ndarray, kmax: int) -> np.ndarray:
        return S.nb_cdf(self.mean(X), self.size, kmax)


def grid_cdf(criterion, logits, kmax: int) -> np.ndarray:
    """P(Y <= k) = criterion CDF at k + 0.5 for k = 0..kmax (an integer outcome y <= k exactly when y < k + 0.5).
    Made monotone and clipped to [0, 1]."""
    import torch
    ys = (torch.arange(kmax + 1, dtype=torch.float64) + 0.5).to(logits.dtype)   # one grid for every row: result [n, kmax + 1]
    F = np.asarray(criterion.cdf(logits, ys), dtype=float)
    assert F.shape == (logits.shape[0], kmax + 1), F.shape
    return np.clip(np.maximum.accumulate(F, axis=1), 0.0, 1.0)


def context_rows(n: int, limit: int = CONTEXT_ROWS, seed: int = CONTEXT_SEED) -> np.ndarray:
    """Indices of the fit-season rows used as TabPFN's context: all of them, or a fixed random subsample."""
    if n <= limit:
        return np.arange(n)
    return np.sort(np.random.default_rng(seed).choice(n, size=limit, replace=False))


class TabPFNDist:
    """TabPFN v2 regressor (CPU, library defaults) turned into an integer-grid CDF."""

    def __init__(self, device: str = "cpu"):
        import os
        os.environ.setdefault("TABPFN_NO_BROWSER", "1")
        os.environ.setdefault("TABPFN_ALLOW_CPU_LARGE_DATASET", "true")
        from tabpfn import TabPFNRegressor
        from tabpfn.constants import ModelVersion
        self.model = TabPFNRegressor.create_default_for_version(ModelVersion.V2, device=device)

    def fit(self, X: np.ndarray, y: np.ndarray) -> "TabPFNDist":
        self.ctx = context_rows(len(y))
        self.model.fit(X[self.ctx], y[self.ctx])
        return self

    def cdf(self, X: np.ndarray, kmax: int, chunk: int = 2000) -> np.ndarray:
        parts = []
        for i in range(0, len(X), chunk):
            out = self.model.predict(X[i:i + chunk], output_type="full")
            parts.append(grid_cdf(out["criterion"], out["logits"], kmax))
        return np.vstack(parts)


class FrozenT:
    """T-props-1 as frozen: per market, the fixed context rows (features and outcomes) saved in an .npz. A forecast
    refits TabPFN's in-context state on those rows only; nothing else is learned, so the context is the whole model."""

    def __init__(self, path, device: str = "cpu"):
        self.z = np.load(path, allow_pickle=False)
        self.t = TabPFNDist(device)
        self.t.ctx = None

    def markets(self) -> list[str]:
        return sorted({k.split("|")[0] for k in self.z.files if k.endswith("|X")})

    def cdf(self, market: str, X: np.ndarray, kmax: int) -> np.ndarray:
        self.t.model.fit(self.z[f"{market}|X"], self.z[f"{market}|y"])
        return self.t.cdf(X, kmax)

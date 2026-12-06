"""Bake-off arms (docs/props_bakeoff_preregistration.md): CatBoost mean + negative binomial (C-props-1) and TabICLv2 (I-props-1).

Both return a CDF matrix F[i, k] = P(Y_i <= k), k = 0..kmax, scored with `engine.scoring.crps` like every other arm.
"""
from __future__ import annotations

import numpy as np

from nflbet.engine import scoring as S

LOSSES = ("RMSE", "Poisson")
DEPTHS = (4, 6)
TREES = (150, 400, 800)
LEARNING_RATE = 0.05
SEED = 0
THREADS = 4
MEAN_FLOOR = 0.05


def quantile_grid_cdf(Q: np.ndarray, kmax: int) -> np.ndarray:
    """CDF at the integer grid k = 0..kmax from 999 quantiles per row at levels j/1000 (j = 1..999).

    F(x) = 0 below the lowest quantile, 1 at or above the highest, straight-line interpolation of level against value in
    between; with equal quantile values the CDF takes the higher level. Mass below 0 counts at 0 (grid starts at k = 0).
    P(Y <= k) is read at x = k + 0.5 (an integer y <= k exactly when y < k + 0.5), as for TabPFN."""
    Q = np.maximum.accumulate(np.asarray(Q, float), axis=1)
    n, m = Q.shape
    levels = np.arange(1, m + 1) / (m + 1)
    xs = np.arange(kmax + 1) + 0.5
    F = np.empty((n, kmax + 1))
    for i in range(n):
        q = Q[i]
        idx = np.searchsorted(q, xs, side="right")          # number of quantiles <= x
        f = np.empty(len(xs))
        lo = idx == 0
        hi = idx == m
        mid = ~lo & ~hi
        f[lo], f[hi] = 0.0, 1.0
        j = idx[mid] - 1                                    # q[j] <= x < q[j + 1]
        f[mid] = levels[j] + (xs[mid] - q[j]) / (q[j + 1] - q[j]) * (levels[j + 1] - levels[j])
        F[i] = f
    return np.clip(np.maximum.accumulate(F, axis=1), 0.0, 1.0)


class CatBoostNB:
    """Mean: CatBoost regression of the raw outcome (floored). Spread: one negative binomial size fitted on the
    leave-one-season-out predictions of the fit seasons. Loss, depth and number of trees chosen by leave-one-season-out
    squared error within the fit seasons."""

    def __init__(self, losses=LOSSES, depths=DEPTHS, trees=TREES):
        self.losses, self.depths, self.trees = losses, depths, trees

    @staticmethod
    def _model(loss: str, depth: int, n: int):
        from catboost import CatBoostRegressor
        return CatBoostRegressor(loss_function=loss, depth=depth, iterations=n, learning_rate=LEARNING_RATE,
                                 random_seed=SEED, thread_count=THREADS, verbose=False, allow_writing_files=False)

    @staticmethod
    def _ptype(loss: str) -> str:
        return "Exponent" if loss == "Poisson" else "RawFormulaVal"

    def _predict(self, model, X, loss: str, n: int) -> np.ndarray:
        return np.asarray(model.predict(X, prediction_type=self._ptype(loss), ntree_end=n), float)

    def fit(self, X: np.ndarray, y: np.ndarray, season: np.ndarray) -> "CatBoostNB":
        seasons = np.unique(season)
        oof = {}
        for loss in self.losses:
            for depth in self.depths:
                preds = {n: np.empty(len(y)) for n in self.trees}
                for s in seasons:
                    te = season == s
                    m = self._model(loss, depth, max(self.trees)).fit(X[~te], y[~te])
                    for n in self.trees:
                        preds[n][te] = self._predict(m, X[te], loss, n)
                for n in self.trees:
                    oof[(loss, depth, n)] = preds[n]
        self.cv_mse = {k: float(np.mean((np.maximum(v, MEAN_FLOOR) - y) ** 2)) for k, v in oof.items()}
        self.choice = min(self.cv_mse, key=self.cv_mse.get)
        loss, depth, n = self.choice
        self.loss, self.n = loss, n
        self.model = self._model(loss, depth, n).fit(X, y)
        self.size = S.fit_nb_size(np.maximum(oof[self.choice], MEAN_FLOOR), y)
        return self

    def mean(self, X: np.ndarray) -> np.ndarray:
        return np.maximum(self._predict(self.model, X, self.loss, self.n), MEAN_FLOOR)

    def cdf(self, X: np.ndarray, kmax: int) -> np.ndarray:
        return S.nb_cdf(self.mean(X), self.size, kmax)


class TabICLDist:
    """TabICLv2 regressor (CPU, library defaults, all fit rows as context) turned into an integer-grid CDF."""

    CKPT = "tabicl-regressor-v2-20260212.ckpt"

    def __init__(self, device: str = "cpu", random_state: int = 42):
        from tabicl import TabICLRegressor
        self.model = TabICLRegressor(checkpoint_version=self.CKPT, device=device, random_state=random_state)

    def fit(self, X: np.ndarray, y: np.ndarray) -> "TabICLDist":
        self.n_context = len(y)
        self.model.fit(X, y)
        return self

    def cdf(self, X: np.ndarray, kmax: int, chunk: int = 1000) -> np.ndarray:
        parts = [quantile_grid_cdf(self.model.predict(X[i:i + chunk], output_type="raw_quantiles"), kmax)
                 for i in range(0, len(X), chunk)]
        return np.vstack(parts)


def pool(cdfs: list[np.ndarray]) -> np.ndarray:
    """E-props-1: equal-weight average of CDFs (a linear pool). No fitted weights."""
    return np.mean(cdfs, axis=0)


class FrozenI:
    """I-props-1 as frozen (docs/props_tracking_rules.md): per market, the fixed context rows saved in an .npz; a forecast fits
    TabICLv2's in-context state on those rows only (`random_state` 42, library defaults)."""

    def __init__(self, path, device: str = "cpu"):
        self.z = np.load(path, allow_pickle=False)
        self.t = TabICLDist(device)

    def markets(self) -> list[str]:
        return sorted({k.split("|")[0] for k in self.z.files if k.endswith("|X")})

    def cdf(self, market: str, X: np.ndarray, kmax: int) -> np.ndarray:
        self.t.fit(self.z[f"{market}|X"], self.z[f"{market}|y"])
        return self.t.cdf(X, kmax)

"""Follow-up arms (docs/props_followup_preregistration.md): CatBoost with a wider grid and a spread that varies with the
forecast (C2), TabPFN with a chosen seed, and seed averaging. CDF matrices F[i, k] = P(Y_i <= k), k = 0..kmax."""
from __future__ import annotations

import numpy as np

from nflbet.engine import scoring as S
from nflbet.propsml import bakeoff as K

LOSSES = ("RMSE", "Poisson")
DEPTHS = (2, 3, 4, 6)
TREES = (50, 100, 150, 300, 600)
L2S = (3.0, 10.0, 30.0)
BINS = 3
SEEDS = (0, 1, 2, 3, 4)


def seed_average(cdfs: list[np.ndarray]) -> np.ndarray:
    """Plain average of CDFs (seeds or models). Monotone and inside [0, 1] whenever its inputs are."""
    return np.mean(cdfs, axis=0)


def binned_size_cdf(mean: np.ndarray, cuts: np.ndarray, sizes: np.ndarray, kmax: int) -> np.ndarray:
    """Negative binomial CDF whose size depends on which bin of the predicted mean the row falls in."""
    b = np.searchsorted(cuts, mean, side="right")
    return S.nb_cdf(mean, sizes[b], kmax)


class CatBoostNB2:
    """C-props-2. Mean: CatBoost; loss, depth, trees and L2 chosen once (seed 0) by leave-one-season-out squared error within
    the fit seasons (amendment 1 to the pre-registration). Spread: a negative binomial size fitted separately in each third of
    the leave-one-season-out predicted means, for the seed that is being fitted."""

    def __init__(self, losses=LOSSES, depths=DEPTHS, trees=TREES, l2s=L2S, bins: int = BINS):
        self.losses, self.depths, self.trees, self.l2s, self.bins = losses, depths, trees, l2s, bins
        self.choice = None

    @staticmethod
    def _model(loss, depth, n, l2, seed):
        from catboost import CatBoostRegressor
        return CatBoostRegressor(loss_function=loss, depth=depth, iterations=n, learning_rate=K.LEARNING_RATE, l2_leaf_reg=l2,
                                 random_seed=seed, thread_count=K.THREADS, verbose=False, allow_writing_files=False)

    @staticmethod
    def _predict(model, X, loss, n):
        return np.asarray(model.predict(X, prediction_type="Exponent" if loss == "Poisson" else "RawFormulaVal", ntree_end=n), float)

    def select(self, X, y, season) -> tuple:
        """Grid search with seed 0; returns (loss, depth, trees, l2) and stores the table."""
        seasons = np.unique(season)
        cv = {}
        for loss in self.losses:
            for depth in self.depths:
                for l2 in self.l2s:
                    preds = {n: np.empty(len(y)) for n in self.trees}
                    for s in seasons:
                        te = season == s
                        m = self._model(loss, depth, max(self.trees), l2, 0).fit(X[~te], y[~te])
                        for n in self.trees:
                            preds[n][te] = self._predict(m, X[te], loss, n)
                    for n in self.trees:
                        cv[(loss, depth, n, l2)] = float(np.mean((np.maximum(preds[n], K.MEAN_FLOOR) - y) ** 2))
        self.cv_mse = cv
        self.choice = min(cv, key=cv.get)
        return self.choice

    def fit(self, X, y, season, seed: int = 0, choice: tuple | None = None) -> "CatBoostNB2":
        if choice is not None:
            self.choice = choice
        elif self.choice is None:
            self.select(X, y, season)
        loss, depth, n, l2 = self.choice
        self.loss, self.n = loss, n
        oof = np.empty(len(y))
        for s in np.unique(season):
            te = season == s
            oof[te] = self._predict(self._model(loss, depth, n, l2, seed).fit(X[~te], y[~te]), X[te], loss, n)
        oof = np.maximum(oof, K.MEAN_FLOOR)
        qs = np.linspace(0, 1, self.bins + 1)[1:-1]
        self.cuts = np.quantile(oof, qs)
        b = np.searchsorted(self.cuts, oof, side="right")
        self.sizes = np.array([S.fit_nb_size(oof[b == i], y[b == i]) if (b == i).sum() > 30 else S.fit_nb_size(oof, y) for i in range(self.bins)])
        self.model = self._model(loss, depth, n, l2, seed).fit(X, y)
        return self

    def mean(self, X):
        return np.maximum(self._predict(self.model, X, self.loss, self.n), K.MEAN_FLOOR)

    def cdf(self, X, kmax: int) -> np.ndarray:
        return binned_size_cdf(self.mean(X), self.cuts, self.sizes, kmax)


def tabpfn(seed: int, device: str = "cpu"):
    """T-props-1 as frozen (v2 weights, library defaults) with only `random_state` changed; seed 0 is the library default.
    Same wrapper as arms.TabPFNDist (context = all rows up to the 4,000 cap)."""
    from nflbet.propsml import arms as A
    t = A.TabPFNDist(device)
    t.model.random_state = seed
    return t

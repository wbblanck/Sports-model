"""TabFM arms (docs/props_tabfm_preregistration.md): F-reg, F-cls, F-avg. Each returns a CDF matrix F[i, k] = P(Y_i <= k).

TabFM's weights are licensed for non-commercial use only (TabFM Non-Commercial License v1.0): research here, no live use.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

import numpy as np

from nflbet.config import ROOT
from nflbet.engine import scoring as S

REVISION = "d7cfd3b8d184d7c8fed4210aeba9e1c967d45f2a"
SHA256 = {"regression": "6b75cf04d5ace29209dde0106c7969233fda9808983a145b3a742aaee0903d0e",
          "classification": "c34b2acf1274b2e7e2ccaf60b191e625a35da5416f1548dcd5b732f2aad1e717"}
WEIGHTS = Path(os.environ.get("TABFM_WEIGHTS", ROOT / "data" / "cache" / "tabfm" / "weights"))
MEMBERS, FOLD_MEMBERS, CLASSES, THREADS = 8, 2, 10, 4


def check_weights() -> None:
    for task, want in SHA256.items():
        h = hashlib.sha256()
        with open(WEIGHTS / task / "model.safetensors", "rb") as f:
            for block in iter(lambda: f.read(1 << 24), b""):
                h.update(block)
        assert h.hexdigest() == want, f"{task} weights do not hash as recorded"


def load(task: str):
    import torch
    from tabfm import tabfm_v1_0_0_pytorch as L                 # the loader; the folder's config.json sets the 1.1.0 sizes
    torch.set_num_threads(THREADS)
    return L.load(model_type=task, checkpoint_path=str(WEIGHTS))


def reg_means(model, X: np.ndarray, y: np.ndarray, Xnew: np.ndarray, members: int = MEMBERS) -> np.ndarray:
    from tabfm import TabFMRegressor
    return np.asarray(TabFMRegressor(model=model, n_estimators=members).fit(X, y).predict(Xnew), float)


# ------------------------------------------------------------------------------------------ classes

def class_edges(y: np.ndarray, classes: int = CLASSES) -> np.ndarray:
    """Upper ends (included) of all classes but the last. Each value its own class when there are at most `classes` of them,
    else the context's tenths as observed values, equal cuts merged (and no cut at the maximum, which would leave a class empty)."""
    u = np.unique(y)
    if len(u) <= classes:
        return u[:-1]
    e = np.unique(np.quantile(y, np.arange(1, classes) / classes, method="inverted_cdf"))
    return e[e < u[-1]]


def labels(y: np.ndarray, edges: np.ndarray) -> np.ndarray:
    return np.searchsorted(edges, y, side="left")


def within_cdfs(y: np.ndarray, edges: np.ndarray, kmax: int) -> np.ndarray:
    """[classes, kmax + 1]: P(Y <= k | class) from the context outcomes in the class (mass below 0 counts at 0)."""
    lab = labels(y, edges)
    k = np.arange(kmax + 1)
    return np.stack([np.searchsorted(np.sort(y[lab == c]), k, side="right") / max((lab == c).sum(), 1) for c in range(len(edges) + 1)])


def cls_probs(model, X: np.ndarray, y: np.ndarray, Xnew: np.ndarray, members: int = MEMBERS) -> np.ndarray:
    """[rows, classes] chances, columns in class order."""
    from tabfm import TabFMClassifier
    lab = labels(y, class_edges(y))
    clf = TabFMClassifier(model=model, n_estimators=members).fit(X, lab)
    assert list(clf.classes_) == list(range(len(class_edges(y)) + 1)), "a class is missing from the context"
    return np.asarray(clf.predict_proba(Xnew), float)


def finish(F: np.ndarray) -> np.ndarray:
    return np.clip(np.maximum.accumulate(F, axis=1), 0.0, 1.0)


def cls_cdf(probs: np.ndarray, y_ctx: np.ndarray, kmax: int) -> np.ndarray:
    return finish(probs @ within_cdfs(y_ctx, class_edges(y_ctx), kmax))


# ------------------------------------------------------------------------------------------ point forecast to range

def point_cdf(market: str, wrapper: dict, mean: np.ndarray, kmax: int, counts) -> np.ndarray:
    """F-reg's range: negative binomial for counts; else the forecast plus the past misses of forecasts of its size."""
    mean = np.asarray(mean, float)
    if market in counts:
        return finish(S.nb_cdf(np.maximum(mean, 1e-3), wrapper["size"], kmax))
    x = np.sort(mean[:, None] + wrapper["q"][np.searchsorted(wrapper["edges"], mean, side="right")], axis=1)
    k = np.arange(kmax + 1) + 0.5                              # an outcome is a whole number: <= k means below k + 0.5
    return finish(np.stack([np.searchsorted(row, k, side="left") / x.shape[1] for row in x]))

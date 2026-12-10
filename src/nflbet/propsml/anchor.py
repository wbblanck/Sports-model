"""Anchored model (docs/props_anchored_preregistration.md): logit P_A = a + b logit(P_DK) + c logit(P_model), unpenalized logistic regression
(Newton / IRLS), pooled over markets."""
from __future__ import annotations

import numpy as np

CLIP = (0.001, 0.999)


def logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(np.asarray(p, float), *CLIP)
    return np.log(p / (1 - p))


def expit(z: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-z))


def design(p_dk: np.ndarray, p_model: np.ndarray) -> np.ndarray:
    return np.column_stack([np.ones(len(p_dk)), logit(p_dk), logit(p_model)])


def fit(p_dk: np.ndarray, p_model: np.ndarray, y: np.ndarray, iters: int = 50) -> np.ndarray:
    """(a, b, c). Starts at DraftKings itself (0, 1, 0)."""
    X, w = design(p_dk, p_model), np.array([0.0, 1.0, 0.0])
    for _ in range(iters):
        p = expit(X @ w)
        g = X.T @ (y - p)
        H = (X * (p * (1 - p))[:, None]).T @ X + 1e-9 * np.eye(3)
        step = np.linalg.solve(H, g)
        w = w + step
        if np.abs(step).max() < 1e-10:
            break
    return w


def predict(w: np.ndarray, p_dk: np.ndarray, p_model: np.ndarray) -> np.ndarray:
    return np.clip(expit(design(p_dk, p_model) @ w), *CLIP)


def fit_market_only(p_dk: np.ndarray, y: np.ndarray, iters: int = 50) -> np.ndarray:
    """(a, b) of logit P = a + b logit(P_DK): the market re-scaled, with no model (the c = 0 comparator)."""
    X, w = design(p_dk, p_dk)[:, :2], np.array([0.0, 1.0])
    for _ in range(iters):
        p = expit(X @ w)
        step = np.linalg.solve((X * (p * (1 - p))[:, None]).T @ X + 1e-9 * np.eye(2), X.T @ (y - p))
        w = w + step
        if np.abs(step).max() < 1e-10:
            break
    return w


def predict_market_only(w: np.ndarray, p_dk: np.ndarray) -> np.ndarray:
    return np.clip(expit(design(p_dk, p_dk)[:, :2] @ w), *CLIP)

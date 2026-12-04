"""Level calibration of the yardage projection (docs/props_calibration_preregistration.md).

adjusted = proj x exp(k), one k per market, fitted on fit-season rows by squared error over a fixed grid. k = 0 is the current projection.
"""
from __future__ import annotations

import numpy as np

K_GRID = np.round(np.arange(-0.30, 0.3001, 0.005), 3)


def fit_k(proj: np.ndarray, actual: np.ndarray) -> float:
    """k on K_GRID minimizing mean squared error of proj x exp(k) against actual. Ties: smaller |k|, then smaller k."""
    p, y = np.asarray(proj, float), np.asarray(actual, float)
    return float(min((float(np.mean((p * np.exp(k) - y) ** 2)), abs(k), k) for k in K_GRID)[2])


def adjust(proj: np.ndarray, k: float) -> np.ndarray:
    return np.asarray(proj, float) * np.exp(k)

"""Week-1 term for the simulator's fair margin (docs/week1_term_preregistration.md).

Adjusted margin = fair + a * 1[non-neutral] + b * fair, with (a, b) fitted by least squares (no intercept) on earlier
week-1 residuals (actual home margin - fair) and frozen. Statistics: paired MAE and RMSE change with a game-level bootstrap.
"""
from __future__ import annotations

import numpy as np

BOOT = 4000
SEED = 7


def design(fair: np.ndarray, neutral: np.ndarray) -> np.ndarray:
    return np.column_stack([(~np.asarray(neutral, bool)).astype(float), np.asarray(fair, float)])


def fit(fair, neutral, result, terms=("a", "b")) -> dict:
    """Least squares of residual on the chosen terms. Returns coefficients (0 for terms not fitted) and their standard errors."""
    X = design(fair, neutral)
    cols = [i for i, t in enumerate(("a", "b")) if t in terms]
    y = np.asarray(result, float) - np.asarray(fair, float)
    coef = {"a": 0.0, "b": 0.0}
    se = {"a": float("nan"), "b": float("nan")}
    if cols:
        Xs = X[:, cols]
        beta = np.linalg.lstsq(Xs, y, rcond=None)[0]
        res = y - Xs @ beta
        dof = max(len(y) - len(cols), 1)
        cov = np.linalg.pinv(Xs.T @ Xs) * (res @ res / dof)
        for j, c in enumerate(cols):
            name = "ab"[c]
            coef[name], se[name] = float(beta[j]), float(np.sqrt(cov[j, j]))
    return {"coef": coef, "se": se, "n": int(len(y))}


def adjust(fair, neutral, coef: dict) -> np.ndarray:
    fair = np.asarray(fair, float)
    return fair + coef["a"] * (~np.asarray(neutral, bool)).astype(float) + coef["b"] * fair


def paired(result, fair, adjusted, boot: int = BOOT, seed: int = SEED) -> dict:
    """Mean change (adjusted minus fair) in absolute and squared error with a game-level paired bootstrap; negative = improvement."""
    r = np.asarray(result, float)
    e0, e1 = r - np.asarray(fair, float), r - np.asarray(adjusted, float)
    out = {"n": int(len(r))}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(r), size=(boot, len(r))) if len(r) else np.zeros((boot, 0), int)
    for name, d in (("mae", np.abs(e1) - np.abs(e0)), ("mse", e1 ** 2 - e0 ** 2)):
        m = float(d.mean()) if len(d) else float("nan")
        bs = d[idx].mean(1) if len(d) else np.full(boot, np.nan)
        lo, hi = np.percentile(bs, [2.5, 97.5])
        p = 2 * min(float((bs <= 0).mean()), float((bs >= 0).mean()))
        out[name] = {"change": m, "lo": float(lo), "hi": float(hi), "p_two_sided": min(max(p, 1.0 / boot), 1.0)}
    out["rmse_fair"] = float(np.sqrt((e0 ** 2).mean())) if len(r) else float("nan")
    out["rmse_adjusted"] = float(np.sqrt((e1 ** 2).mean())) if len(r) else float("nan")
    out["mae_fair"] = float(np.abs(e0).mean()) if len(r) else float("nan")
    out["mae_adjusted"] = float(np.abs(e1).mean()) if len(r) else float("nan")
    return out

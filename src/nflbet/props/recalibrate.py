"""Linear recalibration of the prop projection (docs/props_recalibration_preregistration.md).

adjusted = alpha + beta x proj, fitted by least squares on the fit seasons separately for each position group of a market.
alpha = 0 and beta = 1 is the current projection. beta below 1 means the projection spreads out more than the outcomes do
(it over-reacts to the player's recent history); beta = 0 is a constant per position group.
"""
from __future__ import annotations

import numpy as np
import polars as pl

from nflbet.props import pressure as P

MIN_FIT_ROWS = 100            # a position group with fewer fit rows keeps (0, 1)
MIN_SD = 1e-9

cluster_boot, boot_p, holm = P.cluster_boot, P.boot_p, P.holm


def fit_linear(z: pl.DataFrame) -> dict[str, tuple[float, float]]:
    """(alpha, beta) per position group from frames with `pos`, `proj`, `actual`. Least squares of actual on proj;
    a group with too few rows or a constant projection keeps (0.0, 1.0)."""
    out = {}
    for pos in z["pos"].unique().sort().to_list():
        g = z.filter(pl.col("pos") == pos)
        p, y = g["proj"].to_numpy().astype(float), g["actual"].to_numpy().astype(float)
        if g.height < MIN_FIT_ROWS or np.std(p) < MIN_SD:
            out[pos] = (0.0, 1.0)
            continue
        beta = float(np.cov(p, y, ddof=0)[0, 1] / np.var(p))
        out[pos] = (float(y.mean() - beta * p.mean()), beta)
    return out


def apply_linear(z: pl.DataFrame, params: dict[str, tuple[float, float]]) -> np.ndarray:
    """Adjusted projection for every row of `z` (a position group with no fitted entry keeps the projection)."""
    alpha = z["pos"].replace_strict({k: v[0] for k, v in params.items()}, default=0.0, return_dtype=pl.Float64).to_numpy()
    beta = z["pos"].replace_strict({k: v[1] for k, v in params.items()}, default=1.0, return_dtype=pl.Float64).to_numpy()
    return alpha + beta * z["proj"].to_numpy().astype(float)


def level_only(z: pl.DataFrame) -> dict[str, float]:
    """Descriptive comparison: a per-group multiplicative level k = sum(actual) / sum(proj) with slope fixed at 1."""
    out = {}
    for pos in z["pos"].unique().sort().to_list():
        g = z.filter(pl.col("pos") == pos)
        s = float(g["proj"].sum())
        out[pos] = float(g["actual"].sum()) / s if s > 0 else 1.0
    return out

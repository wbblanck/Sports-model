"""Cell calibration of the simulator's yards (docs/gamesim_bundle_preregistration.md): real mean yards per snap by snap situation, and the
fit of one yard-scale multiplier per cell so the engine's mean matches the real one (shrunk, clipped)."""
from __future__ import annotations

import numpy as np
import polars as pl

from . import fix as FX
from . import league as L

MIN_N = 300           # real snaps a cell needs to be calibrated
SHRINK_N = 400.0      # w = n / (n + SHRINK_N)
CLIP = (0.8, 1.25)


def real_cells(pbp: pl.DataFrame) -> dict:
    """Real per-cell snaps, mean yards (capped at the goal line) and first-down share, scrimmage snaps without penalties or sacks."""
    sn = L.scrimmage(pbp).filter(~pl.col("is_pen"), pl.col("sack").fill_null(0) == 0)
    cell = FX.cell_flat(sn["down"].to_numpy(), sn["ydstogo"].to_numpy(), sn["yardline_100"].to_numpy())
    yl = sn["yardline_100"].to_numpy().astype(float)
    y = np.minimum(sn["yards_gained"].fill_null(0).to_numpy().astype(float), yl)
    fd = (y >= sn["ydstogo"].to_numpy().astype(float)).astype(float)
    n = np.bincount(cell, minlength=FX.NCELL).astype(float)
    return {"n": n.tolist(), "y": np.bincount(cell, weights=y, minlength=FX.NCELL).tolist(),
            "fd": np.bincount(cell, weights=fd, minlength=FX.NCELL).tolist()}


def targets(real: dict, e0_mean: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Shrunk target mean yards per cell, and the 'calibrated' mask. Cells with fewer than MIN_N real snaps stay at the engine's own mean."""
    n, y = np.array(real["n"]), np.array(real["y"])
    ok = (n >= MIN_N) & (e0_mean > 0)
    rm = np.where(n > 0, y / np.maximum(n, 1), 0.0)
    w = n / (n + SHRINK_N)
    tgt = e0_mean.copy()
    tgt[ok] = np.exp(np.log(e0_mean[ok]) + w[ok] * (np.log(np.clip(rm[ok], 1e-3, None)) - np.log(e0_mean[ok])))
    return tgt, ok


def update(mult: np.ndarray, engine_mean: np.ndarray, tgt: np.ndarray, ok: np.ndarray) -> np.ndarray:
    """One damped step in log space toward the target; clipped."""
    m = mult.copy()
    good = ok & (engine_mean > 0)
    m[good] = np.clip(m[good] * np.exp(np.log(tgt[good]) - np.log(engine_mean[good])), *CLIP)
    return m


def engine_means(st: dict) -> tuple[np.ndarray, np.ndarray]:
    b = st["dgb"]
    n = b["cell_n"]
    return np.where(n > 0, b["cell_y"] / np.maximum(n, 1e-12), 0.0), n

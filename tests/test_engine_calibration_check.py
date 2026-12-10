"""Known answers for scripts/engine_calibration_check.py (docs/engine_calibration_check_preregistration.md). Synthetic data only."""
import importlib.util
from pathlib import Path

import numpy as np
import polars as pl

spec = importlib.util.spec_from_file_location("engine_calibration_check",
                                              Path(__file__).resolve().parents[1] / "scripts" / "engine_calibration_check.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)


def _frame(beta, alpha=0.0, n=4000, seed=1, noise=0.6):
    rng = np.random.default_rng(seed)
    pred = rng.uniform(0.5, 3.0, n)
    actual = alpha + beta * pred + rng.normal(0, noise, n)
    return pl.DataFrame({"season": rng.choice([2022, 2023], n), "position": rng.choice(["WR", "TE"], n), "pred": pred, "actual": actual})


def test_calibrated_forecast_is_not_flagged():
    r = C.summarize(_frame(1.0))
    assert 0.9 <= r["slope"] <= 1.1 and not r["flag"] and abs(r["cv_rel_gain"]) < 0.01


def test_over_spread_forecast_is_flagged():
    r = C.summarize(_frame(0.5, alpha=1.0))
    assert 0.4 <= r["slope"] <= 0.6 and r["flag"] and r["cv_rel_gain"] > 0.05
    assert all(f < 0 for f in r["cv_fold_change"])


def test_small_gain_below_threshold_not_flagged():
    r = C.summarize(_frame(0.93, alpha=0.1, noise=2.5))
    assert r["slope"] < 1.0 and not r["flag"]               # slope under 1 but the gain is under 1% of the error


def test_registered_constants():
    assert C.TUNE == (2022, 2023) and C.MIN_REL_GAIN == 0.01 and C.MAX_SLOPE == 0.95 and 2024 not in C.TUNE

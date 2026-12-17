"""Planted-signal and noise checks for the P1 bootstrap code in scripts/kickoff_tz_confirm.py (needs pandas; skipped in CI without it)."""
import sys
from pathlib import Path

import numpy as np
import pytest

pd = pytest.importorskip("pandas")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import kickoff_tz_confirm as C  # noqa: E402


def frame(rng, shift_evening, shift_day=0.0):
    rows = []
    for season in range(2012, 2026):
        for g, n, sh in (("evening", 5, shift_evening), ("day", 25, shift_day)):
            for _ in range(n):
                rows.append(dict(season=season, grp=g, x=rng.normal(sh, 13.7)))
    return pd.DataFrame(rows)


def test_noise_includes_zero_and_planted_found():
    miss_d = miss_e = 0
    for s in range(1000):
        r = C.boot_p1(frame(np.random.default_rng(10000 + s), 0.0))
        miss_d += not (r["evening_minus_day"]["lo95"] <= 0 <= r["evening_minus_day"]["hi95"])
        miss_e += not (r["evening_mean"]["lo95"] <= 0 <= r["evening_mean"]["hi95"])
    assert miss_d <= 70 and miss_e <= 70          # at least 93% of 1,000 noise runs include 0 (Amendment 5)
    r = C.boot_p1(frame(np.random.default_rng(5), 8.0))
    assert r["evening_mean"]["lo95"] > 0 and r["evening_minus_day"]["lo95"] > 0
    r = C.boot_p1(frame(np.random.default_rng(6), 8.0, 8.0))      # a shift common to evening and day: the difference stays near 0
    assert r["evening_minus_day"]["lo95"] <= 0 <= r["evening_minus_day"]["hi95"]

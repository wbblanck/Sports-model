"""Known answers for scripts/ftn_flags_replicate.py (docs/ftn_flags_replication_preregistration.md). Synthetic data only."""
import importlib.util
import json
from pathlib import Path

import numpy as np
import polars as pl
import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("ftn_flags_replicate", ROOT / "scripts" / "ftn_flags_replicate.py")
R = importlib.util.module_from_spec(spec)
spec.loader.exec_module(R)


def test_frozen_matches_training_result():
    t1 = json.loads((ROOT / "data" / "backtests" / "ftn_flags.json").read_text())["tests"]["T1"]
    assert (t1["params"]["a"], t1["params"]["b"], t1["c"], t1["d"]) == (R.FROZEN["a"], R.FROZEN["b"], R.FROZEN["c"], 0.0)


def _rows(planted, n=900, seed=2):
    rng = np.random.default_rng(seed)
    usage = rng.uniform(0.3, 1.2, n)
    of = np.exp(rng.normal(0, 0.1, n))
    f1 = np.exp(rng.normal(0, 0.25, n)).clip(0.5, 2)
    proj = usage * of ** R.FROZEN["b"]
    actual = proj * (f1 ** R.FROZEN["c"] if planted else 1.0) + rng.normal(0, 0.3, n)
    return pl.DataFrame({"market": [R.MARKET] * n, "usage": usage, "team_factor": np.ones(n), "opp_factor": of, "F1": f1,
                         "actual": actual, "season": pl.Series([R.SEASON] * n, dtype=pl.Int32),
                         "week": pl.Series(np.tile(np.arange(1, 19), n // 18 + 1)[:n], dtype=pl.Int32)})


def test_planted_signal_passes_noise_fails():
    assert R.evaluate(_rows(True))["verdict"] == "PASS"
    assert R.evaluate(_rows(False))["verdict"] == "FAIL"


def test_other_seasons_and_late_weeks_ignored():
    x = _rows(True)
    junk = x.head(50).with_columns(pl.lit(2025, dtype=pl.Int32).alias("season"))
    late = x.head(50).with_columns(pl.lit(19, dtype=pl.Int32).alias("week"))
    assert R.evaluate(pl.concat([x, junk, late]))["n"] == x.height


def test_too_few_rows_is_inconclusive():
    assert R.evaluate(_rows(True, n=180))["verdict"] == "INCONCLUSIVE"


def _sources(last_week, games=14):
    wk = range(1, last_week + 1)
    pbp = pl.DataFrame({"season": [R.SEASON] * len(wk), "season_type": ["REG"] * len(wk), "week": list(wk), "game_id": ["g"] * len(wk)})
    ftn = pl.DataFrame([{"season": R.SEASON, "week": w, "nflverse_game_id": f"{w}_{k}"} for w in wk for k in range(games)])
    st = pl.DataFrame({"season": [R.SEASON] * len(wk), "week": list(wk), "season_type": ["REG"] * len(wk)})
    return pbp, ftn, st


def test_guard_refuses_before_week_18():
    assert R.readiness(*_sources(12))["ready"] is False
    assert R.readiness(*_sources(17))["ready"] is False


def test_guard_ready_with_full_season():
    assert R.readiness(*_sources(18))["ready"] is True


def test_guard_needs_ftn_games_each_week():
    pbp, ftn, st = _sources(18)
    ftn = ftn.filter(~((pl.col("week") == 18) & (pl.col("nflverse_game_id").str.split("_").list.last().cast(pl.Int64) >= 4)))
    r = R.readiness(pbp, ftn, st)
    assert r["ready"] is False and r["ftn_weeks_short"] == [18]

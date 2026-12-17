import sys
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
import gamesim_hfa_refit as H  # noqa: E402
import gamesim_hfa_testb as B  # noqa: E402


def _sched(path):
    rows = [(s, "REG", 1, f"g{s}{i}", "A", "B", 3.0 + i, 0.0, -110, -110, "Home", "dome", 70, 0) for s in (2024, 2025, 2026) for i in range(3)]
    cols = ["season", "game_type", "week", "game_id", "home_team", "away_team", "result", "spread_line", "home_spread_odds",
            "away_spread_odds", "location", "roof", "temp", "wind"]
    pl.DataFrame(rows, schema=cols, orient="row").write_parquet(path / "schedules.parquet")


def test_games_never_returns_2026_and_window_target_hand_case(tmp_path):
    _sched(tmp_path)
    g = H.games(str(tmp_path), 2024, 2025)
    assert set(g["season"].to_list()) == {2024, 2025}
    t = H.window_target(str(tmp_path), 2025, 2025)
    assert t["n"] == 3 and abs(t["mean"] - 4.0) < 1e-12 and abs(t["sd"] - 1.0) < 1e-12


def test_boot_ci_hand_case():
    x = np.array([1.0, 1.0, 3.0, 3.0])
    lo, hi = B.boot_ci(x, np.array([1, 1, 2, 2]), b=2000)
    assert 1.0 <= lo <= 2.0 <= hi <= 3.0
    lo, hi = B.boot_ci(np.full(6, 2.0), np.array([1, 1, 2, 2, 3, 3]), b=200)
    assert lo == hi == 2.0

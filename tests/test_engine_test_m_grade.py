"""The single Test M --grade run must reach the end and save its result (2026-12-22 review: it would have crashed before saving)."""
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import engine_test_m as TM  # noqa: E402


@pytest.fixture
def season(tmp_path, monkeypatch):
    for w in TM.WEEKS:
        d = tmp_path / f"{TM.SEASON}_w{w:02d}"
        d.mkdir()
        (d / "manifest.json").write_text(json.dumps({"engine_a_frozen_matches": True, "engine_b_frozen_matches": True}))
    old = tmp_path / f"{TM.SEASON}_w13" / TM.FIRST_BUILT
    old.mkdir()
    (old / "manifest.json").write_text("{}")
    monkeypatch.setattr(TM, "FC", tmp_path)
    monkeypatch.setattr(TM, "RESULT", tmp_path / "result.json")
    monkeypatch.setattr(TM, "REPORT", tmp_path / "report.md")
    monkeypatch.setattr(TM.N, "read", lambda name: None)
    monkeypatch.setattr(TM.subprocess, "run", lambda *a, **k: type("R", (), {"stdout": ""})())          # a clean working tree
    import nflreadpy as nr
    monkeypatch.setattr(nr, "load_player_stats", lambda *a: None)
    monkeypatch.setattr(nr, "load_snap_counts", lambda *a: None)
    monkeypatch.setattr(TM.PW, "graded", lambda *a: (None, None))
    rng = np.random.default_rng(0)

    def rows(week, players, pw, first_built=False):
        n = 20
        df = pl.DataFrame({"week": [week] * n, "market": ["rec"] * n, "line": [3.5] * n, "p_dk": [0.5] * n, "y": rng.integers(0, 8, n)})
        return df, {"drops": {"prop: void": 2}}, first_built
    monkeypatch.setattr(TM, "week_rows", rows)
    monkeypatch.setattr(TM, "engine_p", lambda props, fc, e: np.full(props.height, 0.9 if fc else 0.6))
    monkeypatch.setattr(sys, "argv", ["engine_test_m.py", "--grade"])
    return tmp_path


def test_grade_saves_the_result_and_shows_both_versions(season):
    assert TM.main() == 0
    text = (season / "report.md").read_text()
    assert json.loads((season / "result.json").read_text())["props"] == 160 and "Dropped: prop: void 16" in text
    assert "With week 13 as first built" in text and "INCONCLUSIVE" in text
    assert TM.main() == 1                                            # and it runs once


def test_an_error_in_the_extra_line_does_not_lose_the_run(season, monkeypatch):
    def boom(*a):
        raise RuntimeError("extra line failed")
    monkeypatch.setattr(TM, "first_built_lines", boom)
    with pytest.raises(RuntimeError):
        TM.main()
    assert (season / "result.json").exists() and "Dropped" in (season / "report.md").read_text()


def test_match_never_takes_another_player_with_the_same_short_name():
    players = pl.DataFrame({"gsis_id": ["p1", "p2"], "display_name": ["Justin Jefferson", "Joshua Palmer"]})
    fc = pl.DataFrame({"game_id": ["g", "g"], "player_id": ["p1", "p2"]})
    props = pl.DataFrame({"game_id": ["g", "g"], "nkey": ["jermar jefferson", "josh palmer"], "player": ["Jermar Jefferson", "Josh Palmer"]})
    got, _ = TM.match(props, fc, players)
    assert got["player"].to_list() == ["Josh Palmer"] and got["player_id"].to_list() == ["p2"]

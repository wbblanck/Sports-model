"""A Novig recorder folder with no summary.json (a run that stopped early) must be skipped by the engine readers, not crash them
(it crashed the B-1.2 / T-props-2 preview on 2026-12-12, run folder 20261212T100935Z)."""
import datetime as dt
import json
import sys
from pathlib import Path

import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import engine_paper as EP        # noqa: E402
import engine_preview as EV      # noqa: E402


def test_latest_books_skips_a_folder_without_summary(tmp_path, monkeypatch):
    (tmp_path / "20261212T100935Z").mkdir()                                  # partial: no summary.json
    done = tmp_path / "20261212T120000Z"
    done.mkdir()
    (done / "summary.json").write_text(json.dumps({"books_saved": 0}))        # complete but empty
    monkeypatch.setattr(EP, "BOOKS", tmp_path)
    games = {"2026_14_AAA_BBB": ("AAA|BBB", "2026-12-13 13:00")}
    out = EV.latest_books(games, dt.datetime(2026, 12, 12, 17, 0, tzinfo=dt.timezone.utc))
    assert isinstance(out, pl.DataFrame) and out.height == 0


def test_last_books_skips_a_folder_without_summary(tmp_path, monkeypatch):
    (tmp_path / "20261212T100935Z").mkdir()
    monkeypatch.setattr(EP, "BOOKS", tmp_path)
    monkeypatch.setattr(EP, "game_ids", lambda week: {"2026_14_AAA_BBB": ("AAA|BBB", "2026-12-13 13:00")})
    assert EP.last_books(14).height == 0

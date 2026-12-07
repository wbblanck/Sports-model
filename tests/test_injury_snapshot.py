"""scripts/fetch/injury_snapshot.py: saves a file the forecasters can find, and refuses an empty ESPN answer."""
import gzip
import importlib.util
import json
from pathlib import Path

from nflbet.engine import forecast as FO
from nflbet.props import live as Lv
from nflbet.sources import injuries as Inj

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "fetch" / "injury_snapshot.py"
BODY = {"injuries": [{"injuries": [{"athlete": {"displayName": "A B", "position": {"abbreviation": "WR"},
                                                 "links": [{"href": "https://x/player/_/id/123/a-b"}]},
                                    "status": "Out", "date": "2026-12-05T10:00Z"}]}]}


def load():
    spec = importlib.util.spec_from_file_location("injury_snapshot", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_saves_a_file_the_forecaster_finds(tmp_path, monkeypatch):
    m = load()
    monkeypatch.setattr(Inj, "fetch", lambda: BODY)
    monkeypatch.setattr(Lv, "current_week", lambda season: 13)
    monkeypatch.setattr(Lv, "LIVE", tmp_path)
    assert m.main() == 0
    (f,) = (tmp_path / "injuries").glob("*.json.gz")
    assert FO.STAMP.match(f.name) and f.name.endswith("_w13.json.gz")
    assert json.load(gzip.open(f, "rt")) == BODY
    assert FO.stamp_utc(f.name) is not None


def test_empty_answer_saves_nothing(tmp_path, monkeypatch):
    m = load()
    monkeypatch.setattr(Inj, "fetch", lambda: {"injuries": []})
    monkeypatch.setattr(Lv, "LIVE", tmp_path)
    assert m.main() == 1
    assert not (tmp_path / "injuries").exists()

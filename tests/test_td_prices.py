"""The anytime touchdown download of a Refresh all run (scripts/fetch/td_prices.py)."""
import datetime as dt
import gzip
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "fetch"))
import td_prices as T  # noqa: E402

FD = {"bookmaker": "fanduel", "market_key": "player_anytime_td", "period": "FULL", "player": "A Player", "line": 0.5, "over_price": 150, "under_price": None,
      "home_team": "New York Jets", "away_team": "Buffalo Bills", "last_update": "2026-12-27T17:00:00Z"}
DK = {**FD, "bookmaker": "draftkings", "market_key": "player_anytime_touchdown_scorer"}


def test_saves_the_raw_answer_in_its_own_folder(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(T, "fetch", lambda: [FD, DK])
    assert T.main(tmp_path) == 0
    f, = tmp_path.rglob("*.json.gz")
    assert f.parent.name == "parlay_td" and json.loads(gzip.open(f).read()) == [FD, DK]
    assert "draftkings 1, fanduel 1" in capsys.readouterr().out


def test_counts_only_full_game_yes_prices_at_one_touchdown():
    assert T.yes_prices([FD, {**FD, "period": "1H"}, {**FD, "line": 1.5}, {**FD, "over_price": None}, {**FD, "market_key": "player_first_touchdown"}]) == {"fanduel": 1}


def test_one_book_is_not_enough_and_a_failed_call_never_prints_the_key(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(T, "fetch", lambda: [FD])
    assert T.main(tmp_path) == 1

    def boom():
        raise OSError("https://example.test/?apiKey=SECRET")
    monkeypatch.setattr(T, "fetch", boom)
    assert T.main(tmp_path) == 1 and not list(tmp_path.rglob("*.gz"))
    out = capsys.readouterr()
    assert "SECRET" not in out.out + out.err and "OSError" in out.out


def test_low_allowance_makes_no_call_and_shows_as_empty(tmp_path, monkeypatch, capsys):
    from nflbet.execution import refresh as R

    monkeypatch.setattr(T, "fetch", lambda: pytest.fail("a call was made"))
    (tmp_path / "parlay_compare_2026.csv").write_text(f"run_utc,credits_left\n{dt.datetime.now(dt.timezone.utc):%Y-%m-%dT%H:%M:%SZ},{T.FLOOR - 1}\n")
    assert T.main(tmp_path) == 0
    line = capsys.readouterr().out.strip()
    feed = next(f for f in R.engine_feeds("6") if f.key == "td_prices")
    assert R.scrub(line) == line and any(m in line for m in feed.empty_on)

"""The second DraftKings download of a Refresh all run (scripts/fetch/dk_after_novig.py)."""
import datetime as dt
import gzip
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "fetch"))
import dk_after_novig as A  # noqa: E402

ROW = {"bookmaker": "draftkings", "market_key": "player_receptions", "home_team": "New York Jets", "away_team": "Buffalo Bills", "player": "A Player",
       "line": 4.5, "over_price": -110, "under_price": -110, "commence_time": "2026-12-27T18:00:00Z", "last_update": "2026-12-27T17:00:00Z"}
NOW = dt.datetime.now(dt.timezone.utc)


@pytest.fixture(autouse=True)
def novig(tmp_path):
    """Two earlier Novig runs; the newest saved books."""
    for name, n in (("20261227T1700Z", 0), ("20261227T1705Z", 40)):
        d = tmp_path / "novig_books" / name
        d.mkdir(parents=True)
        (d / "summary.json").write_text(json.dumps({"books_saved": n}))


def said(live: Path, *rows) -> None:
    (live / "parlay_compare_2026.csv").write_text("run_utc,credits_left\n" + "".join(f"{t:%Y-%m-%dT%H:%M:%SZ},{n}\n" for t, n in rows))


def test_saves_the_raw_answer_in_its_own_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(A.parlay, "fetch", lambda: ([ROW], {}))
    assert A.main(tmp_path) == 0
    f, = tmp_path.rglob("*.json.gz")
    assert f.parent.name == "parlay_after_novig" and len(f.name.split("Z")[0]) == 15
    assert json.loads(gzip.open(f).read()) == [ROW]


@pytest.mark.parametrize("rows", [[], [{**ROW, "bookmaker": "fanduel"}]])
def test_an_answer_without_draftkings_saves_nothing_and_fails(tmp_path, monkeypatch, rows):
    monkeypatch.setattr(A.parlay, "fetch", lambda: (rows, {}))
    assert A.main(tmp_path) == 1 and not list(tmp_path.rglob("*.gz"))


def test_a_failed_call_never_prints_the_address_that_holds_the_key(tmp_path, monkeypatch, capsys):
    def boom():
        raise OSError("https://example.test/?apiKey=SECRET")
    monkeypatch.setattr(A.parlay, "fetch", boom)
    assert A.main(tmp_path) == 1
    out = capsys.readouterr()
    assert "SECRET" not in out.out + out.err and "OSError" in out.out


@pytest.mark.parametrize("why", ["low", "no books"])
def test_low_allowance_or_no_novig_books_makes_no_call_and_is_shown_as_empty(tmp_path, monkeypatch, capsys, why):
    from nflbet.execution import refresh as R

    monkeypatch.setattr(A.parlay, "fetch", lambda: pytest.fail("a call was made"))
    if why == "low":
        said(tmp_path, (NOW, A.FLOOR - 1))
    else:
        d = tmp_path / "novig_books" / "20261227T1800Z"
        d.mkdir()
        (d / "summary.json").write_text('{"books_saved": 0}')
    assert A.main(tmp_path) == 0
    line = capsys.readouterr().out.strip()
    feed = next(f for f in R.engine_feeds("6") if f.key == "dk_after_novig")
    assert R.scrub(line) == line and any(m in line for m in feed.empty_on)


def test_the_allowance_is_the_fewest_recorded_this_month(tmp_path):
    assert A.calls_left(tmp_path, NOW) is None
    said(tmp_path, (NOW - dt.timedelta(days=40), 5))
    assert A.calls_left(tmp_path, NOW) is None                         # it resets every month
    said(tmp_path, (NOW, 655), (NOW, ""))
    assert A.calls_left(tmp_path, NOW) == 655
    (tmp_path / "close").mkdir()
    (tmp_path / "close" / "PARLAY_LOW").write_text(f"{NOW:%Y-%m} 150")
    assert A.calls_left(tmp_path, NOW) == 150
    (tmp_path / "close" / "PARLAY_LOW").write_text("2026-01 90")
    assert A.calls_left(tmp_path, NOW) == 655

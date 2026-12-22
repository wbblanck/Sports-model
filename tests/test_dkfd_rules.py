"""Hand cases for scripts/dkfd_rules.py (docs/dkfd_rules_preregistration.md)."""
import sys
from pathlib import Path

import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import dkfd_rules as D  # noqa: E402


def _pairs():
    return pl.DataFrame({
        "game": ["A|B"] * 4, "nkey": ["p1", "p2", "p3", "p4"], "market": ["rec_yds"] * 4, "week": [9] * 4,
        "dk_line": [55.5, 40.5, 30.5, 60.5], "dk_over": [-100.0] * 4, "dk_under": [-125.0, -110.0, -130.0, -125.0],
        "fd_line": [52.5, 42.5, 30.5, 30.5], "fd_over": [-110.0] * 4, "fd_under": [-110.0, -135.0, -110.0, -110.0]})


def test_d2_takes_higher_line_book_price():
    x = D.rule_d2(_pairs()).sort("nkey")
    # p1: DK higher, -125 qualifies; p2: FD higher, -135 qualifies; p3 same line; p4 gap 98% > 30%
    assert x["nkey"].to_list() == ["p1", "p2"]
    assert x["line"].to_list() == [55.5, 42.5] and x["odds"].to_list() == [-125.0, -135.0]


def test_d1_needs_dk_high_and_projection_gap():
    proj = pl.DataFrame({"week": [9, 9], "nkey": ["p1", "p2"], "market": ["rec_yds"] * 2, "team": ["A", "B"],
                         "proj": [49.0, 30.0]})
    x = D.rule_d1(_pairs(), proj)
    # p1: DK high, (55.5-49)/55.5 = 11.7% >= 10%; p2: FD high -> excluded
    assert x["nkey"].to_list() == ["p1"] and x["odds"].to_list() == [-125.0]
    proj2 = proj.with_columns(pl.Series("proj", [51.0, 30.0]))      # 8.1% gap -> no bet
    assert D.rule_d1(_pairs(), proj2).height == 0


def test_screen_drops_junk():
    q = pl.DataFrame({"over": [220.0, -115.0, -150.0], "under": [-300.0, -115.0, -150.0]})
    assert D.screen(q)["over"].to_list() == [-115.0]               # +220/-300: P(over) 0.30; -150/-150: hold 20%


def _run(monkeypatch, tmp_path, files):
    """Write fake ParlayAPI snapshots: name -> (kickoff, DraftKings line)."""
    import gzip
    import json
    (tmp_path / "parlay").mkdir()
    for name, (kick, line) in files.items():
        raw = [{"home_team": "New Orleans Saints", "away_team": "Carolina Panthers", "commence_time": kick, "line": line}]
        (tmp_path / "parlay" / name).write_bytes(gzip.compress(json.dumps(raw).encode()))
    monkeypatch.setattr(D.SS, "LIVE", tmp_path)

    def parse(raw):
        return pl.DataFrame([{"game": "CAR|NO", "nkey": "p", "market": "rec", "book": b, "line": raw[0]["line"] + d, "over": -110.0, "under": -110.0}
                             for b, d in (("dk", 0.0), ("fd", 1.0))])
    monkeypatch.setattr(D.parlay, "parse", parse)


def test_a_rematch_is_two_games_and_the_week_is_the_games_own(monkeypatch, tmp_path):
    _run(monkeypatch, tmp_path, {"20261110T1500Z_w9.json.gz": ("2026-11-15T18:00:00Z", 3.5),        # week 10 game, file named week 9
                                 "20261213T1500Z_w14.json.gz": ("2026-12-13T18:00:00Z", 4.5)})
    x = D.pairs().sort("week")
    assert x["week"].to_list() == [10, 14] and x["dk_line"].to_list() == [3.5, 4.5]
    old = D.pairs(amended=False)
    assert old["week"].to_list() == [14]                              # the code as first frozen lost the first meeting
    assert D.pairs(weeks=range(9, 11))["week"].to_list() == [10]


def test_the_last_snapshot_before_kickoff_still_wins(monkeypatch, tmp_path):
    _run(monkeypatch, tmp_path, {"20261110T1500Z_w9.json.gz": ("2026-11-15T18:00:00Z", 3.5), "20261115T1700Z_w10.json.gz": ("2026-11-15T18:00:00Z", 5.5),
                                 "20261115T1900Z_w10.json.gz": ("2026-11-15T18:00:00Z", 9.5)})
    assert D.pairs()["dk_line"].to_list() == [5.5]


def test_game_week_runs_tuesday_to_monday_eastern():
    import datetime as dt
    f = lambda s: D.SS.game_week(dt.datetime.fromisoformat(s))  # noqa: E731
    assert f("2026-09-11T00:20:00+00:00") == 1 and f("2026-12-22T01:15:00+00:00") == 15 and f("2026-12-25T01:15:00+00:00") == 16

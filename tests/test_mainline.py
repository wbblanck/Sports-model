import gzip
import json

import datetime as dt

import polars as pl

from nflbet import dashboard as D
from nflbet.ui import mainline as ML


def mk(mid, desc, strike, ev="e1", typ="RECEIVING_YARDS", status="OPEN"):
    return {"marketId": mid, "description": desc, "strike": strike, "eventId": ev, "marketType": typ, "status": status,
            "outcomes": [{"outcomeId": mid + "o", "name": f"Over {strike}"}, {"outcomeId": mid + "u", "name": f"Under {strike}"}]}


def bk(mid, over, under):
    o = lambda p: [{"price": str(p), "qty": 10}] if p is not None else []
    return {"marketId": mid, "orders": {mid + "o": o(over), mid + "u": o(under)}}


def test_nearest_fifty_fifty_per_player_and_stat():
    markets = [mk("a1", "Ann Bee 40.5 RECEIVING_YARDS", "40.5"), mk("a2", "Ann Bee 50.5 RECEIVING_YARDS", "50.5"),
               mk("a3", "Ann Bee 60.5 RECEIVING_YARDS", "60.5"), mk("r1", "Ann Bee 4.5 RECEPTIONS", "4.5", typ="RECEPTIONS"),
               mk("c1", "Cy Dee 40.5 RECEIVING_YARDS", "40.5")]
    books = {"a1": bk("a1", 0.70, 0.25),   # mid 0.725
             "a2": bk("a2", 0.48, 0.50),   # mid 0.49  <- main
             "a3": bk("a3", 0.30, 0.65),   # mid 0.325
             "r1": bk("r1", 0.60, 0.35),   # only receptions market for Ann: main of its own stat
             "c1": bk("c1", 0.20, 0.75)}   # alone: main of its group
    assert ML.main_market_ids(markets, books) == {"a2", "r1", "c1"}


def test_ignores_closed_one_sided_and_other_games():
    markets = [mk("x1", "Ann Bee 40.5 RECEIVING_YARDS", "40.5", status="CLOSED"), mk("x2", "Ann Bee 45.5 RECEIVING_YARDS", "45.5"),
               mk("x3", "Ann Bee 50.5 RECEIVING_YARDS", "50.5"), mk("y1", "Ann Bee 20.5 RECEIVING_YARDS", "20.5", ev="e2")]
    books = {"x1": bk("x1", 0.50, 0.50), "x2": bk("x2", 0.50, None), "x3": bk("x3", 0.40, 0.55), "y1": bk("y1", 0.9, 0.05)}
    assert ML.main_market_ids(markets, books) == {"x3", "y1"}      # closed and one-sided never compete; another event is its own group


def test_later_snapshot_replaces_book_and_unreadable_skipped(tmp_path):
    def save(name, markets, books):
        f = tmp_path / name
        f.mkdir()
        with gzip.open(f / "markets.json.gz", "wt") as h:
            json.dump(markets, h)
        with gzip.open(f / "books.jsonl.gz", "wt") as h:
            h.write("\n".join(json.dumps(b) for b in books))
        return f
    ms = [mk("a1", "Ann Bee 40.5 RECEIVING_YARDS", "40.5"), mk("a2", "Ann Bee 50.5 RECEIVING_YARDS", "50.5")]
    old = save("s1", ms, [bk("a1", 0.50, 0.50), bk("a2", 0.30, 0.65)])
    new = save("s2", ms, [bk("a2", 0.50, 0.50)])                   # a2 moved to 50/50; a1 keeps its old book (mid 0.5 too, ties go to the lower strike)
    assert ML.main_ids_for_snapshots([old]) == {"a1"}
    assert ML.main_ids_for_snapshots([old, tmp_path / "nope", new]) == {"a1"}


def test_dashboard_marks_main_rows_first_and_falls_back():
    NOW = dt.datetime(2026, 12, 6, 15, 5, tzinfo=dt.timezone.utc)
    df = pl.DataFrame({"engine": ["A", "A"], "week": ["13", "13"], "kickoff_et": ["2026-12-06 13:00"] * 2, "player": ["<y>", "<y>"],
                       "market": ["rec", "rec"], "line": ["4.5", "5.5"], "side": ["Under", "Over"], "p": ["0.6", "0.7"],
                       "all_in": ["0.5", "0.5"], "edge": ["0.1", "0.2"], "book_fetched_utc": ["2026-12-06T14:00:00Z"] * 2,
                       "main": [True, False]})
    h = D.preview_section((df, {"run_utc": "2026-12-06T15:00:00+00:00"}), now=NOW)
    assert "1 on main lines" in h and h.count('class="mainrow"') == 1 and h.count('class="mainchip"') == 1
    assert h.index("mainrow") < h.index("Other lines: 1 sides") and "&lt;y&gt;" in h
    assert "on main lines" not in D.preview_section((df.drop("main"), None), now=NOW)

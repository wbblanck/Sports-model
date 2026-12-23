"""Engine B-1.2 live for passing attempts and passing yards from week 16 (docs/engine/paper_rules.md, amendment 2026-12-22)."""
import sys
from pathlib import Path

import polars as pl
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import engine_paper as EP        # noqa: E402
import engine_preview as EV      # noqa: E402
from nflbet import dashboard as D        # noqa: E402
from nflbet.engine import paper as PP        # noqa: E402
from nflbet.engine import forecast as FO     # noqa: E402


def test_portfolios_switch_two_markets_from_week_16_only():
    old = (("A", "A"), ("B", "B"))
    assert PP.portfolios(15, "pass_att") == old and PP.portfolios(16, "rush_att") == old and PP.portfolios(16, "pass_rush_yds") == old
    for m in ("pass_att", "pass_yds"):
        assert dict(PP.portfolios(16, m)) == {"A": "A", "B": "B12", "B11": "B"} == dict(PP.portfolios(18, m))
    assert PP.forecast_flags(14) == [] and PP.forecast_flags(15) == ["--events"] and PP.forecast_flags(16) == ["--events", "--live-b12"]


def test_test_m_never_asks_for_b12():
    for f in ("engine_test_m.py", "engine_test_m_weekly.py"):
        assert "live-b12" not in (ROOT / "scripts" / f).read_text() and "B12" not in (ROOT / "scripts" / f).read_text()


def quote(side, all_in):
    return {"market_id": "m1", "game_id": "g", "player_id": "p", "player_name": "P", "market": "pass_att", "line": 30.5, "side": side, "all_in": all_in,
            "unfilled": 0, "size": PP.SIZE, "stamp": "s", "book_fetched_utc": "2026-12-24T23:00:00Z", "minutes_before_start": 120.0}


@pytest.mark.parametrize("week,want", [(15, {("B", "Under")}), (16, {("B", "Over"), ("B11", "Under")})])
def test_preview_takes_the_live_forecast(week, want, monkeypatch, tmp_path):
    """B-1.1 says 20% over, B-1.2 says 80% over, both sides cost 0.50: the live B side flips from week 16, B-1.1's stays saved."""
    fc = tmp_path / "f.parquet"
    frame = pl.DataFrame({"engine": ["B", "B12"], "game_id": ["g", "g"], "player_id": ["p", "p"], "market": ["pass_att"] * 2, "po": [0.2, 0.8]})
    frame.write_parquet(fc)
    monkeypatch.setattr(EV.FO, "snapshot_at_or_before", lambda *a: "snap")
    monkeypatch.setattr(EV.FO, "p_over", lambda h, line: h["po"][0])
    monkeypatch.setattr(EP, "INJ", tmp_path)
    rows = EV.sides(week, {"g": ("k", "2026-12-24 20:15")}, pl.DataFrame([quote("Over", 0.5), quote("Under", 0.5)]), {("g", "snap"): fc}, "now")
    assert {(r["engine"], r["side"]) for r in rows} == want


def test_dashboard_leaves_the_b11_rows_out(tmp_path):
    wk = tmp_path / "2026_w16"
    wk.mkdir()
    pl.DataFrame({"engine": ["A", "B", "B11"], "week": [16] * 3, "player": ["a", "b", "c"]}).write_csv(wk / "fills.csv")
    (wk / "preview.csv").write_text((wk / "fills.csv").read_text())
    assert set(D.engine_fills(tmp_path)["engine"]) == {"A", "B"} == set(D.engine_preview(tmp_path)[0]["engine"])


def test_roi_interval_is_about_the_roi_it_sits_beside():
    # two weeks: +10 on 100 and -20 on 100. ROI -5%; resampled weeks give only -20%, -5%, +10%
    d = pl.DataFrame({"week": [16, 16, 17], "profit": [30.0, -20.0, -20.0], "cost": [10.0, 90.0, 100.0]})
    assert EP.roi_interval(d) == [pytest.approx(-0.2), pytest.approx(0.1)]


def test_summary_interval_waits_for_week_18(tmp_path, monkeypatch):
    monkeypatch.setattr(EP, "OUT", tmp_path)
    for w in (16, 17):
        (tmp_path / f"2026_w{w}").mkdir()
        pl.DataFrame({"engine": ["A", "B", "B11"], "week": [w] * 3, "player_id": ["1"] * 3, "market_id": ["m"] * 3, "market": ["rec"] * 3, "edge": [0.05] * 3,
                      "cost": [5.0] * 3, "profit": [5.0, -5.0, 5.0], "result": ["win", "loss", "win"]}).write_csv(tmp_path / f"2026_w{w}" / "fills.csv")
    (tmp_path / "2026_w12").mkdir()                          # a week with no recorded book: header only
    (tmp_path / "2026_w12" / "fills.csv").write_text((tmp_path / "2026_w16" / "fills.csv").read_text().split("\n")[0] + "\n")
    import json
    r = json.loads(EP.summary())["engines"]
    assert set(r) == {"A", "B"} and "roi_interval" not in r["A"] and r["B"]["roi"] == -1.0
    assert json.loads(EP.summary(interval_from=0))["engines"]["A"]["roi_interval"] == [1.0, 1.0]


def test_event_markets_are_left_out_of_games_before_their_rules(tmp_path, monkeypatch):
    """docs/engine/paper_rules_events.md: only games that kick off after the rules reached main, and never weeks 11-14."""
    (tmp_path / "s1").mkdir()
    (tmp_path / "s1" / "summary.json").write_text('{"books_saved": 1}')
    games = {"g_thu": ("AAA|BBB", "2026-12-17 20:15"), "g_sat": ("CCC|DDD", "2026-12-19 17:00")}
    q = [dict(quote("Over", 0.5), game=k, market=m, market_id=f"{k}{m}") for k in ("AAA|BBB", "CCC|DDD") for m in ("rec", "tds")]
    for r in q:
        r.pop("game_id")
    monkeypatch.setattr(EP, "BOOKS", tmp_path)
    monkeypatch.setattr(EP, "game_ids", lambda week: games)
    monkeypatch.setattr(EP.Q, "load", lambda p: {})
    monkeypatch.setattr(EP.NQ, "rosters_for", lambda *a: ({"AAA|BBB": 1, "CCC|DDD": 1}, None))
    monkeypatch.setattr(EP.Q, "quotes", lambda snap, ros: (q, None))
    got = set(EP.last_books(15).select("game_id", "market").rows())
    assert got == {("g_thu", "rec"), ("g_sat", "rec"), ("g_sat", "tds")}


def test_shadow_record_keeps_only_the_six_markets():
    """The week-15 books also hold touchdown and combined markets, which crashed the B-1.2 / T-props-2 record (2026-12-22 review)."""
    import engine_paper_b12t2 as X
    six = list(FO.MARKETS)
    b = pl.DataFrame({"market": [*six, "tds", "pass_rush_yds"], "x": range(len(six) + 2)})
    assert X.six_markets(b)["market"].to_list() == six
    assert X.six_markets(pl.DataFrame()).height == 0

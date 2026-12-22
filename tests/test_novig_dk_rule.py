"""Rule N1 (scripts/novig_dk_rule.py): pairing, side, screen, grading, and the verdict on planted results."""
import datetime as dt
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import novig_dk_rule as N  # noqa: E402

UTC = dt.timezone.utc
KICK = dt.datetime(2026, 12, 27, 18, 0, tzinfo=UTC)
BASE = {"season": 2026, "week": 16, "kick": KICK, "game": "BUF|NYJ", "nkey": "a player", "market": "rec", "line": 4.5}
ago = lambda m: KICK - dt.timedelta(minutes=m)
dk = lambda m, over=-110, under=-110, read=None, **k: {**BASE, "dk_t": ago(m), "read_t": ago(m if read is None else read), "over": over, "under": under, **k}
nov = lambda m, p, **k: {**BASE, "novig_t": ago(m), "cost_o": p, "cost_u": 1 - p, **k}


def test_side_gap_and_price():
    r, = N.pair([dk(60, -120, 100)], [nov(55, 0.45)])
    p_dk = (120 / 220) / (120 / 220 + 0.5)                       # 0.5217
    assert r["side"] == "under" and r["odds"] == 100
    assert r["gap"] == pytest.approx((p_dk - 0.45) * 100)
    o, = N.pair([dk(60)], [nov(55, 0.531)])
    assert (o["side"], o["odds"]) == ("over", -110) and N.bets([o]) == [o]
    assert N.bets(N.pair([dk(60)], [nov(55, 0.529)])) == []      # 2.9 points


def test_pairing_window_line_and_kickoff():
    assert N.pair([dk(60)], [nov(29, 0.6)]) == []                # 31 minutes apart
    assert len(N.pair([dk(60)], [nov(30, 0.6)])) == 1
    assert N.pair([dk(60)], [nov(55, 0.6, line=5.5)]) == []
    assert N.pair([dk(5)], [nov(-1, 0.6)]) == []                 # Novig book after kickoff
    assert N.pair([dk(1, read=-1)], [nov(2, 0.6)]) == []         # downloaded after kickoff
    assert N.pair([dk(60)], [nov(55, 0.6, week=9)]) == []        # another meeting of the two teams


def test_last_price_wins_and_closest_book():
    r, = N.pair([dk(200, 150, -180), dk(60)], [nov(200, 0.7), nov(50, 0.40), nov(58, 0.60)])
    assert r["dk_t"] == ago(60) and r["p_novig"] == pytest.approx(0.60)
    r, = N.pair([dk(200, 150, -180), dk(60)], [nov(200, 0.7)])   # the later price has no book beside it
    assert r["dk_t"] == ago(200)


def test_schedule_match():
    s = pl.DataFrame({"season": [2026, 2026], "week": [10, 16], "gameday": ["2026-11-15", "2026-12-27"], "gametime": ["13:00", "20:20"],
                      "home_team": ["NYJ", "BUF"], "away_team": ["BUF", "NYJ"]})
    idx = N.schedule_index(s)
    assert N.find_game(idx, "BUF|NYJ", dt.datetime(2026, 12, 28, 1, 20, tzinfo=UTC))[:2] == (2026, 16)
    assert N.find_game(idx, "BUF|NYJ", dt.datetime(2026, 12, 28, 1, 20, tzinfo=UTC))[2] == dt.datetime(2026, 12, 28, 1, 20, tzinfo=UTC)
    assert N.find_game(idx, "BUF|NYJ", dt.datetime(2026, 12, 10, 18, tzinfo=UTC)) is None


def _novig_snap(over_price, under_price, qty=5000):
    start = int(KICK.timestamp() * 1000)
    return {"stamp": "x", "summary": {"catalog_fetched_utc": "2026-12-27T17:00:00Z"},
            "events": [{"eventId": "e", "description": "Buffalo Bills @ New York Jets"}],
            "markets": [{"marketId": "m", "eventId": "e", "marketType": "RECEPTIONS", "description": "A Player 4.5 RECEPTIONS", "strike": "4.5",
                         "startsTs": start, "status": "OPEN", "fee": {"charged": "WHEN_LIVE", "coefficient": "0.06"}, "outcomes": [{"name": "Over 4.5", "outcomeId": "o"}, {"name": "Under 4.5", "outcomeId": "u"}]}],
            "books": {"m": {"marketId": "m", "fetched_utc": "2026-12-27T17:01:00Z", "seq": 1,
                            "orders": {"o": [{"price": over_price, "qty": qty}], "u": [{"price": under_price, "qty": qty}]}}}}


def test_novig_no_vig_price_and_screens():
    idx = {("BUF|NYJ", "2026-12-27"): (2026, 16, KICK)}
    q, = N.novig_quotes(_novig_snap("0.38", "0.58"), idx)        # over costs 1 - 0.58 = 0.42, under 1 - 0.38 = 0.62
    assert (q["cost_o"], q["cost_u"]) == pytest.approx((0.42, 0.62)) and (q["market"], q["line"], q["nkey"]) == ("rec", 4.5, N.norm_name("A Player"))
    assert N.novig_quotes(_novig_snap("0.30", "0.55"), idx) == []            # two sides cost 1.15
    assert N.novig_quotes(_novig_snap("0.38", "0.58", qty=1500), idx) == []  # less than $20 on a side


def test_grade():
    st = pl.DataFrame({"season": [2026] * 2, "week": [16] * 2, "team": ["BUF", "KC"], "nkey": ["a player", "a player"], **{c: [5, 0] for c in N.STAT_COLS}})
    sn = pl.DataFrame({"season": [2026], "week": [16], "team": ["NYJ"], "nkey": ["no stats"]})
    row = {**BASE, "side": "over", "odds": 120}
    g = N.grade([row, {**row, "side": "under", "odds": -125}, {**row, "nkey": "no stats", "side": "under", "odds": -125}, {**row, "nkey": "inactive"},
                 {**row, "line": 5.0}], st, sn)
    assert [r["units"] for r in g] == [1.2, -1.0, 0.8]           # inactive void, 5.0 a push


def _season(p, seed, n=60, weeks=21):
    rng = np.random.default_rng(seed)
    return [{"season": 2027, "week": w, "won": bool(x), "units": 100 / 110 if x else -1.0} for w in range(weeks) for x in rng.random(n) < p]


def test_planted_edge_found_and_noise_not():
    win, lose, short = [N.roi(_season(0.62, s)) for s in range(10)], N.roi(_season(0.40, 1)), N.roi(_season(0.9, 1, weeks=4))
    assert all(set(N.verdicts({m: r for m in N.DEVIG}).values()) == {"PASS"} for r in win)
    assert N.verdicts(dict(zip(N.DEVIG, (win[0], lose, short, N.roi(_season(110 / 210, 3)))))) == {
        "proportional": "PASS", "additive": "LOSES", "power": "CANNOT BE JUDGED", "shin": "NOT SHOWN"}


def test_holm_steps():
    r = {"bets": 99, "weeks": 9, "p_lose": 1.0}
    p = (N.LEVEL / 4, N.LEVEL / 3, N.LEVEL / 2 * 1.01, N.LEVEL / 2 * 1.02)
    assert list(N.verdicts({m: {**r, "p_win": x} for m, x in zip(N.DEVIG, p)}).values()) == ["PASS", "PASS", "NOT SHOWN", "NOT SHOWN"]
    assert set(N.verdicts({m: {**r, "p_win": N.LEVEL / 3.9} for m in N.DEVIG}).values()) == {"NOT SHOWN"}


@pytest.mark.parametrize("weeks", [5, 8, 21])
def test_false_pass_rate_is_the_stated_level(weeks):
    hits = [N.roi(_season(110 / 210, s, n=60, weeks=weeks))["lo"] > 0 for s in range(4000)]
    assert np.mean(hits) < N.LEVEL + 3 * np.sqrt(N.LEVEL / 4000)          # 0.625%, up to simulation noise


def _run(monkeypatch, tmp_path, final, played, rows):
    s = pl.DataFrame([{"season": y, "week": w, "result": 3 if played else None} for y, w in N.LOOKBACK + N.TEST])
    monkeypatch.setattr(N, "REPORT", tmp_path / "report.md"), monkeypatch.setattr(N, "VERDICT", tmp_path / "verdict.md")
    monkeypatch.setattr(N, "schedule", lambda _: s), monkeypatch.setattr(N, "schedule_index", lambda _: {})
    monkeypatch.setattr(N, "load", lambda _: ([], [])), monkeypatch.setattr(N, "pair", lambda *_, **__: [])
    monkeypatch.setattr(N, "bets", lambda _: rows), monkeypatch.setattr(N, "results", lambda _: (None, None))
    monkeypatch.setattr(N, "grade", lambda b, *_: b), monkeypatch.setattr(N, "closing", lambda b, *_: [{**r, "novig_t": 0, "read_t": 0, "clv": None, "moved": None} for r in b])
    return N.run(final)


def test_judged_once_and_only_when_over(monkeypatch, tmp_path):
    rows = _season(0.62, 0, weeks=18)
    for r in rows:
        r["week"] += 1
    with pytest.raises(SystemExit):
        _run(monkeypatch, tmp_path, True, False, rows)
    _run(monkeypatch, tmp_path, True, True, rows)
    assert "**power: PASS**" in (tmp_path / "verdict.md").read_text()
    _run(monkeypatch, tmp_path, False, True, rows)               # a later look does not touch the verdict
    with pytest.raises(SystemExit):
        _run(monkeypatch, tmp_path, True, True, rows)


def test_verdict_written_with_no_bets(monkeypatch, tmp_path):
    _run(monkeypatch, tmp_path, True, True, [])
    assert "**shin: CANNOT BE JUDGED**" in (tmp_path / "verdict.md").read_text()


def test_four_house_cut_methods():
    from nflbet.quant.odds import DEVIG, devig_over
    a, b = 150 / 250, 100 / 220                                  # -150 / +120: costs 0.6000 and 0.4545
    got = {m: devig_over(a, b, m) for m in DEVIG}
    assert got["proportional"] == pytest.approx(a / (a + b)) and got["additive"] == pytest.approx(a - (a + b - 1) / 2)
    k = np.log(got["power"]) / np.log(a)
    assert b ** k == pytest.approx(1 - got["power"]) and got["shin"] == pytest.approx(got["additive"])
    assert got["proportional"] < got["additive"] < got["power"]  # the favorite
    for m in DEVIG:
        assert devig_over(b, a, m) == pytest.approx(1 - got[m]) and devig_over(0.55, 0.55, m) == pytest.approx(0.5)
        assert devig_over(0.55, 0.45, m) == pytest.approx(0.55) and 0.54 < devig_over(0.545, 0.445, m) < 0.56


def test_method_reaches_both_prices():
    d, n = [dk(60, -150, 120)], [nov(55, 0.601)]
    r = {m: N.pair(d, n, method=m)[0] for m in N.DEVIG}
    assert r["power"]["p_dk"] > r["additive"]["p_dk"] > r["proportional"]["p_dk"]
    assert N.bets([r["proportional"]]) and not N.bets([r["power"]])


def test_closing_line_value():
    b = N.bets(N.pair([dk(60, -110, -110)], [nov(55, 0.40)]))    # under at -110: break-even 0.5238
    later = dk(10, 120, -150)                                    # the under's fair chance is now 0.5690
    assert N.closing(b, [dk(60, -110, -110), later], "proportional")[0]["clv"] == pytest.approx((0.6 / (0.6 + 1 / 2.2)) / (110 / 210) - 1)
    assert N.closing(b, [dk(60, -110, -110)], "proportional")[0]["clv"] is None
    for line, way in ((b[0]["line"] - 1, 1), (b[0]["line"] + 1, -1)):                    # an under: a lower line is the bet's way
        r = N.closing(b, [dk(60, -110, -110), dk(30, 120, -150), {**later, "line": line}], "proportional")[0]
        assert (r["clv"], r["moved"]) == (None, way)
    assert N.closing(b, [dk(60, -110, -110), {**later, "read_t": later["kick"]}], "proportional")[0]["clv"] is None


def test_combined_stats_are_sums():
    r = N.bets(N.pair([dk(60, -110, -110)], [nov(55, 0.60)]))[0]
    st = pl.DataFrame([{"season": r["season"], "week": r["week"], "team": r["game"].split("|")[0], "nkey": r["nkey"],
                        **{c: None for c in N.STAT_COLS}, "passing_yards": 200, "rushing_yards": 31, "receiving_yards": 7}])
    sn = pl.DataFrame(schema={"season": pl.Int64, "week": pl.Int64, "team": pl.Utf8, "nkey": pl.Utf8})
    got = {m: N.grade([{**r, "market": m, "line": 0.5}], st, sn)[0]["actual"] for m in ("pass_rush_yds", "rush_rec_yds", "rush_yds")}
    assert got == {"pass_rush_yds": 231, "rush_rec_yds": 38, "rush_yds": 31}


def test_exactly_three_points_counts_under_every_method():
    for m in N.DEVIG:
        assert len(N.bets(N.pair([dk(60, -110, -110)], [nov(55, 0.47)], method=m))) == 1 == len(N.bets(N.pair([dk(60, -110, -110)], [nov(55, 0.53)], method=m)))
        assert not N.bets(N.pair([dk(60, -110, -110)], [nov(55, 0.4701)], method=m))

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


def pair(d, n, method="proportional"):
    return N.last_looks(N.looks(d, n), method)


def bets(d, n, method="proportional"):
    return N.bets(N.looks(d, n), method)


def test_side_gap_and_price():
    r, = pair([dk(55, -120, 100)], [nov(60, 0.45)])
    p_dk = (120 / 220) / (120 / 220 + 0.5)                       # 0.5217
    assert r["side"] == "under" and r["odds"] == 100
    assert r["gap"] == pytest.approx((p_dk - 0.45) * 100)
    o, = bets([dk(55)], [nov(60, 0.531)])
    assert (o["side"], o["odds"]) == ("over", -110)
    assert bets([dk(55)], [nov(60, 0.529)]) == []                # 2.9 points


def test_only_looks_a_bettor_could_have_had():
    assert pair([dk(60)], [nov(91, 0.6)]) == []                  # 31 minutes apart
    assert len(pair([dk(60)], [nov(90, 0.6)])) == 1
    assert pair([dk(60)], [nov(59, 0.6)]) == []                  # Novig read after DraftKings was downloaded
    assert len(pair([dk(60, read=58)], [nov(59, 0.6)])) == 1     # DraftKings' price is from 60, downloaded at 58
    assert pair([dk(60)], [nov(65, 0.6, line=5.5)]) == []
    assert pair([dk(1, read=-1)], [nov(2, 0.6)]) == []           # downloaded after kickoff
    assert pair([dk(60)], [nov(65, 0.6, week=9)]) == []          # another meeting of the two teams


def test_last_look_for_the_test_first_gap_for_the_bet():
    d, n = [dk(300), dk(200, 105, -125), dk(60)], [nov(305, 0.52), nov(210, 0.58), nov(202, 0.60), nov(65, 0.51)]
    r, = pair(d, n)
    assert r["dk_t"] == ago(60) and r["p_novig"] == pytest.approx(0.51)
    b, = bets(d, n)                                              # no gap at 300, a gap at 200 with the closest book, gone by 60
    assert b["dk_t"] == ago(200) and b["p_novig"] == pytest.approx(0.60) and (b["side"], b["odds"]) == ("over", 105)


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


def _props(c, seed, n=7000, weeks=21, lean=0.0):
    """Graded props whose results follow DraftKings' log-odds plus c times Novig's difference, and a lean by stat no price shows."""
    rng = np.random.default_rng(seed)
    x, d, w = rng.normal(0, 0.15, n), rng.normal(0, 0.15, n), rng.integers(0, weeks, n)
    stat = rng.integers(0, 3, n)
    over = rng.random(n) < N.LT.expit(x + c * d + lean * np.array([-1, 0, 1])[stat])
    pd_, pn = N.LT.expit(x), N.LT.expit(x + d)
    return [{"season": 2027, "week": int(i) + 1, "market": ("rec", "rec_yds", "rush_yds")[m], "p_dk": a, "p_novig": b, "side": "over", "won": bool(o),
             "over": -110, "under": -110, "odds": -110, "units": 100 / 110 if o else -1.0, "gap": 4.0} for i, m, a, b, o in zip(w, stat, pd_, pn, over)]


def test_planted_novig_weight_found_and_noise_not():
    found = N.novig_adds({m: _props(1.0, 1) for m in N.DEVIG})
    assert N.verdict(found).startswith("NOVIG ADDS") and found["power"]["c"] == pytest.approx(1, abs=0.5)
    assert N.verdict({**found, "shin": {**found["shin"], "p": 0.01}}) == "NOT SHOWN"         # every method must pass
    few = N.novig_adds({m: _props(1.0, 1, weeks=4) for m in N.DEVIG})
    assert N.verdict(few) == "CANNOT BE JUDGED"


@pytest.mark.parametrize("weeks", [5, 8, 21])
def test_false_pass_rate_is_the_stated_level(weeks):
    p = np.array([N.novig_adds({"power": _props(0, s, n=1500, weeks=weeks, lean=0.2)})["power"]["p"] for s in range(500)])
    for level in (0.05, 0.025):
        assert np.mean(p <= level) < level + 3 * np.sqrt(level / 500)


def test_small_stats_share_an_intercept():
    s = np.array(["rec"] * 90 + ["rush_yds"] * 60 + ["pass_rush_yds"] * 3 + ["pass_yds"] * 9)
    assert dict(zip(*np.unique(N.intercepts(s), return_counts=True))) == {"rec": 90, "rush_yds": 72}


def test_under_benchmark_and_worth():
    r = [{"side": "over", "won": True, "under": 100, "over": -120}, {"side": "under", "won": True, "under": 100, "over": -120}]
    assert N.under_return(r) == 0.0
    assert N.worth({"side": "under", "p_novig": 0.4, "odds": 100}) == pytest.approx(0.2)


def _run(monkeypatch, tmp_path, final, played, rows):
    s = pl.DataFrame([{"season": y, "week": w, "result": 3 if played else None} for y, w in N.LOOKBACK + N.TEST])
    monkeypatch.setattr(N, "REPORT", tmp_path / "report.md"), monkeypatch.setattr(N, "VERDICT", tmp_path / "verdict.md")
    monkeypatch.setattr(N, "schedule", lambda _: s), monkeypatch.setattr(N, "schedule_index", lambda _: {})
    monkeypatch.setattr(N, "load", lambda _: ([], [])), monkeypatch.setattr(N, "looks", lambda *_: {})
    monkeypatch.setattr(N, "last_looks", lambda *_: rows), monkeypatch.setattr(N, "bets", lambda *_: rows[:200])
    monkeypatch.setattr(N, "results", lambda _: (None, None)), monkeypatch.setattr(N, "grade", lambda b, *_: b)
    monkeypatch.setattr(N, "closing", lambda b, *_: [{**r, "clv": None, "moved": None} for r in b])
    return N.run(final)


def test_judged_once_and_only_when_over(monkeypatch, tmp_path):
    rows = _props(1.5, 0, weeks=18)
    with pytest.raises(SystemExit):
        _run(monkeypatch, tmp_path, True, False, rows)
    _run(monkeypatch, tmp_path, True, True, rows)
    assert "**Verdict: NOVIG ADDS" in (tmp_path / "verdict.md").read_text()
    _run(monkeypatch, tmp_path, False, True, rows)               # a later look does not touch the verdict
    with pytest.raises(SystemExit):
        _run(monkeypatch, tmp_path, True, True, rows)


def test_verdict_written_with_no_props(monkeypatch, tmp_path):
    _run(monkeypatch, tmp_path, True, True, [])
    assert "**Verdict: CANNOT BE JUDGED**" in (tmp_path / "verdict.md").read_text()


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
    d, n = [dk(55, -150, 120)], [nov(60, 0.601)]
    r = {m: pair(d, n, m)[0] for m in N.DEVIG}
    assert r["power"]["p_dk"] > r["additive"]["p_dk"] > r["proportional"]["p_dk"]
    assert bets(d, n, "proportional") and not bets(d, n, "power")


def test_closing_line_value():
    b = bets([dk(55, -110, -110)], [nov(60, 0.40)])    # under at -110: break-even 0.5238
    later = dk(10, 120, -150)                                    # the under's fair chance is now 0.5690
    assert N.closing(b, [dk(60, -110, -110), later], "proportional")[0]["clv"] == pytest.approx((0.6 / (0.6 + 1 / 2.2)) / (110 / 210) - 1)
    assert N.closing(b, [dk(60, -110, -110)], "proportional")[0]["clv"] is None
    for line, way in ((b[0]["line"] - 1, 1), (b[0]["line"] + 1, -1)):                    # an under: a lower line is the bet's way
        r = N.closing(b, [dk(60, -110, -110), dk(30, 120, -150), {**later, "line": line}], "proportional")[0]
        assert (r["clv"], r["moved"]) == (None, way)
    assert N.closing(b, [dk(60, -110, -110), {**later, "read_t": later["kick"]}], "proportional")[0]["clv"] is None


def test_combined_stats_are_sums():
    r = bets([dk(55, -110, -110)], [nov(60, 0.60)])[0]
    st = pl.DataFrame([{"season": r["season"], "week": r["week"], "team": r["game"].split("|")[0], "nkey": r["nkey"],
                        **{c: None for c in N.STAT_COLS}, "passing_yards": 200, "rushing_yards": 31, "receiving_yards": 7}])
    sn = pl.DataFrame(schema={"season": pl.Int64, "week": pl.Int64, "team": pl.Utf8, "nkey": pl.Utf8})
    got = {m: N.grade([{**r, "market": m, "line": 0.5}], st, sn)[0]["actual"] for m in ("pass_rush_yds", "rush_rec_yds", "rush_yds")}
    assert got == {"pass_rush_yds": 231, "rush_rec_yds": 38, "rush_yds": 31}


def test_exactly_three_points_counts_under_every_method():
    for m in N.DEVIG:
        assert len(bets([dk(55, -110, -110)], [nov(60, 0.47)], m)) == 1 == len(bets([dk(55, -110, -110)], [nov(60, 0.53)], m))
        assert not bets([dk(55, -110, -110)], [nov(60, 0.4701)], m)


def test_both_download_folders_are_read_and_the_later_one_pairs(tmp_path, monkeypatch):
    """Refresh all: DraftKings 17:00, Novig 17:05:20, DraftKings again 17:05:40 in its own folder. Only the second download makes a look."""
    import gzip
    import json

    assert N.download_time("20261227T1700Z_w16.json.gz") == dt.datetime(2026, 12, 27, 17, 0, tzinfo=UTC)
    assert N.download_time("20261227T170540Z.json.gz") == dt.datetime(2026, 12, 27, 17, 5, 40, tzinfo=UTC)
    row = {"bookmaker": "draftkings", "market_key": "player_receptions", "home_team": "New York Jets", "away_team": "Buffalo Bills", "player": "A Player",
           "line": 4.5, "over_price": -110, "under_price": -110, "commence_time": "2026-12-27T18:00:00Z", "last_update": "2026-12-27T17:00:00Z"}
    for name in ("parlay/20261227T1700Z_w16.json.gz", "parlay_after_novig/20261227T170540Z.json.gz"):
        f = tmp_path / name
        f.parent.mkdir()
        with gzip.open(f, "wt") as h:
            json.dump([row], h)
    (tmp_path / "novig_books").mkdir()
    monkeypatch.setattr(N, "LIVE", tmp_path)
    d, _ = N.load({("BUF|NYJ", "2026-12-27"): (2026, 16, KICK)})
    assert [x["read_t"].strftime("%H:%M:%S") for x in d] == ["17:00:00", "17:05:40"]
    seen = N.looks(d, [{**BASE, "novig_t": dt.datetime(2026, 12, 27, 17, 5, 20, tzinfo=UTC), "cost_o": 0.55, "cost_u": 0.45}])
    (key, rows), = seen.items()
    assert key[:2] == (2026, 16) and [x["read_t"].strftime("%H:%M:%S") for x in rows] == ["17:05:40"]
    late = {**BASE, "novig_t": dt.datetime(2026, 12, 27, 17, 5, 40, 500000, tzinfo=UTC), "cost_o": 0.55, "cost_u": 0.45}
    assert N.looks(d, [late]) == {}                                    # read in the same second, after the request: not paired

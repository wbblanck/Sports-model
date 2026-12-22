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
nov = lambda m, p, **k: {**BASE, "novig_t": ago(m), "p_novig": p, **k}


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
    assert r["dk_t"] == ago(60) and r["p_novig"] == 0.60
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
    assert q["p_novig"] == pytest.approx(0.42 / 1.04) and (q["market"], q["line"], q["nkey"]) == ("rec", 4.5, N.norm_name("A Player"))
    assert N.novig_quotes(_novig_snap("0.30", "0.55"), idx) == []            # two sides cost 1.15
    assert N.novig_quotes(_novig_snap("0.38", "0.58", qty=1500), idx) == []  # less than $20 on a side


def test_grade():
    st = pl.DataFrame({"season": [2026] * 2, "week": [16] * 2, "team": ["BUF", "KC"], "nkey": ["a player", "a player"], **{c: [5, 0] for c in N.STAT.values()}})
    sn = pl.DataFrame({"season": [2026], "week": [16], "team": ["NYJ"], "nkey": ["no stats"]})
    row = {**BASE, "side": "over", "odds": 120}
    g = N.grade([row, {**row, "side": "under", "odds": -125}, {**row, "nkey": "no stats", "side": "under", "odds": -125}, {**row, "nkey": "inactive"},
                 {**row, "line": 5.0}], st, sn)
    assert [r["units"] for r in g] == [1.2, -1.0, 0.8]           # inactive void, 5.0 a push


def _season(p, seed, n=60, weeks=21):
    rng = np.random.default_rng(seed)
    return [{"season": 2027, "week": w, "won": bool(x), "units": 100 / 110 if x else -1.0} for w in range(weeks) for x in rng.random(n) < p]


def test_planted_edge_found_and_noise_not():
    assert all(N.verdict(N.roi(_season(0.62, s))) == "PASS" for s in range(10))
    assert sum(N.verdict(N.roi(_season(0.5238, s))) == "PASS" for s in range(60)) <= 3
    assert N.verdict(N.roi(_season(0.40, 1))) == "LOSES"
    assert N.verdict(N.roi(_season(0.9, 1, weeks=4))) == "CANNOT BE JUDGED"

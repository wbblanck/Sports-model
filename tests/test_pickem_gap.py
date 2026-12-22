"""Known-answer checks for the Underdog line-gap test (docs/pickem_line_gap_preregistration.md)."""
import datetime as dt
import math
import random

import pytest

from nflbet.props import pickem_gap as G

T0 = dt.datetime(2026, 12, 6, 12, tzinfo=dt.timezone.utc)


def _row(book, line, player="Aaron Jones", mk=None, ko="2026-12-06T18:00:00Z", m_over=1.0, m_under=1.0):
    base = {"home_team": "New Orleans Saints", "away_team": "Minnesota Vikings", "player": player, "period": "FULL", "line": line,
            "commence_time": ko, "bookmaker": book}
    if book == "underdog":
        d = lambda m: round(math.sqrt(3.5) * m, 2)
        return {**base, "market_key": mk or "player_receptions", "available_sides": ["over", "under"],
                "selection_by_side": {"over": {"payout_multiplier": m_over}, "under": {"payout_multiplier": m_under}},
                "product_quotes": {"over": {"products": {"fantasy": {"decimal": d(m_over)}}},
                                   "under": {"products": {"fantasy": {"decimal": d(m_under)}}}}}
    return {**base, "market_key": mk or ("player_receptions"), "over_price": -110, "under_price": -110}


def test_gap_hand_cases():
    assert G.favourable_gap("under", 4.5, 4.0) == pytest.approx(0.125)       # higher line is better for an under
    assert G.favourable_gap("over", 4.5, 4.0) == pytest.approx(-0.125)
    assert G.favourable_gap("over", 3.5, 4.0) == pytest.approx(0.125)
    assert G.favourable_gap("over", 3.5, 0.0) is None


def test_returns_hand_cases():
    c = 1 / (math.sqrt(3.5) * 1.0)
    assert G.leg_return("over", 3.5, c, 4) == pytest.approx(math.sqrt(3.5) - 1)   # win pays 1/cost - 1
    assert G.leg_return("over", 3.5, c, 3) == -1.0
    assert G.leg_return("under", 3.5, c, 3.5) == 0.0                              # push
    assert G.leg_return("under", 3.5, c, None) is None                            # void


def test_legs_use_unanimous_book_line_and_skip_after_kickoff():
    rows = [_row("draftkings", 4.0), _row("fanduel", 4.0), _row("underdog", 4.5, m_under=0.91)]
    leg = G.legs_from_rows(rows, 14, T0)[("MIN|NO", "aaron jones", "rec", "under")]
    assert leg["gap"] == pytest.approx(0.125) and leg["cost"] == pytest.approx(1 / (math.sqrt(3.5) * 0.91))
    assert G.legs_from_rows(rows, 14, dt.datetime(2026, 12, 6, 18, 1, tzinfo=dt.timezone.utc)) == {}        # after kickoff
    split = [_row("draftkings", 4.0), _row("fanduel", 3.5), _row("underdog", 4.5)]
    assert G.legs_from_rows(split, 14, T0)[("MIN|NO", "aaron jones", "rec", "under")]["gap"] is None        # books disagree: ineligible


def _legs(n, edge, seed):
    """n favourable-gap legs over n/3 games: hit rate chosen so the mean return at cost 0.5345 is about `edge`."""
    rng, c = random.Random(seed), 1 / math.sqrt(3.5)
    p = (1 + edge) * c                                                         # P(win) giving mean return edge
    out = []
    for i in range(n):
        win = rng.random() < p
        out.append({"side": "over", "line": 3.5, "cost": c, "gap": 0.2, "actual": 4 if win else 3, "game": f"g{i // 3}", "week": 8 + i % 6})
    return out


def test_planted_edge_found_and_noise_not():
    assert G.evaluate(_legs(1500, 0.12, 1), reps=2000)["pass"]                 # planted +12% edge
    fp = sum(G.evaluate(_legs(500, 0.0, s), reps=400)["pass"] for s in range(200))
    assert fp / 200 < 0.10                                                     # zero edge: about 5% false positives
    small = G.evaluate(_legs(200, 0.30, 3), reps=500)
    assert not small["pass"] and small["n"] == 200                             # under the 300-leg minimum


def test_gap_threshold_and_voids_excluded():
    legs = _legs(400, 0.5, 5)
    legs[0]["gap"] = 0.04; legs[1]["actual"] = None; legs[2]["gap"] = None
    assert G.evaluate(legs, reps=200)["n"] == 397

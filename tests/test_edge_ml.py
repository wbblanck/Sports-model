"""Hand cases for the moneyline test (docs/edge_audit/moneyline.md), and a planted edge that must be found while a guessing model is not."""
import datetime as dt
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "scripts"))
pytest.importorskip("scipy")
import edge_ml as M  # noqa: E402

UTC = dt.timezone.utc


def quote(game, venue, home, away, season=2023, week=1, src="espn"):
    return {"season": season, "week": week, "game_id": game, "player_id": "game", "market": "moneyline", "line": 0.0, "venue": venue, "over": home, "under": away, "t": None, "src": src}


def y(rows):
    return pl.DataFrame([{"game_id": g, "player_id": "game", "market": "moneyline", "y": float(v)} for g, v in rows])


def test_novig_side_fills_the_other_sides_bid_and_pays_the_fee():
    m = {"fee": {"preGame": {"coefficient": "0.03", "makerCredit": "0"}, "live": {"coefficient": "0.06", "makerCredit": "0.1"}, "coefficient": "0.06", "makerCredit": "0.1", "charged": "WHEN_LIVE"},
         "outcomes": [{"name": "DET", "bid": {"price": "0.71", "qty": 50000}}, {"name": "NYG", "bid": {"price": "0.28", "qty": 50000}}]}
    home, away = M.novig(m, "DET", "NYG", dt.datetime(2026, 12, 20, tzinfo=UTC))
    assert 1 / home == pytest.approx(0.72 + 0.03 * 0.72 * 0.28) and 1 / away == pytest.approx(0.29 + 0.03 * 0.29 * 0.71)
    m["outcomes"][0]["bid"]["qty"] = 9_999
    assert M.novig(m, "DET", "NYG", dt.datetime(2026, 12, 20, tzinfo=UTC)) is None


def test_a_book_with_its_teams_swapped_is_screened_out():
    q = pl.DataFrame([quote("g", "A", 1.5, 2.8), quote("g", "B", 1.52, 2.7), quote("g", "C", 2.8, 1.5)], schema_overrides={"t": pl.Datetime("us", "UTC")})
    assert M.screen(q)["venue"].to_list() == ["A", "B"] and M.screen(q, None).height == 3


def test_the_rules_need_both_conditions_and_a_tie_returns_the_stake():
    q = pl.DataFrame([quote("g", "A", 2.4, 1.7), quote("g", "B", 2.0, 1.9)], schema_overrides={"t": pl.Datetime("us", "UTC")})
    o = M.make_offers(q)                                                         # B's no-cut home chance is about 48.7%; A needs 41.7%
    yes, no = (M.view(o, pl.DataFrame({"game_id": ["g"], "p": [p]})) for p in (0.5, 0.40))
    b = M.pick(yes, "All", "BOTH")
    assert b.select("venue", "side").rows() == [("A", "over")] and M.pick(no, "All", "BOTH").select("venue", "side").rows() == [("B", "under")]   # the other side's good price
    assert M.pick(yes, "TO", "BOTH").height == 1 and M.pick(M.view(o, pl.DataFrame({"game_id": ["g"], "p": [0.42]})), "T1", "BOTH")["side"].to_list() == ["under"]   # 0.8% value on A, 10% on B's away side
    for margin, profit in ((3, 1.4), (0, 0.0), (-1, -1.0)):
        assert M.C.settle(b, y([("g", margin)]))["profit"][0] == pytest.approx(profit)


def test_pinnacle_is_a_fair_price_but_never_the_bet():
    q = pl.DataFrame([quote("g", "Pinnacle", 2.4, 1.7), quote("g", "B", 2.0, 1.9)], schema_overrides={"t": pl.Datetime("us", "UTC")})
    assert "Pinnacle" not in M.pick(M.view(M.make_offers(q), pl.DataFrame({"game_id": ["g"], "p": [0.5]})), "All", "BOTH")["venue"].to_list()


def test_planted_edge_is_found_and_a_guess_is_not():
    r = np.random.default_rng(1)
    n = 4000
    shared, own = r.normal(0, 0.6, n), r.normal(0, 0.8, n)
    true, book = 1 / (1 + np.exp(-(shared + own))), 1 / (1 + np.exp(-shared * 0.9))
    rows, won = [], r.random(n) < true
    for i in range(n):
        for v in "AB":
            f = np.clip(book[i] + r.normal(0, 0.02), 0.05, 0.95)
            rows.append(quote(f"{2014 + i % 13}_{i % 18 + 1:02d}_{i}", v, 1 / (f + 0.01), 1 / (1 - f + 0.01), 2014 + i % 13, i % 18 + 1))
    q = pl.DataFrame(rows, schema_overrides={"t": pl.Datetime("us", "UTC")})
    ids = [f"{2014 + i % 13}_{i % 18 + 1:02d}_{i}" for i in range(n)]
    models = {"knows": pl.DataFrame({"game_id": ids, "p": true}), "guess": pl.DataFrame({"game_id": ids, "p": np.clip(book + r.normal(0, 0.1, n), 0.02, 0.98)})}
    o = M.make_offers(M.screen(q))
    c = M.counts(o, models)
    out = M.judge(o, models, y([(g, 3 if w else -3) for g, w in zip(ids, won)]), c["betting_tests"], c["accuracy_tests"])
    assert out["knows|all"]["All"]["verdict"] == "PASS" and out["knows|all"]["accuracy"]["verdict"] == "PASS"
    assert out["guess|all"]["All"]["verdict"] == "NOT SHOWN" and out["guess|all"]["accuracy"]["verdict"] == "NOT SHOWN"
    g = M.one_game(o.filter(pl.col("n_ind") >= 1), y([(g, 3 if w else -3) for g, w in zip(ids, won)]))
    b = M.blended(g, M.market(o), models)
    assert M.accuracy(g, b["knows" + M.BLEND])["better_by"] > 0.02 and abs(M.accuracy(g, b["guess" + M.BLEND])["better_by"]) < 0.01

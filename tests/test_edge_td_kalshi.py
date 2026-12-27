"""Hand cases for the Kalshi touchdown test (docs/edge_audit/anytime_td_kalshi.md)."""
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import edge_td_kalshi as K  # noqa: E402
import edge_td_test as T  # noqa: E402

H = 3600


def hour(t, bid, ask):
    return {"t": t, "bid_d": bid, "ask_d": ask}


def test_cost_is_the_ask_plus_kalshis_fee():
    assert K.cost(0.40) == pytest.approx(0.40 + 0.07 * 0.4 * 0.6)


def test_the_last_usable_hour_before_kickoff_is_taken():
    k = 100 * H
    c = [hour(k - 2 * H, 0.30, 0.34), hour(k - H, 0.31, 0.35), hour(k, 0.20, 0.45), hour(k + H, 0.9, 0.95)]
    assert K.kickoff_price(c, k) == (0.31, 0.35, k - H)                    # kickoff's own hour is too wide, the next is after the start
    assert K.kickoff_price(c, k, k - 2 * H + 5) == (0.30, 0.34, k - 2 * H)  # at the sportsbooks' time
    assert K.kickoff_price([hour(k - 4 * H, 0.3, 0.34)], k) is None


def test_names_in_every_title_form():
    assert [K.player_name(x) for x in ("A Back: 1+ touchdowns", "A Back: Anytime Touchdown", "X at Y: Anytime Touchdown Scorer: A Back")] == ["A Back"] * 3


def offers(ask, books):
    k = 100 * H
    m = pl.DataFrame({"season": [2025], "week": [1], "game_id": ["g"], "player_id": ["p"], "kickoff": [k], "candles": [json.dumps([hour(k - H, ask - 0.02, ask)])]})
    q = pl.DataFrame({"game_id": ["g"] * len(books), "player_id": ["p"] * len(books), "over": [1 / b for b in books]})
    e = pl.DataFrame(schema={"game_id": pl.Utf8, "player_id": pl.Utf8, "books_avg": pl.Float64, "books_best": pl.Float64, "n_books": pl.UInt32, "T": pl.Int64})
    return K.build_offers(m, K.screen(q), e)


def test_a_bet_needs_the_price_and_the_model():
    o = offers(0.30, [0.36, 0.40])
    c = 0.30 + 0.07 * 0.3 * 0.7
    assert o["be"][0] == pytest.approx(c) and o["edge"][0] == pytest.approx(0.38 - c) and o["next_gap"][0] == pytest.approx(0.36 / c - 1) and o["mid"][0] == pytest.approx(0.29)
    n = lambda o, p, rule, group="BOTH": K.pick(o.with_columns(pl.lit(p).alias("p")), rule, group).height  # noqa: E731
    assert [n(o, 0.32, r) for r in T.RULES] == [1, 0, 0] and [n(o, 0.34, r) for r in T.RULES] == [1, 1, 1] and n(o, 0.31, "All") == 0
    dear = offers(0.40, [0.36, 0.40])
    assert [n(dear, 0.9, r) for r in T.RULES] == [0, 0, 0] and n(dear, 0.9, "T1", "MODEL ONLY") == 1


def test_a_planted_model_passes_and_a_random_one_does_not():
    rng = np.random.default_rng(1)
    n = 31 * 150
    true = rng.beta(2, 6, n)
    ask = np.clip(true + rng.normal(0, 0.10, n), 0.03, 0.95)
    o = pl.DataFrame({"season": [2025 if i // 150 < 18 else 2026 for i in range(n)], "week": [i // 150 % 18 + 1 for i in range(n)], "game_id": [f"g{i // 10}" for i in range(n)], "player_id": [f"p{i}" for i in range(n)],
                      "market": "tds", "line": 0.5, "venue": "Kalshi", "side": "over", "be": ask, "mid": ask - 0.01, "edge": 0.02, "next_gap": 0.06, "n_ind": 3})
    y = o.select("player_id", "game_id", "market", pl.Series("y", (rng.random(n) < true).astype(float)))
    p = lambda v: o.select("game_id", "player_id", pl.Series("p", v))  # noqa: E731

    def judged(o, name, chance):
        m = {name: p(chance)}
        return K.judge(o, m, y, K.counts(o, m)["judged_betting_tests"])
    a = judged(o, "knows", true)["knows|2025-2026"]                                     # prices are off by 10 points at random and the model knows the truth
    fair = o.with_columns(pl.Series("be", true + 0.01), pl.Series("mid", true))         # prices are right and the model guesses
    r = judged(fair, "guesses", rng.permutation(true))
    b = r["guesses|2025-2026"]
    assert a["All"]["verdict"] == a["top_test"]["verdict"] == "PASS"
    assert b["All"]["verdict"] == b["top_test"]["verdict"] == "NOT SHOWN"
    assert "verdict" not in r["guesses|2025"]["All"]

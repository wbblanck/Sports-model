"""Known answers for Part A of docs/maker_preregistration.md."""
import math

import numpy as np
import polars as pl

from nflbet.fairprice import maker as M


def trade(mid, taker_side, price, qty, mins, over, game="g1"):
    """One trade: the taker buys `taker_side` at `price`; the maker holds the other side at 1 - price."""
    other = "Under" if taker_side == "Over" else "Over"
    base = {"marketId": mid, "game_id": game, "mins": float(mins), "over": over, "qty": float(qty)}
    return [base | {"side": "TAKER", "held": taker_side, "cost": price * qty},
            base | {"side": "MAKER", "held": other, "cost": (1 - price) * qty}]


def test_profit_hand_case():
    m = M.prepare(pl.DataFrame(trade("a", "Over", 0.55, 100, 120, 0)))      # Under wins: maker paid 45c, gets $1
    assert m.height == 1 and m["held"][0] == "Under"
    s = M.summary(m, "profit", "w_all")
    assert math.isclose(s["cents"], 55) and math.isclose(s["per100"], 100 * 0.55 / 0.45)


def test_live_trades_and_voids_are_left_out():
    m = M.prepare(pl.DataFrame(trade("a", "Over", 0.5, 10, -5, 1) + trade("b", "Over", 0.5, 10, 60, None),
                               infer_schema_length=None))
    assert m["marketId"].to_list() == ["b"]
    assert M.summary(m, "profit", "w_all") is None


def test_move_to_the_close():
    rows = trade("a", "Over", 0.55, 10, 120, 1) + trade("a", "Over", 0.60, 30, 20, 1) + trade("a", "Under", 0.36, 10, 5, 1)
    m = M.prepare(pl.DataFrame(rows))
    early = m.filter(pl.col("mins") == 120)
    close_over = (0.60 * 30 + 0.64 * 10) / 40                              # the Under taker at 36c says Over 64c
    assert math.isclose(early["move"][0], (1 - close_over) - 0.45)
    assert math.isclose(early["move_mid"][0], (1 - (0.60 + 0.64) / 2) - 0.45)
    assert m.filter(pl.col("mins") < 30)["move"].null_count() == 2         # trades inside the window have no move


def test_small_weight_caps_big_trades():
    m = M.prepare(pl.DataFrame(trade("a", "Over", 0.5, 1000, 60, 0) + trade("b", "Over", 0.5, 10, 60, 1)))
    assert math.isclose(M.summary(m, "profit", "w_small")["cents"], 0, abs_tol=1e-9)
    assert M.summary(m, "profit", "w_all")["cents"] > 40


def planted(edge, seed):
    r, rows = np.random.default_rng(seed), []
    for g in range(60):
        for k in range(40):
            p = r.uniform(0.3, 0.7)
            rows += trade(f"{g}-{k}", "Over", p + edge, 10, 60, int(r.random() < p), f"g{g}")
    return M.summary(M.prepare(pl.DataFrame(rows)), "profit", "w_all", n=2000)


def test_planted_edge_found_and_noise_not():
    s = planted(0.05, 1)
    assert s["cents_ci"][0] > 0 and s["cents_ci"][0] < 5 < s["cents_ci"][1]
    ranges = [planted(0.0, 10 + i)["cents_ci"] for i in range(20)]
    assert sum(not lo < 0 < hi for lo, hi in ranges) <= 4

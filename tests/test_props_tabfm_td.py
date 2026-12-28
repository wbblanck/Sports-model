"""Hand cases for the anytime touchdown price test (scripts/props_tabfm_td.py)."""
import sys
from pathlib import Path

import polars as pl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
TD = pytest.importorskip("props_tabfm_td")
from nflbet.audit import core as C  # noqa: E402


def quotes(prices):
    return pl.DataFrame([{"season": 2025, "week": 3, "game_id": "g", "player_id": who, "venue": v, "over": o} for who, v, o in prices])


def test_price_edge_next_gap_and_screen():
    # A: break-evens 0.25, 0.20, 0.30 (the second is the best price); B: one book only; C: 0.05 against 0.40 is an error
    d, bad = TD.price_edges(quotes([("A", "x", 4.0), ("A", "y", 5.0), ("A", "Pinnacle", 1 / 0.30), ("B", "x", 3.0), ("C", "x", 2.5), ("C", "y", 20.0)]))
    assert bad == 1 and d["player_id"].unique().to_list() == ["A"]                      # C is left with one book
    y = d.filter(pl.col("venue") == "y").row(0, named=True)
    assert y["edge"] == pytest.approx(0.275 - 0.20) and y["next_gap"] == pytest.approx(0.25 / 0.20 - 1) and y["n_ind"] == 2
    assert d.filter(pl.col("venue") == "x")["edge"][0] == pytest.approx(0.25 - 0.25)
    assert "Pinnacle" not in d["venue"].to_list()


def test_pick_needs_price_and_model_and_settles():
    d, _ = TD.price_edges(quotes([("A", "x", 4.0), ("A", "y", 5.0), ("B", "x", 3.0), ("B", "y", 3.1)]))
    d = d.with_columns(pl.when(pl.col("player_id") == "A").then(0.30).otherwise(0.10).alias("p"))
    b = TD.pick(d, "All", "BOTH")
    assert b.height == 1 and b["player_id"][0] == "A" and b["venue"][0] == "y"          # TabFM does not like B
    assert TD.pick(d, "All", "PRICE ONLY").height == 2 and TD.pick(d, "TO", "BOTH").height == 1
    res = pl.DataFrame({"game_id": ["g"], "player_id": ["A"], "market": ["tds"], "y": [1.0]})
    s = C.settle(b, res)
    assert s["result"][0] == "win" and s["profit"][0] == pytest.approx(4.0)
    assert C.settle(b, res.with_columns(pl.lit(0.0).alias("y")))["profit"][0] == -1.0
    assert C.settle(b, res.clear())["result"][0] == "void"


def test_yes_accuracy_counts():
    d, _ = TD.price_edges(quotes([("A", "x", 2.0), ("A", "y", 2.2), ("B", "x", 5.0), ("B", "y", 5.5), ("C", "x", 3.0), ("C", "y", 3.1)]))
    d = d.with_columns(pl.col("player_id").replace_strict({"A": 0.2, "B": 0.6, "C": 0.1}, return_dtype=pl.Float64).alias("p"))
    res = pl.DataFrame({"game_id": ["g"] * 3, "player_id": ["A", "B", "C"], "market": ["tds"] * 3, "y": [1.0, 0.0, 0.0]})
    g = TD.one_each(d, res)
    assert g.height == 3 and g["scored"].sum() == 1
    t = TD.top_picks(g, 1)                                              # TabFM's likeliest is B, the books' is A
    assert t["tabfm"] == 0.0 and t["books"] == 1.0 and t["lo"] == t["hi"] == -1.0
    assert [r["players"] for r in TD.bands(g, "p")] == [0, 1, 1, 0, 0, 0, 1]
    y = TD.yes_picks(C.settle(TD.pick(d, "All", "BOTH"), res))          # only B clears its price
    assert y["picks"] == 1 and y["scored"] == 0.0 and y["tabfm_said"] == 0.6

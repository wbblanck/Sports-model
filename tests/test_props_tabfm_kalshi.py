"""Hand cases for the Kalshi anytime touchdown test (scripts/props_tabfm_kalshi.py)."""
import json
import sys
from pathlib import Path

import polars as pl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
KT = pytest.importorskip("props_tabfm_kalshi")

KO = 100_000


def candle(hours_before, bid, ask):
    return {"t": KO - int(hours_before * 3600), "bid": f"{bid:.4f}" if bid is not None else None, "ask": f"{ask:.4f}" if ask is not None else None}


def test_kickoff_price_picks_the_last_usable_candle():
    c = [candle(4, 0.30, 0.32), candle(2, 0.40, 0.42), candle(1, 0.44, 0.46), candle(0, 0.10, 0.60), candle(-1, 0.98, 0.99)]
    assert KT.kickoff_price(c, KO)[:2] == (0.44, 0.46)                    # the kickoff candle's spread is too wide, the later one is after kickoff
    assert KT.kickoff_price(c, KO, at=KO - 5400)[:2] == (0.40, 0.42)      # a sportsbook price 90 minutes before: nothing later is used
    assert KT.kickoff_price([candle(4, 0.30, 0.32)], KO) is None          # too old
    assert KT.cost(0.5) == pytest.approx(0.5 + 0.07 * 0.25)


def test_player_name_from_each_title_form():
    assert KT.player_name("Jadarian Price: 1+ touchdowns") == "Jadarian Price"
    assert KT.player_name("George Holani: Anytime Touchdown") == "George Holani"
    assert KT.player_name("Houston at New England: Anytime Touchdown Scorer: TreVeyon Henderson") == "TreVeyon Henderson"


def test_offers_rules_and_settlement():
    m = pl.DataFrame([{"season": 2025, "week": 3, "game_id": "g", "player_id": who, "kickoff": KO, "candles": json.dumps([candle(1, a - 0.02, a)])}
                      for who, a in (("A", 0.30), ("B", 0.50), ("C", 0.20))])
    books = KT.screen(pl.DataFrame([{"game_id": "g", "player_id": who, "venue": v, "over": o} for who, v, o in
                                    [("A", "x", 2.5), ("A", "y", 2.6), ("B", "x", 2.5), ("B", "y", 2.4), ("C", "x", 4.0), ("C", "y", 40.0)]]))
    assert books.filter(pl.col("player_id") == "C")["n_books"][0] == 1      # 1/40 is under half of 1/4: dropped
    none = books.clear().with_columns(pl.lit(None, dtype=pl.Int64).alias("T"))
    d = KT.build_offers(m, books, none).with_columns(pl.col("player_id").replace_strict({"A": 0.40, "B": 0.60, "C": 0.10}, return_dtype=pl.Float64).alias("p"))
    a = d.filter(pl.col("player_id") == "A").row(0, named=True)
    assert a["be"] == pytest.approx(0.3147) and a["edge"] == pytest.approx((1 / 2.5 + 1 / 2.6) / 2 - 0.3147)
    assert sorted(KT.pick(d, "All", "BOTH")["player_id"]) == ["A"]          # B costs more than the books; TabFM does not like C
    assert sorted(KT.pick(d, "All", "PRICE ONLY")["player_id"]) == ["A", "C"]
    assert sorted(KT.pick(d, "T1", "MODEL ONLY")["player_id"]) == ["A", "B"]
    res = pl.DataFrame({"game_id": ["g"], "player_id": ["A"], "market": ["tds"], "y": [1.0]})
    s = KT.C.settle(KT.pick(d, "All", "BOTH"), res)
    assert s["profit"][0] == pytest.approx(1 / 0.3147 - 1)

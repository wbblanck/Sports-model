"""The best model pairs by prop type (scripts/model_pairs.py): hand cases, a planted pair, and the page against its file."""
import re
import sys
from pathlib import Path

import numpy as np
import polars as pl

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts")]
import model_pairs as M  # noqa: E402

from nflbet.audit import board as Bd  # noqa: E402
from nflbet.site import more  # noqa: E402


def bets(profit: list[float]) -> pl.DataFrame:
    return pl.DataFrame({"season": [2026] * len(profit), "week": [5 + i % 10 for i in range(len(profit))], "game_id": [f"g{i}" for i in range(len(profit))], "profit": profit,
                         "result": ["win" if p > 0 else "loss" for p in profit]})


def test_a_model_likes_a_side_only_when_its_chance_beats_the_price():
    b = pl.DataFrame({"game_id": ["a", "b"], "side": ["over", "under"], "be": [0.52, 0.52], "profit": [1.0, 1.0]})
    ch = pl.DataFrame({"model": ["x", "x", "y", "y"], "game_id": ["a", "b", "a", "b"], "chance": [0.53, 0.53, 0.52, 0.47]})
    assert M.liked(b, ch, ["game_id"], ["x", "y", "z"]).tolist() == [[True, False, False], [False, True, False]]


def test_a_planted_pair_is_found_and_the_limits_are_strict():
    win = [1.0] * 20 + [-1.0] * 6                                    # 26 bets
    d = bets(win + [-1.0] * 30)
    L = np.zeros((56, 3), bool)
    L[:26, 0] = L[:26, 1] = L[26:, 2] = L[26:, 0] = True             # a and b share the winners, a and c the losers
    x = M.best({"2026": (d, L), "2024_25": (d.head(25), L[:25])}, ["a", "b", "c"])
    assert [p["models"] for p in x["pairs"]] == [["a", "b"]] and x["passed"] == {"2026": 1, "2024_25": 0} and x["passed_both"] == 0
    assert x["pairs"][0]["2026"]["n"] == 26 and x["pairs"][0]["2026"]["W"] == 20 and abs(x["pairs"][0]["2026"]["roi"] - 14 / 26) < 1e-4
    assert x["pairs"][0]["2024_25"]["n"] == 25                       # 25 is not more than 25
    assert x["every"]["2026"]["n"] == 56


def test_a_pair_that_passed_both_periods_comes_first():
    d, L = bets([1.0] * 18 + [-1.0] * 12 + [1.0] * 25 + [-1.0] * 5), np.zeros((60, 4), bool)
    L[:30, 0] = L[:30, 1] = L[30:, 2] = L[30:, 3] = True
    old = np.zeros((60, 4), bool)
    old[:30, 0] = old[:30, 1] = True
    x = M.best({"2026": (d, L), "2024_25": (d, old)}, ["a", "b", "c", "d"])
    assert [p["models"] for p in x["pairs"]] == [["a", "b"], ["c", "d"]] and x["passed_both"] == 1 and x["pairs"][1]["2024_25"] is None


def test_the_chart_shows_the_file_one_prop_type_at_a_time():
    d = Bd.model_pairs()
    h = more.pairs(d)
    shown = [m for m in more.PAIR_ORDER if d["props"][m]["pairs"]]
    assert set(more.PAIR_ORDER) == set(d["props"]) and h.count("<h3>") == h.count('class="hm tiles"') == len(shown)
    assert "All props" not in h and "Other props" not in h and "Ringed" not in h
    for m, block in zip(shown, h.split("<h3>")[1:]):
        rows = [*d["props"][m]["pairs"], d["props"][m]["every"]]
        counts = [int(n.replace(",", "")) for n in re.findall(r"<span>([\d,]+)</span></td>", block)]
        assert counts == [r[k]["n"] for r in rows for k in ("2026", "2024_25") if r[k]], m
        assert all(" + ".join(p["models"]) in block for p in d["props"][m]["pairs"])
        by = d["props"][m]["by"]
        assert all(p[by]["n"] > d["enough"] and p[by]["roi"] > d["return"] for p in d["props"][m]["pairs"])

"""Hand cases for the anytime touchdown test of the audit's models (scripts/edge_td_test.py). The first two are the TabFM test's own."""
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
TD = pytest.importorskip("edge_td_test")
from nflbet.audit import core as C  # noqa: E402


def quotes(prices):
    return pl.DataFrame([{"season": 2025, "week": 3, "game_id": "g", "player_id": who, "venue": v, "over": o} for who, v, o in prices])


def test_price_edge_next_gap_and_screen():
    # A: break-evens 0.25, 0.20, 0.30 (the second is the best price); B: one book only; C: 0.05 against 0.40 is an error
    d, bad = TD.price_edges(quotes([("A", "x", 4.0), ("A", "y", 5.0), ("A", "Pinnacle", 1 / 0.30), ("B", "x", 3.0), ("C", "x", 2.5), ("C", "y", 20.0)]))
    assert bad == 1 and d["player_id"].unique().to_list() == ["A"]                      # C is left with one book
    y = d.filter(pl.col("venue") == "y").row(0, named=True)
    assert y["edge"] == pytest.approx(0.275 - 0.20) and y["next_gap"] == pytest.approx(0.25 / 0.20 - 1) and y["n_ind"] == 2
    assert d.filter(pl.col("venue") == "x")["edge"][0] == pytest.approx(0.0)
    assert "Pinnacle" not in d["venue"].to_list()


def test_pick_needs_price_and_model_and_settles():
    d, _ = TD.price_edges(quotes([("A", "x", 4.0), ("A", "y", 5.0), ("B", "x", 3.0), ("B", "y", 3.1), ("Z", "x", 3.0), ("Z", "y", 9 / 2)]))
    d = TD.with_model(d, pl.DataFrame({"game_id": ["g", "g"], "player_id": ["A", "B"], "p": [0.30, 0.10]}))
    b = TD.pick(d, "All", "BOTH")
    assert b.select("player_id", "venue").rows() == [("A", "y")]        # the model does not like B and has no chance for Z
    assert TD.pick(d, "All", "PRICE ONLY").height == 3 and TD.pick(d, "TO", "BOTH").height == 1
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
    t = TD.top_picks(g, 1)                                              # the model's likeliest is B, the books' is A
    assert t["model"] == 0.0 and t["books"] == 1.0 and t["lo"] == t["hi"] == -1.0
    assert [r["players"] for r in TD.bands(g, "p")] == [0, 1, 1, 0, 0, 0, 1]
    y = TD.yes_picks(C.settle(TD.pick(d, "All", "BOTH"), res))
    assert y["picks"] == 1 and y["scored"] == 0.0 and y["model_said"] == 0.6
    w = TD.weekly_gap(g, 1)
    assert w["weeks"] == 1 and w["gap"] == -1.0 and w["p"] == 1.0       # one week cannot pass


def world(seed=0, weeks=16, players=60):
    """Players with a true chance; two books post noisy prices with a cut; one model knows the truth, one knows nothing."""
    r, rows, know, res = np.random.default_rng(seed), [], [], []
    for w in range(1, weeks + 1):
        for i in range(players):
            c, k = r.uniform(0.05, 0.6), dict(season=2025, week=w, game_id=f"2025_{w}", player_id=f"{w}_{i}")
            for v in ("x", "y"):
                rows.append({**k, "venue": v, "over": 1 / min(0.95, max(0.03, c * 1.03 + r.normal(0, 0.2)))})
            know.append((k["game_id"], k["player_id"], c, r.uniform(0.05, 0.6)))
            res.append((k["game_id"], k["player_id"], "tds", float(r.random() < c)))
    a = pl.DataFrame(know, schema=["game_id", "player_id", "truth", "noise"], orient="row")
    models = {m: a.select("game_id", "player_id", pl.col(m).alias("p")) for m in ("truth", "noise")}
    return TD.price_edges(pl.DataFrame(rows))[0], models, pl.DataFrame(res, schema=["game_id", "player_id", "market", "y"], orient="row")


def test_planted_model_passes_and_noise_does_not():
    o, models, y = world()
    c = TD.counts(o, models)
    assert "truth|2024-2025|All" in c["judged_tests"] and c["factor"] == pytest.approx(TD.factor(len(c["judged_tests"])), abs=1e-3)
    out = TD.judge(o, models, y, c["judged_tests"])
    assert out["truth|2024-2025"]["All"]["verdict"] == "PASS" and out["truth|2024-2025"]["top_test"]["verdict"] == "PASS"
    assert out["noise|2024-2025"]["All"]["verdict"] == "NOT SHOWN" and out["noise|2024-2025"]["top_test"]["verdict"] == "NOT SHOWN"
    assert out["truth|2026"]["All"]["verdict"] == "CAN'T TELL" and "verdict" not in out["truth|2023"]["All"]


def test_simulators_are_reported_not_judged():
    o, models, y = world(1)
    models = {"player_sim": models["truth"], "B-1.2": models["noise"]}
    c = TD.counts(o, models)
    assert not [k for k in c["judged_tests"] if k.startswith("player_sim")]
    out = TD.judge(o, models, y, c["judged_tests"])
    assert out["player_sim|2024-2025"]["All"]["verdict"] == "NOT JUDGED" and "verdict" not in out["player_sim|2024-2025"]["top_test"]


def test_wrong_book_weeks_are_dropped_and_would_be_noticed():
    k = [{"season": 2025, "week": w, "game_id": f"g{w}", "player_id": str(i), "venue": v, "over": o * (2.5 if v == "BetMGM" and w >= 16 else 1.0)}
         for w in (15, 16) for i in range(12) for v, o in (("BetMGM", 4.0), ("DraftKings", 4.2))]
    q = pl.DataFrame(k)
    assert dict(TD.agreement(q).select("week", "near").rows()) == {15: 1.0, 16: 0.0}
    left = TD.without_wrong_prices(q)
    assert left.filter(pl.col("week") == 16)["venue"].unique().to_list() == ["DraftKings"] and left.filter(pl.col("week") == 15).height == 24

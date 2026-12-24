"""How many models agree with a side (docs/crowd_forward_rules.md) on hand-worked cases."""
import datetime as dt

import numpy as np
import polars as pl
import pytest

from nflbet.audit import crowd as K, forward as FW
from tests.test_edge_forward import EVEN, T0, quote, table

BEFORE = T0 - dt.timedelta(hours=1)


def packed(ps, line=4.5, player="p1"):
    """One line with a chance of the over for each of len(ps) models."""
    return K.pack(pl.DataFrame({"market": "rec", "game_id": "g", "player_id": player, "line": line, "model": [f"m{i:02d}" for i in range(len(ps))], "p": ps}))


def made(q, *saved):
    return K.bets(K.with_counts(FW.offers(FW.moments(q)), list(saved)))


def test_the_count_is_the_models_above_what_the_price_needs():
    ps = [0.60] * 20 + [0.50] * 5 + [0.45] * 7                               # the over needs 0.476, the under 0.476
    o = pl.DataFrame({"market": "rec", "game_id": "g", "player_id": "p1", "line": 4.5, "side": ["over", "under"], "be": [1 / 2.10] * 2})
    assert K.likes(o, packed(ps)).select("models", "likes").rows() == [(32, 25), (32, 12)]      # 0.50 likes both sides, as each costs under 0.50
    even = o.with_columns(pl.lit(0.60).alias("be"))
    assert K.likes(even, packed(ps))["likes"].to_list() == [0, 0]              # exactly what the price needs is not above it


def test_a_model_without_a_chance_is_not_counted_and_30_are_needed():
    two = pl.concat([pl.DataFrame({"market": "rec", "game_id": "g", "player_id": p, "line": 4.5, "model": [f"m{i:02d}" for i in range(n)], "p": 0.55}) for p, n in (("p1", 35), ("p2", 30), ("p3", 29))])
    w = K.pack(two)
    assert dict(w.select("player_id", "models").rows()) == {"p1": 35, "p2": 30}
    o = pl.DataFrame({"market": "rec", "game_id": "g", "player_id": "p2", "line": 4.5, "side": ["over"], "be": [0.5]})
    assert K.likes(o, w).select("models", "likes").rows() == [(30, 30)]


def test_a_line_far_from_even_is_stored_as_one_word_and_counts_the_same():
    w = packed([0.10] * 40)
    assert w["every"][0] == "under" and w["m00"][0] is None
    o = pl.DataFrame({"market": "rec", "game_id": "g", "player_id": "p1", "line": 4.5, "side": ["over", "under"], "be": [0.4, 0.65]})
    assert K.likes(o, w).select("models", "likes").rows() == [(40, 0), (40, 40)]
    with pytest.raises(AssertionError):
        K.likes(o.with_columns(pl.lit(0.8).alias("be")), w)


def test_bands_at_their_edges():
    d = pl.DataFrame({"models": [48, 48, 48, 48, 47, 47], "likes": [32, 31, 24, 23, 32, 31]}, schema={"models": pl.UInt32, "likes": pl.UInt32})
    assert d.select(K.band().alias("b"))["b"].to_list() == ["most", "half", "half", "few", "most", "half"]      # two thirds of 47 is 31.3


GOOD = (quote("DraftKings", *EVEN), quote("FanDuel", *EVEN, 1), quote("Novig", 2.10, 1.80, 2))      # the over at 2.10 beats the other two's fair 50%


def test_the_good_list_takes_the_cheap_side_whatever_the_models_say():
    for ps, n, band in (([0.60] * 40, 40, "most"), ([0.40] * 40, 0, "few"), ([0.60] * 22 + [0.40] * 18, 22, "half")):
        g = made(table(*GOOD), (BEFORE, packed(ps))).filter(pl.col("rule") == "good")
        assert g.select("side", "venue", "models", "likes", "band").rows() == [("over", "Novig", 40, n, band)]


def test_the_any_list_takes_the_side_most_models_like_at_the_first_moment():
    a = made(table(*GOOD), (BEFORE, packed([0.40] * 30 + [0.60] * 10))).filter(pl.col("rule") == "any")
    assert a.select("side", "likes", "band", "moment").rows() == [("under", 30, "most", T0 + dt.timedelta(minutes=1))]      # two venues first share a line at minute 1
    assert a["be"][0] == pytest.approx(1 / 1.9091)


def test_only_chances_saved_before_the_moment_count():
    assert made(table(*GOOD), (T0 + dt.timedelta(hours=1), packed([0.6] * 40))).height == 0
    newer = made(table(*GOOD), (BEFORE - dt.timedelta(days=1), packed([0.6] * 40)), (BEFORE, packed([0.4] * 40))).filter(pl.col("rule") == "good")
    assert newer.select("likes", "forecast_utc").rows() == [(0, BEFORE)]


def season(rng, most, rest, n=400):
    band = rng.choice(["most", "few"], n)
    return pl.DataFrame({"rule": ["good"] * n, "season": [2027] * n, "week": rng.integers(1, 19, n), "band": band, "clv": rng.normal(np.where(band == "most", most, rest), 0.06), "profit": np.where(band == "most", 0.1, -0.1), "result": ["win"] * n})


def test_planted_signal_is_found_and_noise_is_not():
    rng, found = np.random.default_rng(5), {}
    for most in (0.0, 0.03):
        v = [K.judged(season(rng, most, 0.0)) for _ in range(200)]
        found[most] = [sum(x[t]["verdict"] == "PASS" for x in v) for t in ("T1", "T2")]
    assert min(found[0.03]) > 180 and max(found[0.0]) < 14
    both = [K.judged(season(rng, 0.03, 0.03)) for _ in range(100)]                # value everywhere: agreement adds nothing
    assert sum(x["T1"]["verdict"] == "PASS" for x in both) > 90 and sum(x["T2"]["verdict"] == "PASS" for x in both) < 12


def test_too_few_is_cannot_tell_and_a_pass_needs_money():
    rng = np.random.default_rng(1)
    d = season(rng, 0.05, 0.0)
    assert {x["verdict"] for x in K.judged(d.head(150)).values()} == {"CAN'T TELL"}
    lost = K.judged(d.with_columns(pl.lit(-0.1).alias("profit")))
    assert lost["T1"]["verdict"] == "FAIL" and lost["T2"]["verdict"] == "FAIL"

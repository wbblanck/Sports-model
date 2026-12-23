"""Known answers for Amendment 1 of the fair-price test and maker Part B."""
import datetime as dt
import json
import gzip
import math

import numpy as np
import pytest
from test_fair_price import KEY, KICK, at, dec, novig, read, store

from nflbet.fairprice import amend1 as A
from nflbet.fairprice import core as F


def test_house_cut_methods_hand_cases():
    a, b = 0.65, 0.41
    got = {m: F.devig(1 / a, 1 / b, m) for m in F.METHODS}
    assert math.isclose(got["additive"], 0.62) and math.isclose(got["shin"], 0.62, abs_tol=1e-9)
    c = (a / (1 - a)) / (got["odds_ratio"] / (1 - got["odds_ratio"]))
    q = 1 - got["odds_ratio"]
    assert math.isclose(c, (b / (1 - b)) / (q / (1 - q)), rel_tol=1e-6)             # the same odds ratio on both sides
    for m in F.METHODS:
        assert math.isclose(F.devig(2.0, 2.0, m), 0.5, abs_tol=1e-9)
        assert math.isclose(F.devig(1 / a, 1 / b, m) + F.devig(1 / b, 1 / a, m), 1, abs_tol=1e-6)
    with pytest.raises(ValueError):
        F.devig(2.0, 2.0, "guess")


def test_worst_case_is_never_above_another_method():
    s = store()
    s.add_read("dk", KEY, at(200), 50.5, 1 / .65, 1 / .41)
    s.add_read("fd", KEY, at(200), 50.5, 1 / .65, 1 / .41)
    o, u, _ = F.fair_sides(s, F.Recipe("w", method="worst"), KEY, 50.5, at(199))
    assert math.isclose(o, .65 / 1.06) and u < 1 - .62 and o + u < 1


def test_real_price_time_beats_the_download_time(tmp_path):
    (tmp_path / "data/live/parlay").mkdir(parents=True)
    row = {"bookmaker": "draftkings", "market_key": "player_receiving_yards", "home_team": "Arizona Cardinals", "away_team": "New York Jets",
           "player": "Joe Smith", "commence_time": KICK.isoformat(), "period": "FULL", "over_price": -110, "under_price": -110, "line": 50.5,
           "last_update": at(200).isoformat()}
    f = tmp_path / "data/live/parlay" / f"{at(150):%Y%m%dT%H%MZ}_w10.json.gz"
    gzip.open(f, "wt").write(json.dumps([row]))

    class Sch:
        def game_id(self, *a, **k):
            return KEY[0]
    for real, want in ((True, at(200)), (False, at(150))):
        s = store()
        with pytest.raises(FileNotFoundError):                                      # stops at the close files, which this folder lacks
            F.load_books(s, Sch(), tmp_path, real_times=real)
        assert list(s.reads["dk"][KEY]) == [want]


def test_ladder_moves_a_price_to_another_line():
    s = store()
    novig(s, at(20), .5, .5, line=70.5, avg=(.5, .5))
    novig(s, at(20), .4, .6, line=72.5, avg=(.44, .56))
    p = A.ladder_shift(s, KEY, .5, 72.5, 70.5, at(20))
    assert math.isclose(p, .56)                                                     # logit .5 + logit .5 - logit .44
    assert A.ladder_shift(s, KEY, .5, 72.5, 74.5, at(20)) is None                   # Novig has no 74.5
    novig(s, at(20), .2, .8, line=80.5, avg=(.2, .8))
    assert A.ladder_shift(s, KEY, .5, 72.5, 80.5, at(20)) is None                   # too far


def test_outside_close_leaves_out_the_venues_that_made_the_flag():
    s = store()
    read(s, "dk", at(200), .60)
    read(s, "fd", at(200), .60)
    novig(s, at(199), .55, .47)
    rows, _ = F.flags(s, F.RECIPES[0])
    read(s, "dk", at(10), .60)
    read(s, "fd", at(10), .60)
    A.add_closes(s, F.RECIPES[0], rows)
    assert rows[0]["clv_out"] is None and math.isclose(rows[0]["clv"], .60 / .55 - 1)
    read(s, "kalshi", at(12), .56)
    A.add_closes(s, F.RECIPES[0], rows)
    assert rows[0]["out_venues"] == "kalshi" and math.isclose(rows[0]["clv_out"], .56 / .55 - 1)


def test_unflagged_sides_and_matched_difference():
    mk = lambda g, v, **k: {"game_id": g, "week": 10, "market": "rec", "novig_p": .55, "clv_out": v, **k}
    d = A.matched_diff([mk("a", .03), mk("b", .05)], [mk("a", .01), mk("b", .01), mk("b", .5, week=11)])
    assert math.isclose(d["mean"], .03) and (d["n"], d["others"]) == (2, 2)
    s = store()
    read(s, "dk", at(200), .60)
    read(s, "fd", at(200), .60)
    novig(s, at(199), .55, .47)
    rows, _ = F.flags(s, F.RECIPES[0])
    rest = A.unflagged(s, F.RECIPES[0], {(r["game_id"], r["nkey"], r["market"], r["side"]) for r in rows})
    assert [r["side"] for r in rest] == ["under"]


def test_g1_hand_case():
    s = store()
    read(s, "dk", at(200), .60)
    read(s, "fd", at(200), .60)
    novig(s, at(199), .55, .47, avg=(.5, .5))
    novig(s, at(100), .55, .47, avg=(.53, .47))
    r, = A.g1_rows(s, A.matched(s, F.RECIPES[0]))
    assert math.isclose(r["gap"], .10) and math.isclose(r["novig_move"], .03) and r["fair_move"] is None


def test_g1_clean_ignores_a_one_off_novig_price():
    s = store()
    read(s, "dk", at(200), .60)
    read(s, "fd", at(200), .60)
    for t, p in ((199, .50), (195, .58), (100, .59)):                                # 50c was a blip
        novig(s, at(t), .62, .5, avg=(p, 1 - p))
    m = A.matched(s, F.RECIPES[0])
    r, = A.g1_clean_rows(s, m)
    assert math.isclose(r["gap"], .10) and math.isclose(r["clean"], .01) and math.isclose(r["same"], .09)


def test_same_round_picks_the_line_closest_to_even():
    s = store()
    for line, p in ((50.5, .52), (60.5, .30)):
        for v in ("dk", "fd"):
            read(s, v, at(60 if line < 60 else 59), p, line=line)
    s.reads["dk"][KEY] = {at(60): {**s.reads["dk"][KEY][at(60)], **s.reads["dk"][KEY][at(59)]}}
    s.reads["fd"][KEY] = {at(60): {**s.reads["fd"][KEY][at(60)], **s.reads["fd"][KEY][at(59)]}}
    s._times.clear()
    novig(s, at(57), .52, .5, avg=(.51, .49))
    novig(s, at(54), .31, .71, line=60.5, avg=(.3, .7))                              # read 3 minutes later, same round
    r, = A.g2_rows(s, A.matched(s, F.RECIPES[0]), lambda *k: 55.0)
    assert math.isclose(r["novig"], .51) and r["y"] == 1


def fake(seed, w, n_games=80, per=25):
    """Novig and a fair price that differ; the truth is a blend with weight w on the fair price."""
    rng = np.random.default_rng(seed)
    g = np.repeat(np.arange(n_games), per)
    nv = rng.uniform(.35, .65, len(g))
    lf = A.logit(nv) + rng.normal(0, .35, len(g))
    y = rng.random(len(g)) < A.expit(A.logit(nv) + w * (lf - A.logit(nv)))
    return A.expit(lf), nv, y, g


def test_weight_on_fair_price_found_and_noise_not():
    planted = A.weight_boot(*fake(1, 1.0), n=1000)
    assert planted["p"] < .01 and planted["lo"] < 1 < planted["hi"]
    ps = [A.weight_boot(*fake(10 + i, 0.0), n=400)["p"] for i in range(20)]
    assert sum(p < .05 for p in ps) <= 4


def test_slope_found_and_noise_not():
    rng = np.random.default_rng(0)
    g = np.repeat(np.arange(60), 10)
    x = rng.normal(0, .03, 600)
    y = .3 * x + rng.normal(0, .02, 600)
    r = A.slope_boot(x, y, g, n=2000)
    assert r["lo"] < .3 < r["hi"] and r["p"] < .01
    assert sum(A.slope_boot(x, rng.normal(0, .02, 600), g, n=500, seed=i)["p"] < .05 for i in range(20)) <= 4


def test_half_life_recovered():
    rng = np.random.default_rng(0)
    rows = [{"h": h, "g0": x, "g1": .8 * x * 2 ** (-h / 5)} for h, x in zip(rng.uniform(0, 24, 400), rng.normal(0, .03, 400))]
    hl, a = A.half_life(rows)
    assert math.isclose(hl, 5, rel_tol=.03) and math.isclose(a, .8, rel_tol=.02)


def test_offer_and_fill_rules():
    s = store()
    read(s, "dk", at(200), .60)
    read(s, "fd", at(200), .60)
    novig(s, at(199), .61, .43)
    b = {"key": KEY, "line": 50.5, "t": at(199), "marketId": "m", "over_id": "o", "under_id": "u", "bid_over": .57, "bid_under": .39}
    ticks = [round(x * .005, 3) for x in range(1, 200)]
    got = A.offers(s, F.RECIPES[0], [b], .02, ticks)
    assert [(o["side"], o["price"]) for o in got] == [("over", .58)]                # under would be 38c, below the best bid of 39c
    assert A.offers(s, F.RECIPES[0], [b], .05, ticks) == []
    tr = [(at(198), .58, 50), (at(197), .575, 6), (at(150), .57, 6), (at(149), .5, 99)]
    assert A.fill(tr, .58, at(199), at(0)) == at(150)
    assert A.fill(tr, .58, at(199), at(180)) is None
    assert A.fill(tr, .58, at(199), at(180), at_price=True) == at(198)
    assert A.fill(tr, .58, at(198) + dt.timedelta(0), at(151)) is None
    assert dec(.5)[0] > 1

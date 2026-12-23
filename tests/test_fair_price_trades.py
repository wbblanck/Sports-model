"""Known answers for Amendment 2: Novig's price from its public trades."""
import math

from test_fair_price import KEY, at, read, store

from nflbet.fairprice import amend1 as A
from nflbet.fairprice import core as F
from nflbet.fairprice import trades as T

CAT = {"m": (*KEY, 50.5, "o", "u")}
R1 = F.RECIPES[0]


def bets(*rows):
    return {"m": [(at(m), s, p, stake) for m, s, p, stake in rows]}


def test_price_needs_both_sides_within_15_minutes():
    rows = bets((100, "Over", .52, 9), (90, "Under", .50, 9), (70, "Under", .51, 9), (69, "Over", .53, 2))["m"]
    got = list(T.price_rows(rows, min_stake=5))
    assert [g[0] for g in got] == [at(90), at(69)]
    assert math.isclose(got[0][2], .50 + .03 * .25) and got[0][1] == T.NOT_BET and got[0][3:] == (.52, .50)
    assert got[1][1] == got[1][2] == T.NOT_BET                                   # a $2 bet, when $5 is asked for


def test_only_the_side_that_was_bet_is_flagged_and_compared():
    s = store()
    for v in ("dk", "fd"):
        read(s, v, at(95), .60)
    T.fill_store(s, CAT, bets((94, "Over", .52, 9), (93, "Under", .50, 9)))
    assert F.flags(s, R1) == ([], [])                                            # the cheap Over was bet before Novig's price was known
    assert [(r["side"], round(r["cost"], 4)) for r in A.unflagged(s, R1, set())] == [("under", .5075)]
    T.fill_store(s, CAT, bets((92, "Under", .50, 9), (91, "Over", .52, 9)))
    (r,), _ = F.flags(s, R1)
    assert r["side"] == "over" and r["flag_utc"] == at(91) and math.isclose(r["cost"], .52 + .03 * .52 * .48)


def test_g1_uses_no_trade_twice():
    s = store()
    for v in ("dk", "fd"):
        read(s, v, at(200), .60)
    T.fill_store(s, CAT, bets((199, "Under", .5, 9), (198, "Over", .5, 9), (190, "Over", .7, 9), (180, "Under", .45, 9), (179, "Over", .55, 9),
                              (100, "Under", .42, 9), (99, "Over", .58, 9)))
    r, = T.g1_rows(s, T.matched(s, R1))
    assert math.isclose(r["gap"], .10) and math.isclose(r["clean"], .58 - .55)     # the .70 Over makes a 15% wide price, which the screen drops
    assert [x[0] for x in T.thin([(at(60),), (at(50),), (at(45),), (at(31),), (at(30),)])] == [at(60), at(45), at(30)]


def test_maker_offer_would_not_have_matched_at_once():
    s = store()
    for v in ("dk", "fd"):
        read(s, v, at(200), .60)
    ticks = [round(x * .005, 3) for x in range(1, 200)]
    got = T.offers(s, R1, CAT, bets((205, "Over", .61, 9)), .02, ticks)
    assert [(o["side"], o["price"], o["outcomeId"]) for o in got] == [("over", .58, "o"), ("under", .38, "u")]
    got = T.offers(s, R1, CAT, bets((205, "Over", .57, 9), (190, "Under", .3, 9)), .02, ticks)
    assert [o["side"] for o in got] == ["under"]                                 # someone just bought Over at 57c; the later Under bet is not known yet

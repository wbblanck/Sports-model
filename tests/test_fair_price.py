"""Known answers for the fair-price test (docs/fair_price_preregistration.md)."""
import datetime as dt
import math

import numpy as np
import polars as pl

from nflbet.props import fairprice as F

UTC = dt.timezone.utc
KICK = dt.datetime(2026, 11, 15, 18, 0, tzinfo=UTC)
KEY = ("2026_10_A_B", "joe smith", "rec_yds")


def at(minutes_before: float) -> dt.datetime:
    return KICK - dt.timedelta(minutes=minutes_before)


def store(kick=KICK) -> F.Store:
    s = F.Store()
    s.kick[KEY[0]], s.week[KEY[0]] = kick, 10
    return s


def dec(p: float, hold: float = 0.04) -> tuple[float, float]:
    """Decimal prices whose proportional fair P(over) is p."""
    return 1 / (p * (1 + hold)), 1 / ((1 - p) * (1 + hold))


def read(s, venue, t, p, line=50.5, hold=0.04):
    s.add_read(venue, KEY, t, line, *dec(p, hold))


def novig(s, t, cost_o, cost_u, line=50.5, avg=None):
    s.add_novig(KEY, line, t, cost_o, cost_u, *(avg or (cost_o - 0.005, cost_u - 0.005)))


def test_devig_hand_cases():
    assert math.isclose(F.devig(2.0, 2.0), 0.5)
    o, u = dec(0.6)
    assert math.isclose(F.devig(o, u), 0.6)
    a, b = 1 / 1.25, 1 / 3.5
    p = F.devig(1.25, 3.5, "power")
    k = math.log(p) / math.log(a)
    assert math.isclose(a ** k + b ** k, 1, abs_tol=1e-9)
    assert p > F.devig(1.25, 3.5)                      # the power method gives the favourite more


def test_flag_hand_case_and_two_source_rule():
    s = store()
    read(s, "dk", at(200), 0.60)
    novig(s, at(198), 0.55, 0.47)
    assert F.flags(s, F.RECIPES[0]) == ([], [])        # one source is not a fair price
    read(s, "fd", at(199), 0.58)
    got, aside = F.flags(s, F.RECIPES[0])
    assert aside == [] and len(got) == 1
    r = got[0]
    assert (r["side"], r["venues"]) == ("over", "dk+fd")
    assert math.isclose(r["ref_p"], 0.59) and math.isclose(r["edge"], 0.59 / 0.55 - 1)


def test_stale_moved_wide_and_late_quotes_are_not_used():
    s = store()
    read(s, "dk", at(230), 0.60)                       # 32 minutes old at the book
    read(s, "fd", at(199), 0.60)
    novig(s, at(198), 0.55, 0.47)
    assert F.flags(s, F.RECIPES[0])[0] == []
    read(s, "dk", at(210), 0.60)                       # in the window, then DraftKings moves the line
    read(s, "dk", at(199), 0.55, line=53.5)
    assert F.flags(s, F.RECIPES[0])[0] == []
    s = store()
    read(s, "dk", at(199), 0.60, hold=0.11)            # house cut too wide
    read(s, "fd", at(199), 0.60)
    novig(s, at(198), 0.55, 0.47)
    assert F.flags(s, F.RECIPES[0])[0] == []
    s = store()
    read(s, "dk", at(197), 0.60)                       # read after the Novig book
    read(s, "fd", at(197), 0.60)
    novig(s, at(198), 0.55, 0.47)
    assert F.flags(s, F.RECIPES[0])[0] == []


def test_once_per_side_and_over_the_cap_is_set_aside_for_good():
    s = store()
    for t in (200, 100):
        read(s, "dk", at(t), 0.60)
        read(s, "fd", at(t), 0.60)
    novig(s, at(199), 0.55, 0.47)
    novig(s, at(99), 0.50, 0.52)
    got, _ = F.flags(s, F.RECIPES[0])
    assert len(got) == 1 and got[0]["flag_utc"] == at(199)
    s = store()
    for t in (200, 100):
        read(s, "dk", at(t), 0.60)
        read(s, "fd", at(t), 0.60)
    novig(s, at(199), 0.50, 0.52)                      # 20%
    novig(s, at(99), 0.56, 0.46)                       # 7%
    got, aside = F.flags(s, F.RECIPES[0])
    assert got == [] and len(aside) == 1


def flagged_store(close_dk=0.62, close_fd=0.62, close_minutes=25, close_line=50.5, nov_close=(0.57, 0.45)):
    s = store()
    read(s, "dk", at(200), 0.60)
    read(s, "fd", at(200), 0.60)
    novig(s, at(199), 0.55, 0.47, avg=(0.545, 0.465))
    read(s, "dk", at(close_minutes), close_dk, line=close_line)
    read(s, "fd", at(close_minutes), close_fd, line=close_line)
    novig(s, at(24), *nov_close, avg=nov_close)
    return s


def one(s):
    return F.add_closes(s, F.RECIPES[0], F.flags(s, F.RECIPES[0])[0])[0]


def test_close_clv_and_who_moved():
    r = one(flagged_store())
    assert math.isclose(r["clv"], 0.62 / 0.55 - 1)
    nov0, nov1 = 0.545 / 1.01, 0.57 / 1.02
    assert math.isclose(r["ref_move"], 0.60 - 0.62)          # the books moved away from Novig
    assert math.isclose(r["novig_move"], nov1 - nov0)        # Novig moved toward them
    assert math.isclose(r["t2"], (nov1 - nov0) + 0.02)


def test_no_close_when_old_or_line_moved():
    assert one(flagged_store(close_minutes=31))["clv"] is None
    r = one(flagged_store(close_line=54.5))
    assert r["clv"] is None and r["line_move"] == "for the side"
    r = one(flagged_store(close_line=44.5))
    assert r["line_move"] == "against the side"


def test_week_boot_finds_a_planted_signal_and_not_noise():
    rng = np.random.default_rng(1)
    weeks = np.repeat(np.arange(10), 30)
    hit = F.week_boot(rng.normal(0.02, 0.04, 300), weeks)
    null = F.week_boot(rng.normal(0.0, 0.04, 300), weeks)
    assert hit["p"] < 0.001 and hit["lo"] > 0
    assert null["lo"] < 0 < null["hi"]
    # one-sided false positives near 5% over many pure-noise samples (10 week blocks runs a little high)
    ps = [F.week_boot(rng.normal(0, 0.04, 300), weeks, n=500, seed=i)["p"] for i in range(400)]
    assert 0.02 < np.mean(np.array(ps) <= 0.05) < 0.12


def test_diff_boot_and_holm():
    rng = np.random.default_rng(2)
    weeks = np.repeat(np.arange(10), 40)
    liked = np.tile([True, False], 200)
    v = rng.normal(0, 0.04, 400) + 0.03 * liked
    d = F.diff_boot(v, weeks, liked)
    assert d["p"] < 0.001 and d["liked"] == 200
    assert F.diff_boot(v, weeks, [True] * 400) is None
    assert F.holm({"a": 0.01, "b": 0.04, "c": 0.03}) == {"a": True, "c": False, "b": False}
    assert F.holm({"a": 0.001, "b": 0.02, "c": 0.024}) == {"a": True, "b": True, "c": True}


def test_main_line_and_schedule():
    assert math.isclose(F.main_line([(-4.5, 0.40), (-3.5, 0.45), (-2.5, 0.55)]), -3.0)
    assert F.main_line([(1.0, 0.6), (2.0, 0.7)]) is None
    sch = F.Schedule(pl.DataFrame({"game_id": ["2026_10_A_B"], "week": [10], "gameday": ["2026-11-15"],
                                   "gametime": ["13:00"], "home_team": ["B"], "away_team": ["A"]}), (10, 15))
    assert sch.kick["2026_10_A_B"] == KICK
    assert sch.game_id("A|B", at(-5)) == "2026_10_A_B"
    assert sch.game_id("A|B", KICK + dt.timedelta(days=5)) is None


def test_implied_points_from_game_line_bids():
    sch = F.Schedule(pl.DataFrame({"game_id": ["g"], "week": [10], "gameday": ["2026-11-15"], "gametime": ["13:00"],
                                   "home_team": ["DAL"], "away_team": ["JAX"]}), (10, 15))
    start = int(KICK.timestamp() * 1000)

    def market(kind, desc, strike, names, bids):
        return {"marketType": kind, "status": "OPEN", "eventId": "e", "startsTs": start, "description": desc,
                "strike": strike, "outcomes": [{"name": n, "bid": {"price": str(b)}} for n, b in zip(names, bids)]}

    snap = {"events": [{"eventId": "e", "description": "Jacksonville Jaguars @ Dallas Cowboys"}],
            "markets": [market("SPREAD", "DAL -3.5", -3.5, ("DAL -3.5", "JAX +3.5"), (0.44, 0.54)),
                        market("SPREAD", "DAL -2.5", -2.5, ("DAL -2.5", "JAX +2.5"), (0.54, 0.44)),
                        market("TOTAL", "t44.5", 44.5, ("Over 44.5", "Under 44.5"), (0.49, 0.49)),
                        market("TOTAL", "t43.5", 43.5, ("Over 43.5", "Under 43.5"), (0.54, 0.44)),
                        market("TOTAL", "t60.5", 60.5, ("Over 60.5", "Under 60.5"), (0.01, 0.03))]}   # too wide
    pts = F.implied_points(snap, sch)["g"]
    assert math.isclose(pts["DAL"], 44.5 / 2 + 1.5) and math.isclose(pts["JAX"], 44.5 / 2 - 1.5)


def test_planted_fair_price_is_recovered_end_to_end():
    """Novig stays put while the books carry the truth: CLV and T2 come out positive; with Novig right, T2 is negative."""
    def run(novig_right: bool) -> tuple[float, float]:
        s = F.Store()
        clv, t2 = [], []
        for i in range(40):
            gid = f"g{i}"
            s.kick[gid], s.week[gid] = KICK, 10 + i % 4
            key = (gid, "p", "rec")
            for v in ("dk", "fd"):
                s.add_read(v, key, at(200), 4.5, *dec(0.60))
                s.add_read(v, key, at(25), 4.5, *dec(0.52 if novig_right else 0.60))
            s.add_novig(key, 4.5, at(199), 0.53, 0.49, 0.525, 0.485)
            later = (0.525, 0.485) if novig_right else (0.605, 0.405)
            s.add_novig(key, 4.5, at(24), later[0] + 0.005, later[1] + 0.005, *later)
        rows = F.add_closes(s, F.RECIPES[0], F.flags(s, F.RECIPES[0])[0])
        clv = [r["clv"] for r in rows]
        t2 = [r["t2"] for r in rows]
        assert len(rows) == 40
        return float(np.mean(clv)), float(np.mean(t2))

    clv, t2 = run(novig_right=False)
    assert clv > 0.1 and t2 > 0.05
    clv, t2 = run(novig_right=True)
    assert clv < 0 and t2 < -0.05

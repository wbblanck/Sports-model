"""Known-answer checks for the rule extensions (docs/gamesim_rules_preregistration.md)."""
import json

import numpy as np

from nflbet import config
from nflbet.gamesim import engine as E, rules as RU

BT = config.ROOT / "data" / "backtests"
TB = E.Tables(json.loads((BT / "gamesim_league.json").read_text()))
EXT = RU.Ext(json.loads((BT / "gamesim_rules_2025_26.json").read_text()))
KS = np.full(200, 75.0)


def sim(N, season, ext=None, seed=1):
    z = {f: np.zeros((N, 2)) for f in E.FACTORS}
    st = {}
    h, a = E.simulate(TB, z, z, ([KS], np.zeros(N, int)), np.full(N, 0.94), np.full(N, season), 0.0, seed=seed, stats=st, ext=ext)
    return h, a, st


def ot_margins(season, N=40000):
    h, a, st = sim(N, season, EXT)
    m = np.abs(h - a)[st["ot"]]
    return m[m > 0]


def test_ext_off_is_unchanged_engine_and_reproducible():
    a, b = sim(300, 2024), sim(300, 2024)
    assert np.array_equal(a[0], b[0]) and np.array_equal(a[1], b[1])
    c, d = sim(300, 2024, EXT, seed=4), sim(300, 2024, EXT, seed=4)
    assert np.array_equal(c[0], d[0]) and np.array_equal(c[1], d[1])


def test_no_try_after_game_ending_overtime_touchdown_2022_rules():
    m = ot_margins(2023)
    assert len(m) > 500
    assert not np.isin(m, [1, 7, 8]).any()          # sudden-death touchdown is 6, field goals 3, safeties 2


def test_overtime_2025_rule_allows_try_after_first_possession_touchdown():
    m = ot_margins(2025)
    assert np.isin(m, [7, 8]).mean() > 0.02


def test_kneel_rule_hand_cases():
    assert RU.kneel_ok(60, 1, 0)                    # leading, 1:00, 1st down, defense out of timeouts: kneel
    assert RU.kneel_ok(120, 1, 0)                   # same as the old 2:00 rule when no timeouts
    assert not RU.kneel_ok(120, 1, 3)               # defense with 3 timeouts at 2:00: cannot kneel it out
    assert not RU.kneel_ok(125, 1, 0)


def test_timeouts_stay_between_zero_and_three_and_are_used():
    _, _, st = sim(5000, 2024, EXT)
    assert st["ext"]["tos_min"] >= 0 and st["ext"]["tos_max"] <= 3
    assert 3 < st["ext"]["to"] < 11                  # real games average 7.4 timeouts


def test_no_onside_when_kicker_leads_or_outside_fourth_quarter():
    assert (EXT.ons_p[0] == 0).all()                 # kicking team not trailing
    assert (EXT.ons_p[:, 4] == 0).all()              # not the fourth quarter
    assert RU.b_mb(np.array([-5, 0, 1, 8, 9, 16, 17])).tolist() == [0, 0, 1, 1, 2, 2, 3]

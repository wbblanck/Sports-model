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


def test_diagnostic_counters_do_not_change_results_and_add_up():
    """docs/gamesim_td_diagnosis_preregistration.md: counters only observe; possessions equal the starts counted by type;
    touchdowns equal the sum of their sources."""
    N = 3000
    z = {f: np.zeros((N, 2)) for f in E.FACTORS}
    args = (TB, z, z, ([KS], np.zeros(N, int)), np.full(N, 0.94), np.full(N, 2024), 0.0)
    h0, a0 = E.simulate(*args, seed=3, ext=EXT)
    st = {}
    h1, a1 = E.simulate(*args, seed=3, ext=EXT, stats=st)
    assert np.array_equal(h0, h1) and np.array_equal(a0, a1)
    d = st["dg"]
    starts = sum(d[k] for k in d if k.startswith("start_") and k.endswith("_n"))
    assert abs(st["poss"] - d["td_kr"] - starts) < 1e-9
    src = d["td_scr"] + d["td_int"] + d["td_fum"] + d["td_kr"] + d["td_pr"]
    assert abs(st["td"] - src) < 1e-9
    g = d["g13_n"] + d["g46_n"] + d["g710_n"]
    assert g > 0 and d["g13_td"] <= d["g13_n"] and d["d4_go"] + d["d4_punt"] + d["d4_fg"] <= d["d4_n"] + 1e-9


def test_localization_counters_add_up():
    """docs/gamesim_td_localize_preregistration.md: binned counters sum to their totals; drawn touchdowns minus fumble-cancelled ones
    equal scrimmage touchdowns; counters do not change results."""
    N = 3000
    z = {f: np.zeros((N, 2)) for f in E.FACTORS}
    args = (TB, z, z, ([KS], np.zeros(N, int)), np.full(N, 0.94), np.full(N, 2024), 0.0)
    h0, a0 = E.simulate(*args, seed=5, ext=EXT)
    st = {}
    h1, a1 = E.simulate(*args, seed=5, ext=EXT, stats=st)
    assert np.array_equal(h0, h1) and np.array_equal(a0, a1)
    d, b = st["dg"], st["dgb"]
    assert abs(b["td"].sum() + d.get("td_out", 0.0) - d["td_scr"]) < 1e-9
    assert abs(d["td_drawn"] - d["td_fum_cancel"] - d["td_scr"]) < 1e-9 and d["td_fum_cancel"] >= 0
    assert abs(b["dn_n"].sum() - b["n"][:5].sum()) < 1e-9 and (b["dn_run"] <= b["dn_n"]).all()
    assert (b["run"] <= b["n"]).all() and (b["g40"] <= b["g20"]).all() and (b["td"] <= b["n"]).all()


def test_zone_counters_add_up_and_kickoff_at_the_six():
    """docs/gamesim_in10_preregistration.md: counters only observe; entries sum over entry bins; outcomes do not exceed entries; zone snaps equal
    the step-A bins for yards 1-10; with every kickoff at the 6 the first drive of each half enters in the 4-6 bin."""
    N = 3000
    z = {f: np.zeros((N, 2)) for f in E.FACTORS}
    args = (TB, z, z, ([np.full(200, 6.0)], np.zeros(N, int)), np.full(N, 0.94), np.full(N, 2024), 0.0)
    h0, a0 = E.simulate(*args, seed=8, ext=EXT)
    st = {}
    h1, a1 = E.simulate(*args, seed=8, ext=EXT, stats=st)
    assert np.array_equal(h0, h1) and np.array_equal(a0, a1)
    d, b = st["dg"], st["dgb"]
    assert abs(d["z_entries"] - d["z_e0"] - d["z_e1"] - d["z_e2"]) < 1e-9
    assert d["z_e1"] >= 2.0 - 1e-9                              # at least the opening drive of each half starts at the 6
    assert abs(d["z_snaps"] - b["n"][:5].sum()) < 1e-9          # same snaps as the step-A bins 1, 2, 3, 4-5, 6-10
    assert abs(d["z_snaps"] - d["z_s0"] - d["z_s1"] - d["z_s2"]) < 1e-9
    outcomes = d["z_td"] + d["z_fg"] + d["z_fgmiss"] + d["z_toi"] + d.get("z_tof", 0.0) + d.get("z_downs", 0.0)
    assert outcomes <= d["z_entries"] + 1e-9 and d["z_states"] >= d["z_snaps"] + d["z_fgtry"] + d["z_pen"] - 1e-9


def test_progress_counters_nest_and_match_zone_entries():
    """docs/gamesim_progress_preregistration.md: reaching counts are nested, R_10 equals the zone entries, R_100 <= possessions + 1 (the opening drive), kickoffs at the 6 give R_10 >= 2."""
    N = 3000
    z = {f: np.zeros((N, 2)) for f in E.FACTORS}
    for kick, season in ((np.full(200, 6.0), 2024), (KS, 2025)):
        args = (TB, z, z, ([kick], np.zeros(N, int)), np.full(N, 0.94), np.full(N, season), 0.0)
        h0, a0 = E.simulate(*args, seed=11, ext=EXT)
        st = {}
        h1, a1 = E.simulate(*args, seed=11, ext=EXT, stats=st)
        assert np.array_equal(h0, h1) and np.array_equal(a0, a1)
        d = st["dg"]
        r = [d[f"p_r{L}"] for L in range(100, 0, -10)]
        assert all(r[i] >= r[i + 1] - 1e-9 for i in range(len(r) - 1))
        assert abs(r[-1] - d["z_entries"]) < 1e-9 and r[0] <= st["poss"] + 1.0 + 1e-9      # the opening drive of each game starts without a kickoff() call, so `poss` omits it
    assert r[-1] > 0
    z6 = np.full(200, 6.0)
    st = {}
    E.simulate(TB, z, z, ([z6], np.zeros(N, int)), np.full(N, 0.94), np.full(N, 2024), 0.0, seed=2, stats=st, ext=EXT)
    assert st["dg"]["p_r10"] >= 2.0 - 1e-9

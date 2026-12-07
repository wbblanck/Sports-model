"""Known-answer checks for docs/gamesim_fix_preregistration.md (run before any fix table is fitted on real data)."""
import copy
import json

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import engine as E, fix as FX, league as L, rules as RU

BT = config.ROOT / "data" / "backtests"
T0 = json.loads((BT / "gamesim_league_2025_26_full.json").read_text())
R0 = json.loads((BT / "gamesim_rules_2025_26_full.json").read_text())
KS = np.full(200, 75.0)


def sim(T, fix, N=2000, seed=1, rules=None, kick=KS):
    tb = E.Tables(T)
    ext = RU.Ext(rules or R0, fix=fix)
    z = {f: np.zeros((N, 2)) for f in E.FACTORS}
    st = {}
    h, a = E.simulate(tb, z, z, ([kick], np.zeros(N, int)), np.full(N, 0.94), np.full(N, 2025), 0.0, seed=seed, stats=st, ext=ext)
    return h, a, st


def fixtab(far_td=True, pshift=0.0):
    pool = [[L.TD_CODE] if far_td else [3.0]] * FX.NFAR
    return {"far": {"comp": pool, "scr": pool, "run": pool}, "pshift": np.full((3, 10), pshift).tolist()}


def test_solve_shift_reproduces_observed_rate():
    rng = np.random.default_rng(1)
    p = rng.uniform(0.2, 0.8, 500)
    y = (rng.random(500) < 0.3).astype(float)
    s = FX.solve_shift(p, y)
    lg = np.log(p / (1 - p))
    assert abs(np.mean(1 / (1 + np.exp(-(lg + s)))) - y.mean()) < 1e-6
    assert abs(FX.solve_shift(np.full(50, 0.5), np.full(50, 0.5))) < 1e-6      # already right: no shift


def test_far_bins_and_pool_coding_hand_case():
    assert FX.far_bin([21, 30, 31, 85, 91, 99]).tolist() == [0, 0, 1, 6, 7, 7]
    rows = [dict(yardline_100=85.0, yards_gained=85.0, touchdown=1.0, td_team="KC", posteam="KC", sack=0.0, qb_scramble=0.0, interception=0.0, complete_pass=1.0),
            dict(yardline_100=84.0, yards_gained=12.0, touchdown=0.0, td_team=None, posteam="KC", sack=0.0, qb_scramble=0.0, interception=0.0, complete_pass=1.0),
            dict(yardline_100=15.0, yards_gained=9.0, touchdown=0.0, td_team=None, posteam="KC", sack=0.0, qb_scramble=0.0, interception=0.0, complete_pass=1.0),
            dict(yardline_100=60.0, yards_gained=0.0, touchdown=0.0, td_team=None, posteam="KC", sack=0.0, qb_scramble=0.0, interception=0.0, complete_pass=0.0)]
    db = pl.DataFrame(rows, schema_overrides={"td_team": pl.Utf8})
    run = pl.DataFrame({"yardline_100": [92.0, 40.0], "yards_gained": [4.0, 3.0], "touchdown": [0.0, 0.0], "td_team": [None, None],
                        "posteam": ["KC", "KC"]}, schema_overrides={"td_team": pl.Utf8})
    out = FX.far_pools(db, run)
    assert sorted(out["comp"][6]) == [12.0, L.TD_CODE]           # both snaps at 84-85 land in the 81-90 bin; the 15-yard-line play is not far
    assert out["comp"][7] == [] and out["run"][7] == [4.0] and out["run"][1] == [3.0]
    assert sum(len(x) for x in out["comp"]) == 2                 # the incompletion at 60 is not a completion


def test_far_pools_all_touchdown_scores_every_far_snap_and_switch_off_does_not():
    on = sim(T0, FX.Fix(fixtab(), far=True, pshift=False, fumble=False))
    off = sim(T0, FX.Fix(fixtab(), far=False, pshift=False, fumble=False))
    assert on[2]["td"] > 15 and off[2]["td"] < 7        # kickoffs start at the 75: the first snap of a drive scores when far pools are all TDs


def test_fumble_switch_keeps_drawn_touchdowns():
    T = copy.deepcopy(T0)
    T["fumble_comp"] = T["fumble_sack"] = T["fumble_run"] = 1.0       # every snap draws a fumble
    T["fumble_td"] = 0.0                                              # and none is returned for a touchdown
    kept = sim(T, FX.Fix(fixtab(), far=True, pshift=False, fumble=True))
    cancelled = sim(T, FX.Fix(fixtab(), far=True, pshift=False, fumble=False))
    assert kept[2]["td"] > 15 and cancelled[2]["td"] < 1


def test_pshift_extremes_set_run_share_inside_the_10():
    low = sim(T0, FX.Fix(fixtab(far_td=False, pshift=-12.0), far=False, pshift=True, fumble=False), N=4000, kick=np.full(200, 6.0))
    high = sim(T0, FX.Fix(fixtab(far_td=False, pshift=+12.0), far=False, pshift=True, fumble=False), N=4000, kick=np.full(200, 6.0))
    bl, bh = low[2]["dgb"], high[2]["dgb"]
    rl = bl["run"][:5].sum() / bl["n"][:5].sum()
    rh = bh["run"][:5].sum() / bh["n"][:5].sum()
    assert rl > 0.95 and rh < 0.20          # scrambles count as runs, so the all-pass case is not exactly zero


def test_all_switches_off_equals_no_fix_and_fix_none_is_the_old_engine():
    a = sim(T0, None, N=600, seed=7)
    b = sim(T0, FX.Fix(fixtab(), far=False, pshift=False, fumble=False), N=600, seed=7)
    assert np.array_equal(a[0], b[0]) and np.array_equal(a[1], b[1])

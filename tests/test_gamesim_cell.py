import numpy as np
import polars as pl

from nflbet.gamesim import cell as CE, engine as E, fix as FX, rules as RU
import json
from nflbet import config

BT = config.ROOT / "data" / "backtests"


def test_cell_assignment_hand_cases():
    # 3rd and 6 at the 45 -> down 3 (idx 2), togo 4-7 (1), band 31-60 (2): 2*12 + 1*4 + 2
    assert FX.cell_flat(3, 6, 45)[()] == 2 * 12 + 1 * 4 + 2
    assert FX.cell_flat(1, 10, 99)[()] == 0 * 12 + 2 * 4 + 3         # 1st and 10 at own 1
    assert FX.cell_flat(4, 1, 1)[()] == 3 * 12 + 0 * 4 + 0           # 4th and goal-ish at the 1
    assert FX.cell_flat(2, 3, 10)[()] == 1 * 12 + 0 * 4 + 0          # boundaries: togo 3 in the first bucket, yard 10 in the first band
    assert FX.cell_flat(2, 7, 30)[()] == 1 * 12 + 1 * 4 + 1          # togo 7 in the 4-7 bucket, yard 30 in the 11-30 band
    assert FX.cell_flat(2, 8, 31)[()] == 1 * 12 + 2 * 4 + 2
    c = FX.cell_flat(np.arange(1, 5).repeat(99), np.tile(np.arange(1, 100), 4).clip(1, 20), np.tile(np.arange(1, 100), 4))
    assert c.min() == 0 and c.max() == FX.NCELL - 1


def _sim(fix, N=20000, seed=5):
    tb = E.Tables(json.loads((BT / "gamesim_league_2025_26_full.json").read_text()))
    F = json.loads((BT / "gamesim_fix_2025_26.json").read_text())
    rules = json.loads((BT / "gamesim_rules_2025_26_fix.json").read_text())
    z = {f: np.zeros((N, 2)) for f in E.FACTORS}
    st = {}
    h, a = E.simulate(tb, z, z, ([np.array([25.0, 30.0, 35.0])], np.zeros(N, int)), np.full(N, 0.94), np.full(N, 2025), 0.0, seed=seed, stats=st,
                      ext=RU.Ext(rules, fix=fix(F)))
    return h, a, st


def test_multiplier_of_one_and_none_leave_the_engine_unchanged():
    h0, a0, _ = _sim(lambda F: FX.Fix(F, far=True, pshift=False, fumble=False))
    h1, a1, _ = _sim(lambda F: FX.Fix(F, far=True, pshift=False, fumble=False, cell=np.ones(FX.NCELL)))
    assert np.array_equal(h0, h1) and np.array_equal(a0, a1)


def test_planted_cell_is_recovered_and_identical_tables_leave_multipliers_alone():
    plant = np.ones(FX.NCELL)
    k = int(FX.cell_flat(1, 10, 45))                       # 1st and 10 in the 31-60 band: a busy cell
    plant[k] = 1.15
    mk = lambda cell: (lambda F: FX.Fix(F, far=True, pshift=False, fumble=False, cell=cell))  # noqa: E731
    _, _, st_real = _sim(mk(plant), N=30000, seed=11)           # the "real" world has the planted scale
    _, _, st0 = _sim(mk(np.ones(FX.NCELL)), N=30000, seed=12)
    ym_real, nr = CE.engine_means(st_real)
    ym0, n0 = CE.engine_means(st0)
    real = {"n": (nr * 30000).tolist(), "y": (ym_real * nr * 30000).tolist(), "fd": [0.0] * FX.NCELL}
    # identical tables: engine fitted against itself stays within 0.02 of 1 (cells with enough snaps)
    tgt_same, ok_same = CE.targets({"n": (n0 * 30000).tolist(), "y": (ym0 * n0 * 30000).tolist(), "fd": [0.0] * FX.NCELL}, ym0)
    assert np.allclose(CE.update(np.ones(FX.NCELL), ym0, tgt_same, ok_same), 1.0, atol=1e-9)
    # planted: the planted cell's multiplier moves up toward 1.15 (shrinkage w < 1 keeps it below that), other busy cells stay near 1
    tgt, ok = CE.targets(real, ym0)
    m = CE.update(np.ones(FX.NCELL), ym0, tgt, ok)
    assert 1.05 < m[k] <= 1.16, m[k]
    busy = ok & (n0 > np.median(n0[ok]))
    busy[k] = False
    assert np.abs(m[busy] - 1.0).max() < 0.06

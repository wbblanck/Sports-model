"""Feasibility check: can the engine start from a mid-game state? (docs/gamesim_state_preregistration.md, Step 0)
Hand cases on synthetic states, zero team factors, no play-by-play outcomes read. Needs the `start` switch in
engine.simulate (now part of the engine; first written as scripts/gamesim_state_start.patch).
Usage: PYTHONPATH=src python scripts/gamesim_state_feasibility.py"""
import json
import numpy as np
from nflbet import config
from nflbet.gamesim import engine as E, fix as FX, rules as RU

BT = config.ROOT / "data" / "backtests"
N = 20000
tb = E.Tables(json.loads((BT / "gamesim_league.json").read_text()))
rules = json.loads((BT / "gamesim_rules_2025_26_fix.json").read_text())
ext = RU.Ext(rules, fix=FX.Fix(json.loads((BT / "gamesim_fix_2025_26.json").read_text()), far=True, pshift=False, fumble=False))
zero = {f: np.zeros((N, 2)) for f in E.FACTORS}
kick = ([np.array([75.0])], np.zeros(N, int))
xp = np.full(N, 0.94)
season = np.full(N, 2025)


def run(start=None, ext_=None, stats=None, seed=1):
    h, a = E.simulate(tb, zero, zero, kick, xp, season, 0.0, seed=seed, ext=ext_, start=start, stats=stats)
    return h, a


def st(score_h, score_a, sec, pos, yl, down, togo, half2=True, tos=(3, 3), rc=False):
    f = lambda v: np.full(N, v)  # noqa: E731
    return dict(score=np.c_[f(score_h), f(score_a)].astype(float), sec=f(float(sec)), pos=f(pos), recv1=f(0), half2=f(half2),
                yl=f(float(yl)), down=f(down), togo=f(float(togo)), tos=np.c_[f(tos[0]), f(tos[1])].astype(int), rc=f(rc))


out = {}
# A: one second left, home leads by 3, away has the ball 1st and 10 on its own 25 -> margin stays +3 unless one snap scores
h, a = run(st(20, 17, 1, 1, 75, 1, 10))
out["A_one_second_margin_stays_3"] = float(np.mean(h - a == 3))
# B: home +7 with 110 s left, home ball 1st and 10 at its own 25, away has 3 timeouts; ext on vs off; and ext with away timeouts 0
for name, e, t in (("B_no_ext_to3", None, (3, 3)), ("B_ext_to3", ext, (3, 3)), ("B_ext_to0", ext, (3, 0))):
    s = {}
    h, a = run(st(27, 20, 110, 0, 75, 1, 10, tos=t), e, stats=s)
    out[name] = {"margin_stays_7": float(np.mean(h - a == 7)), "kneels_per_game": float(s["ext"]["kneel"]) if e is not None else None}
# C: second-half-start state (1800 s, half2 set, tied, home ball at 25) vs the default full game: mean combined points
h, a = run(st(0, 0, 1800, 0, 75, 1, 10), ext)
out["C_points_from_1800s_state"] = float(np.mean(h + a))
h, a = run(None, ext)
out["C_points_default_full_game"] = float(np.mean(h + a))
# D: the input state is not changed by the switch: start=None equals the old call
h1, a1 = run(None, None, seed=5)
h2, a2 = E.simulate(tb, zero, zero, kick, xp, season, 0.0, seed=5)
out["D_start_none_identical"] = bool(np.array_equal(h1, h2) and np.array_equal(a1, a2))
# E (amendment 1): clock-running flag. Home trails by 3 with 35 s left, 2nd and 10 at the away 40, home has 0 timeouts left
for nm, flag in (("E_rc_false", False), ("E_rc_true", True)):
    s = {}
    run(st(17, 20, 35, 0, 40, 2, 10, tos=(0, 3), rc=flag), ext, stats=s)
    out[nm + "_spikes_per_game"] = float(s["ext"]["spike"])
print(json.dumps(out, indent=1))

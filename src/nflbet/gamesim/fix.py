"""Fixes for the touchdown shortfall (docs/gamesim_fix_preregistration.md). Three independent switches, applied only when an Ext carries a Fix:

far      yard pools for snaps 21-99 yards from the goal come from plays in the snap's own 10-yard bin (21-30 ... 91-99), touchdowns coded as
         TD_CODE and other gains kept below the goal line, instead of one pool built at the 50 or deeper.
pshift   the pass / run field-position shift inside the 10 is fitted per exact yard line (1-10) as a residual: the log-odds shift that makes the
         pass-rate table reproduce the observed pass rate on the fit plays, shrunk by n / (n + PRIOR).
fumble   a drawn touchdown is not cancelled by the independent fumble draw (touchdown plays in the pools never contain a lost fumble).
"""
from __future__ import annotations

import numpy as np
import polars as pl

from . import league as L

NFAR = 8                    # bins 21-30, 31-40, ..., 91-99
PRIOR = 20.0                # pseudo-plays shrinking the exact-yard-line shift toward 0


NCELL = 48          # down 1-4 x yards to go (<=3, 4-7, 8+) x yards from goal (1-10, 11-30, 31-60, 61-99)


def cell_flat(down, togo, yl):
    """Snap situation -> cell 0..47 (down-major). Same definition for the engine's pre-snap state and for real play-by-play."""
    d = np.clip(np.asarray(down).astype(int), 1, 4) - 1
    tg = np.searchsorted(np.array([3.0, 7.0]), np.asarray(togo, float), side="left")
    band = np.searchsorted(np.array([10.0, 30.0, 60.0]), np.asarray(yl, float), side="left")
    return d * 12 + tg * 4 + band


def far_bin(yl):
    return np.clip((np.asarray(yl).astype(int) - 21) // 10, 0, NFAR - 1)


def solve_shift(p: np.ndarray, y: np.ndarray) -> float:
    """Log-odds shift s with mean(sigmoid(logit(p) + s)) equal to mean(y) (bisection)."""
    lo, hi = -8.0, 8.0
    lg = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
    t = float(np.mean(y))
    for _ in range(60):
        mid = (lo + hi) / 2
        if np.mean(1 / (1 + np.exp(-(lg + mid)))) < t:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def far_pools(db: pl.DataFrame, run: pl.DataFrame):
    """Per-kind lists of NFAR pools: gains from snaps 21-99 yards out, in the snap's own 10-yard bin, offensive touchdown = TD_CODE."""
    def code(x):
        y = x["yards_gained"].fill_null(0).to_numpy().astype(float)
        td = ((x["touchdown"].fill_null(0) == 1) & (x["td_team"] == x["posteam"])).to_numpy()
        return np.where(td, L.TD_CODE, y)

    out = {}
    sack = db["sack"].fill_null(0).to_numpy() == 1
    scr = (db["qb_scramble"].fill_null(0).to_numpy() == 1) & ~sack
    intc = (db["interception"].fill_null(0).to_numpy() == 1) & ~sack & ~scr
    comp = (db["complete_pass"].fill_null(0).to_numpy() == 1) & ~sack & ~scr & ~intc
    for kind, x, m in (("comp", db, comp), ("scr", db, scr), ("run", run, np.ones(run.height, bool))):
        yl = x["yardline_100"].to_numpy().astype(float)
        far = (yl >= 21) & (yl < 100) & m
        g, b = code(x), far_bin(yl)
        out[kind] = [g[far & (b == k)].tolist() for k in range(NFAR)]
    return out


def residual_shift(sn: pl.DataFrame, pass_prob: np.ndarray) -> list:
    """(3 downs, 10 yard lines) log-odds shift on top of the pass-probability table, per exact yard line 1-10."""
    d = sn.filter(pl.col("down") <= 3, pl.col("yardline_100") <= 10)
    dn = d["down"].to_numpy().astype(int) - 1
    tg, sd = L.b_togo(d["ydstogo"].to_numpy()), L.b_sdiff(d["score_differential"].to_numpy())
    tm = L.b_time(d["game_seconds_remaining"].to_numpy(), d["half_seconds_remaining"].to_numpy(), d["qtr"].to_numpy())
    p = np.asarray(pass_prob)[dn, tg, sd, tm]
    y = d["is_db"].to_numpy().astype(float)
    yl = d["yardline_100"].to_numpy().astype(int)
    sh = np.zeros((3, 10))
    for a in range(3):
        for k in range(10):
            m = (dn == a) & (yl == k + 1)
            if m.sum() > 0:
                sh[a, k] = solve_shift(p[m], y[m]) * m.sum() / (m.sum() + PRIOR)
    return sh.tolist()


def fit(pbp: pl.DataFrame, T: dict) -> dict:
    """Fix tables from the fit plays; `T` is the full league table dict (its pass_prob is the table the shift sits on)."""
    sn = L.scrimmage(pbp).filter(~pl.col("is_pen"))
    db = sn.filter(pl.col("is_db"))
    run = sn.filter(pl.col("is_run"))
    F = {"far": far_pools(db, run), "pshift": residual_shift(sn, np.array(T["pass_prob"]))}
    return F


class Fix:
    """Engine view of the fix tables. Each switch is independent; a switch off leaves the engine's own behavior."""

    def __init__(self, F: dict, far=True, pshift=True, fumble=True, cell=None):
        self.far, self.pshift_on, self.fumble = bool(far), bool(pshift), bool(fumble)
        # cell calibration (docs/gamesim_bundle_preregistration.md): (NCELL,) yard-scale multipliers by snap situation, None = off
        self.cell = None if cell is None else np.asarray(cell, float)
        self.comp_far = [np.array(x, float) for x in F["far"]["comp"]]
        self.scr_far = [np.array(x, float) for x in F["far"]["scr"]]
        self.run_far = [np.array(x, float) for x in F["far"]["run"]]
        self.pshift = np.array(F["pshift"])

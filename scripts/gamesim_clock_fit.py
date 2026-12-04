"""Calibrate the single clock multiplier of the rule-extended engine (docs/gamesim_clock_preregistration.md): bisection so that
simulated snaps per game equal the real games-weighted mean of 2025 + 2026 weeks 1-12. Writes `clock_mult` into
data/backtests/gamesim_rules_2025_26.json.

Usage: python scripts/gamesim_clock_fit.py <cache dir> [league json name] [rules json name]"""
from __future__ import annotations

import json
import sys

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import engine as E, league as L, rules as RU, run as R

sys.path.insert(0, str(config.ROOT / "scripts"))
from gamesim_refit import load  # noqa: E402

BT = config.ROOT / "data" / "backtests"


def real_snaps(d):
    n = g = 0
    for s in (2025, 2026):
        r = load(d, [s]).filter(pl.col("season_type") == "REG")
        n += L.scrimmage(r).height
        g += r["game_id"].n_unique()
    return n / g


def main(d, league="gamesim_league_2025_26.json", rules="gamesim_rules_2025_26.json", N=40000):
    tb = E.Tables(json.loads((BT / league).read_text()))
    T = json.loads((BT / "gamesim_rules_2025_26.json").read_text())
    p = pl.read_parquet(f"{d}/pbp_2025.parquet")
    kicks, xps = R.kick_pools(p)
    target = real_snaps(d)
    z = {f: np.zeros((N, 2)) for f in E.FACTORS}

    def snaps(m):
        T["clock_mult"] = m
        st = {}
        E.simulate(tb, z, z, ([kicks["y"].to_numpy().astype(float)], np.zeros(N, int)), np.full(N, float(xps["good"].mean())),
                   np.full(N, 2025), 0.0, seed=33, stats=st, ext=RU.Ext(T))
        return st["snap"]

    lo, hi = 1.0, 1.25
    log = []
    while hi - lo > 0.005:
        mid = round((lo + hi) / 2, 4)
        s = snaps(mid)
        log.append((mid, round(float(s), 2)))
        print(mid, round(float(s), 2), "target", round(target, 2), flush=True)
        lo, hi = (mid, hi) if s > target else (lo, mid)
    T["clock_mult"] = round((lo + hi) / 2, 4)
    T["clock_fit"] = {"target_snaps": target, "steps": log}
    (BT / rules).write_text(json.dumps(T))
    print("clock_mult", T["clock_mult"])


if __name__ == "__main__":
    main(*sys.argv[1:4])

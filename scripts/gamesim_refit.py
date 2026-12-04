"""Refit the play-calling tables (run/pass, 4th down, two-point) of the game simulator on 2025 + 2026 weeks 1-12
(docs/gamesim_refit_preregistration.md). Known answer first: refitting on 2016-2020 must reproduce the committed
data/backtests/gamesim_league.json for the same tables. Writes data/backtests/gamesim_league_2025_26.json.

Usage: python scripts/gamesim_refit.py <cache dir with pbp_<season>.parquet>"""
from __future__ import annotations

import json
import sys

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import league as L

KEYS = ("pass_prob", "pass_yl_shift", "fourth", "two_go", "two_success")
BASE = config.ROOT / "data" / "backtests" / "gamesim_league.json"
OUT = config.ROOT / "data" / "backtests" / "gamesim_league_2025_26.json"
OUT_FULL = config.ROOT / "data" / "backtests" / "gamesim_league_2025_26_full.json"   # every table refit (docs/gamesim_outcomes_preregistration.md)


def load(d, seasons, last_week_2026=12):
    p = pl.concat([pl.read_parquet(f"{d}/pbp_{s}.parquet") for s in seasons], how="diagonal_relaxed")
    return p.filter(~((pl.col("season") == 2026) & (pl.col("week") > last_week_2026)))


def main(d):
    base = json.loads(BASE.read_text())
    chk = L.fit(load(d, range(2016, 2021)))
    for k in KEYS:
        a, b = np.asarray(chk[k], float), np.asarray(base[k], float)
        print(f"known answer {k}: max abs diff vs committed = {np.abs(a - b).max():.3g}")
    new = L.fit(load(d, [2025, 2026]))
    out = dict(base)
    for k in KEYS:
        out[k] = new[k]
    OUT.write_text(json.dumps(out))
    for k in ("two_success",):
        print(k, "old", base[k], "new", new[k])
    f_old, f_new = np.asarray(base["fourth"]), np.asarray(new["fourth"])
    print("mean go / punt / fg share across 4th-down cells: old", f_old.mean(axis=(0, 1, 2)).round(3), "new", f_new.mean(axis=(0, 1, 2)).round(3))
    print("wrote", OUT)
    OUT_FULL.write_text(json.dumps(new))
    sizes = {k: [len(x) for x in new[k]] for k in ("comp_yards", "run_yards", "scr_yards")}
    print("yard pool sizes by yard line (min, median):", {k: (min(v), int(np.median(v))) for k, v in sizes.items()}, "sack pool", len(new["sack_yards"]),
          "int pool", len(new["int_net"]), "punt pools", [len(x) for x in new["punt_recv"]])
    print("wrote", OUT_FULL)


if __name__ == "__main__":
    main(sys.argv[1])

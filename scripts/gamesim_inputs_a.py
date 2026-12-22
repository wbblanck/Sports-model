"""Part A of docs/gamesim_inputs_preregistration.md (factor construction). Modes:
  explore <cache dir>   seasons 2015-2021 only (2015-2016 are history), evaluation 2017-2021; writes data/backtests/gamesim_inputs_a_explore.json
  confirm <cache dir>   2022-2025, run once with the frozen explore selections; refuses to run if its output exists; writes ..._confirm.json
Usage: PYTHONPATH=src python scripts/gamesim_inputs_a.py explore|confirm <cache dir>"""
import itertools
import json
import sys
from statistics import NormalDist

import polars as pl

from nflbet import config
from nflbet.gamesim import inputs_test as IT, teams as TM

BT = config.ROOT / "data" / "backtests"
EXPLORE, CONFIRM = [2017, 2018, 2019, 2020, 2021], [2022, 2023, 2024, 2025]
HOLM_TAIL = 0.05 / 3 / 2      # first Holm step in the family of 3 primary verdicts, two-sided


def load(d, last):
    pbp = pl.concat([pl.read_parquet(f"{d}/pbp_{s}.parquet") for s in range(2015, last + 1)], how="diagonal_relaxed")
    T = json.loads((BT / "gamesim_league.json").read_text())
    k = json.loads((BT / "gamesim_constants.json").read_text())
    return TM.game_stats(pbp, T), k["league"]


def run(gs, lg, cfg, cache):
    if cfg not in cache:
        h, k, r = cfg
        cache[cfg] = IT.losses(gs, TM.factors(gs, lg, float(h), float(k), float(r)), lg)
    return cache[cfg]


def explore(d):
    gs, lg = load(d, 2021)
    cache, tot = {}, {}
    for h, r, k in itertools.product(IT.H_GRID, IT.R_GRID, IT.K_GRID):
        tot[(h, k, r)] = IT.total_loss(run(gs, lg, (h, k, r), cache), EXPLORE)
        print("cfg", (h, k, r), flush=True)
    base = IT.BASE
    h_pick = IT.select_h({h: tot[(h, 8, 0.7)] for h in IT.H_GRID})
    rk_at8 = IT.select_rk({(r, k): tot[(8, k, r)] for r in IT.R_GRID for k in IT.K_GRID})
    rk_at_h = {t: IT.select_rk({(r, k): tot[(h_pick[t], k, r)] for r in IT.R_GRID for k in IT.K_GRID})[t] for t in IT.TARGETS}
    cfg_a1 = {t: (h_pick[t], 8, 0.7) for t in IT.TARGETS}
    cfg_a3 = {t: (8, rk_at8[t][1], rk_at8[t][0]) for t in IT.TARGETS}
    cfg_a4 = {t: (h_pick[t], rk_at_h[t][1], rk_at_h[t][0]) for t in IT.TARGETS}
    pieces = {"A1": cfg_a1, "A3": cfg_a3, "A4": cfg_a4}
    base_L = run(gs, lg, (8, 8, 0.7), cache)
    desc = {}
    for name, cm in pieces.items():
        L = IT.assemble({c: run(gs, lg, c, cache) for c in set(cm.values())}, cm)
        desc[name] = IT.cluster_pct_interval(L, base_L, EXPLORE, HOLM_TAIL)
    w = IT.combine_windows([run_f(gs, lg, h) for h in (4, 8, 16)])
    L2 = IT.losses(gs, w, lg)
    desc["A2"] = IT.cluster_pct_interval(L2, base_L, EXPLORE, HOLM_TAIL)
    z = NormalDist().inv_cdf(1 - HOLM_TAIL)
    lo, hi = desc["A4"]["interval"]
    se_ex = (hi - lo) / (2 * z)
    n_ex, n_cf = len(EXPLORE) * 17, len(CONFIRM) * 17
    se_cf = se_ex * (n_ex / n_cf) ** 0.5
    mde = (z + NormalDist().inv_cdf(0.8)) * se_cf
    out = {"selections": {"A1": {t: list(v) for t, v in cfg_a1.items()}, "A3": {t: list(v) for t, v in cfg_a3.items()},
                          "A4": {t: list(v) for t, v in cfg_a4.items()}},
           "explore_pct_change_vs_baseline": desc, "grid_loss": {str(k): v for k, v in tot.items()},
           "power": {"se_explore_A4": se_ex, "se_confirm_est": se_cf, "min_detectable_pct_change_80pct": mde, "holm_tail": HOLM_TAIL}}
    (BT / "gamesim_inputs_a_explore.json").write_text(json.dumps(out, indent=1))
    print("A4 explore (descriptive, in-sample):", desc["A4"]["mean"], desc["A4"]["interval"])
    print("selections A1:", cfg_a1)
    print("power: min detectable mean %% change at 80%%: %.3f" % mde)


def run_f(gs, lg, h):
    return TM.factors(gs, lg, float(h), 8.0, 0.7)


def confirm(d):
    out_f = BT / "gamesim_inputs_a_confirm.json"
    if out_f.exists():
        sys.exit("confirm output exists: the confirm run is spent (docs/gamesim_inputs_preregistration.md)")
    sel = json.loads((BT / "gamesim_inputs_a_explore.json").read_text())["selections"]
    gs, lg = load(d, 2025)
    cache = {}
    base_L = run(gs, lg, (8, 8, 0.7), cache)
    res = {}
    for name in ("A1", "A3", "A4"):
        cm = {t: tuple(v) for t, v in sel[name].items()}
        L = IT.assemble({c: run(gs, lg, c, cache) for c in set(cm.values())}, cm)
        res[name] = IT.cluster_pct_interval(L, base_L, CONFIRM, HOLM_TAIL)
    w = IT.combine_windows([run_f(gs, lg, h) for h in (4, 8, 16)])
    res["A2"] = IT.cluster_pct_interval(IT.losses(gs, w, lg), base_L, CONFIRM, HOLM_TAIL)
    # descriptive 2026 weeks 2-12 is computed by the same call on 2026 data once the 2026 pbp is added to the run (not part of this file)
    out_f.write_text(json.dumps({"selections": sel, "confirm_pct_change_vs_baseline": res, "holm_tail": HOLM_TAIL}, indent=1))
    print("A4 confirm mean % change in loss:", res["A4"]["mean"], res["A4"]["interval"])


if __name__ == "__main__":
    {"explore": explore, "confirm": confirm}[sys.argv[1]](sys.argv[2])

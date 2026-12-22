"""Descriptive: first-down rate by snap situation, bundle engine vs real (2025 + 2026 wk 1-12), after the cell fit. Usage: python scripts/gamesim_cell_fd_diag.py <cache dir> [n games]"""
import json, sys
import numpy as np
import polars as pl
sys.path.insert(0, "scripts")
from gamesim_cell_fit import *  # noqa
from gamesim_refit import load

def main(d, N=40000):
    tb = E.Tables(json.loads((BT / "gamesim_league_2025_26_full.json").read_text()))
    rules = json.loads((BT / "gamesim_rules_2025_26_bundle.json").read_text())
    F = json.loads((BT / "gamesim_fix_2025_26.json").read_text())
    c = json.loads((BT / "gamesim_cell_2025_26.json").read_text())
    p25, p26 = load(d, [2025]), load(d, [2026])
    real = CE.real_cells(pl.concat([p25, p26], how="diagonal_relaxed"))
    _, _, st = simulate(tb, rules, FX.Fix(F, far=True, pshift=True, fumble=True, cell=np.array(c["multipliers"])), p25, 2025, N)
    b = st["dgb"]
    n, fd, y = np.array(real["n"]), np.array(real["fd"]), np.array(real["y"])
    out = []
    for i in range(FX.NCELL):
        if n[i] >= 300:
            out.append({"cell": i, "n": int(n[i]), "real_fd": fd[i] / n[i], "eng_fd": float(b["cell_fd"][i] / b["cell_n"][i]), "real_y": y[i] / n[i], "eng_y": float(b["cell_y"][i] / b["cell_n"][i])})
    tot_r = fd.sum() / n.sum(); tot_e = b["cell_fd"].sum() / b["cell_n"].sum()
    print("overall first-down share per snap: real %.4f engine %.4f (engine snaps weighted by its own mix)" % (tot_r, tot_e))
    for r in out:
        print(r["cell"], r["n"], "fd real %.3f eng %.3f | yds real %.2f eng %.2f" % (r["real_fd"], r["eng_fd"], r["real_y"], r["eng_y"]))
    json.dump({"overall": [tot_r, tot_e], "cells": out}, open(BT / "gamesim_cell_fd_diag.json", "w"), indent=1)
main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 40000)

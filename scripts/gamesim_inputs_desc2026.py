"""Descriptive 2026 weeks 2-12 pass for docs/gamesim_inputs_preregistration.md, using the frozen explore selections and coefficients (nothing refit).
Usage: PYTHONPATH=src python scripts/gamesim_inputs_desc2026.py <cache dir>; needs gamesim_inputs_fair_desc2026.parquet. Writes data/backtests/gamesim_inputs_desc2026.json"""
import json
import sys

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import inputs_game as IG, inputs_test as IT, teams as TM

sys.path.insert(0, str(config.ROOT / "scripts"))
import gamesim_inputs_a as GA  # noqa: E402
import gamesim_inputs_bc as GB  # noqa: E402

BT = config.ROOT / "data" / "backtests"
TAIL = 0.025


def main(d):
    sel = json.loads((BT / "gamesim_inputs_a_explore.json").read_text())["selections"]
    gs, lg = GA.load(d, 2026)
    cache = {}
    base = GA.run(gs, lg, (8, 8, 0.7), cache)
    out = {"A": {}, "B": {}, "C": {}}
    for name in ("A1", "A3", "A4"):
        cm = {t: tuple(v) for t, v in sel[name].items()}
        L = IT.assemble({c: GA.run(gs, lg, c, cache) for c in set(cm.values())}, cm)
        out["A"][name] = IT.cluster_pct_interval(L, base, [2026], TAIL, weeks=(2, 12))
    w = IT.combine_windows([GA.run_f(gs, lg, h) for h in (4, 8, 16)])
    out["A"]["A2"] = IT.cluster_pct_interval(IT.losses(gs, w, lg), base, [2026], TAIL, weeks=(2, 12))
    fr = json.loads((BT / "gamesim_inputs_bc_explore.json").read_text())
    x = GB.frame(["explore", "confirm", "desc2026"], d)
    venue = IG.venue_term(x)
    cf = x["season"].to_numpy() == 2026
    xc = x.filter(pl.Series(cf))
    for name, spec in fr["betas"].items():
        pred = IG.adjust(x, venue, np.array(spec["beta"]), spec["terms"], spec["use_venue"])
        diff = GB.mae_diff(x, pred)[cf]
        out["B"][name] = dict(zip(("mean_mae_change", "lo_95", "hi_95"), GB.interval(diff, xc, TAIL)))
    lld, mds, coefs = GB.part_c(x, [2026])
    out["C"] = {"C1_logloss_change": dict(zip(("mean", "lo_95", "hi_95"), GB.interval(lld[cf], xc, TAIL))),
                "C2_mae_change": dict(zip(("mean", "lo_95", "hi_95"), GB.interval(mds[cf], xc, TAIL))), "coefs": coefs}
    out["n_games_2026"] = int(cf.sum())
    (BT / "gamesim_inputs_desc2026.json").write_text(json.dumps(out, indent=1))
    print("A4:", out["A"]["A4"]["mean"], out["A"]["A4"]["interval"], "| B all:", out["B"]["all"], "| C1:", out["C"]["C1_logloss_change"], "| n", out["n_games_2026"])


if __name__ == "__main__":
    main(sys.argv[1])

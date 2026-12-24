"""TabFM with the target depth and red-zone columns (docs/props_newinputs_preregistration.md).

  python scripts/props_newinputs_tabfm.py rows       build both phases' rows with the columns, check them against the old rows
  python scripts/props_newinputs_tabfm.py run [SECONDS]   TabFM forecasts, frozen arms only, saved unit by unit (resumable)

The TabFM run without the columns is the saved one in data/cache/tabfm; it is not rerun."""
from __future__ import annotations

import os
os.environ.setdefault("ENGINE_B_VERSION", "B-1.2")

import sys
import time

import numpy as np
import polars as pl

import newinputs as NI
import props_tabfm as P

OLD, NEW = P.CACHE, P.ROOT / "data" / "cache" / "tabfm_nx"
MARK = P.ROOT / "data" / "cache" / "tabfm_nx_mark"
EXTRA = P.ROOT / "data" / "cache" / "newinputs.parquet"


def main() -> int:
    stage = sys.argv[1]
    P.CACHE = NEW
    if stage == "rows":
        extra, k = pl.read_parquet(EXTRA), len(NI.NAMES)
        marks = extra.with_columns([pl.lit(1e6 + j).alias(n) for j, n in enumerate(NI.NAMES)])    # finds where the columns sit
        for folder, table in ((MARK, marks), (NEW, extra)):
            P.CACHE = folder
            NI.patch(table)
            P.stage_rows("explore")
            P.stage_rows("confirm")
            NI.unpatch()
        for era in P.ERAS:
            for m in P.MARKETS:
                with np.load(OLD / era / f"rows_{m}.npz") as a, np.load(NEW / era / f"rows_{m}.npz") as b, \
                        np.load(MARK / era / f"rows_{m}.npz") as c:
                    for key in ("y", "season", "yt", "player", "game", "week"):
                        assert np.array_equal(a[key], b[key]), (era, m, key)
                    out, moved = dict(b), 0
                    for key in ("X", "Xt"):
                        added = c[key][0] >= 1e6
                        assert (c[key][:, added] >= 1e6).all() and int((~added).sum()) == a[key].shape[1] and added.sum() % k == 0
                        gap = np.abs(b[key][:, ~added] - a[key]).max(1) > 0
                        moved += int(gap.sum())
                        out[key] = b[key].copy()
                        out[key][:, ~added] = a[key]                       # old inputs exactly as the saved run had them
                P.save(NEW / era / f"rows_{m}.npz", **out)
                print(f"{era} {m}: same rows, {int(added.sum())} columns added, {moved} rows had an old input rebuilt differently")
        return 0
    arms = {m: v["arm"] for m, v in P.frozen()["markets"].items()}
    budget, t0 = float(sys.argv[2]) if len(sys.argv) > 2 else 1e9, time.time()
    for era in P.ERAS:
        if not P.stage_run(era, budget - (time.time() - t0), P.MARKETS, arms):
            print("MORE LEFT: run the same command again", flush=True)
            return 0
    print("DONE", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

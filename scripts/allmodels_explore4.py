"""TabPFN (season refit) of docs/props_all_models_preregistration.md: tabpfn_v2 on P+G+E+W, TabPFN v2 with Market Hawk's 4
estimators, context = at most 4,000 rows of all earlier seasons sampled as T-props does. One saved forecast file per market and
season, so an interrupted run resumes.

    TABPFN_ALLOW_CPU_LARGE_DATASET=true PYTHONPATH=src:scripts python scripts/allmodels_explore4.py <game inputs.parquet>
"""
from __future__ import annotations

import sys
import time

import numpy as np
import polars as pl

import allmodels_explore as E1
import engine_test_new as TN
from nflbet.config import ROOT
from nflbet.propsml import arms as A

OUT = ROOT / "data" / "cache" / "allmodels" / "tabpfn"
SEED, ESTIMATORS = 20261202, 4


def model():
    from tabpfn import TabPFNRegressor
    from tabpfn.constants import ModelVersion
    return TabPFNRegressor.create_default_for_version(ModelVersion.V2, device="cpu", n_estimators=ESTIMATORS, random_state=SEED)


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    games = pl.read_parquet(sys.argv[1])
    assert int(games["season"].max()) <= max(E1.SEASONS), "explore inputs must stop at 2023"
    OUT.mkdir(parents=True, exist_ok=True)
    df, reg = E1.add_counts(TN.frame(E1.SEASONS)), model()
    for m in E1.ORDER:
        d, y = E1.rows_of(df, m)
        X = None
        for s in E1.FORECAST:
            f = OUT / f"{m}_{s}.npy"
            if f.exists():
                continue
            if X is None:
                X = E1.blocks(d, m, games)["v3"].astype("float32")
            season, t0 = d["season"].to_numpy(), time.time()
            tr = np.flatnonzero(season < s)
            ctx = tr[A.context_rows(len(tr))]
            assert season[ctx].max() < s
            reg.fit(X[ctx], y[ctx])
            np.save(f, reg.predict(X[season == s]))
            print(f"{m} {s}: {int((season == s).sum())} rows ({time.time() - t0:.0f} s)", flush=True)
    print("done", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

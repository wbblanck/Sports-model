"""Freeze T-props-2 (docs/props_tabpfn_b12_preregistration.md, amendment 2026-12-10). Reads fit seasons 2018-2021 only.
Saves each market's TabPFN context rows (the fixed random subsample of the fit sample) and a record of what is frozen.

  python scripts/props_tb12_freeze.py     writes data/backtests/props_tabpfn_T-props-2_context.npz and ..._frozen.json
"""
import os as _os; _os.environ.setdefault("ENGINE_B_VERSION", "B-1.2")   # shadow/research: B-1.2 (live default is B-1.1, model.py)
import hashlib
import json
import os
import sys
from importlib.metadata import version

import numpy as np
import polars as pl

import engine_b_tune as T
import props_ml_freeze as F1
from nflbet.config import ROOT
from nflbet.engine import baselines as BL
from nflbet.engine.data import nflverse as N
from nflbet.engine.features import build as BB
from nflbet.propsml import arms as A, b12 as B

VERSION = "T-props-2"
MARKETS = tuple(BL.MARKETS)
CARRIED = ("pass_att", "rush_att", "rush_yds")        # from docs/props_tabpfn_b12_explore.md, fixed before the freeze
DIR = ROOT / "data" / "backtests"
NPZ, REC = DIR / f"props_tabpfn_{VERSION}_context.npz", DIR / f"props_tabpfn_{VERSION}_frozen.json"


def record_of(npz_path) -> dict:
    z = np.load(npz_path, allow_pickle=False)
    return {"version": VERSION, "markets": list(MARKETS), "carried": list(CARRIED), "fit_seasons": list(T.FIT),
            "context_rows": A.CONTEXT_ROWS, "context_seed": A.CONTEXT_SEED, "first_week": B.FIRST_WEEK,
            "context_sha256": {k: hashlib.sha256(z[k].tobytes()).hexdigest() for k in sorted(z.files)},
            "npz_sha256": F1.sha(npz_path), "weights_file": "tabpfn-v2-regressor.ckpt", "weights_sha256": F1.sha(os.path.expanduser(F1.WEIGHTS)),
            "tabpfn_version": version("tabpfn"), "torch_version": version("torch"), "scikit_learn_version": version("scikit-learn"),
            "baselines_sha256": F1.sha(DIR / "engine_baselines.json"), "b12_params_sha256": F1.sha(DIR / "engine_B-1.2_params.pkl.gz")}


def main() -> int:
    if NPZ.exists() or REC.exists():
        print("REFUSED: already frozen")
        return 1
    fit = T.load(T.FIT)
    arrays = {}
    for market in MARKETS:
        rows, X, y = B.prep(fit, market)
        ix = A.context_rows(len(y))
        arrays[f"{market}|X"], arrays[f"{market}|y"] = X[ix], y[ix]
        print(market, len(y), "->", len(ix))
    np.savez_compressed(NPZ, **arrays)
    rec = record_of(NPZ)
    rec["features_sha256_fit"] = BB.snapshot_hash(pl.read_parquet(N.DIR / "features" / T.FEATURES).filter(pl.col("season").is_in(list(T.FIT))))
    REC.write_text(json.dumps(rec, indent=1) + "\n")
    print(json.dumps(rec, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

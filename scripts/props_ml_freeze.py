"""Freeze T-props-1 (docs/props_ridge_tabpfn_preregistration.md, amendment 2026-12-04 (2)). Reads fit seasons 2018-2021 only.
Saves each carried market's context rows (the fixed random subsample of the fit rows) and a record of what the frozen
version is: context hashes, TabPFN package and weights hashes, and the files it is compared with.

  python scripts/props_ml_freeze.py        writes data/backtests/props_tabpfn_T-props-1_context.npz and ..._frozen.json
"""
import hashlib
import json
import sys
from importlib.metadata import version

import numpy as np
import polars as pl

import engine_b_tune as T
import props_ml_explore as E
from nflbet.config import ROOT
from nflbet.engine.data import nflverse as N
from nflbet.engine.features import build as B
from nflbet.propsml import arms as A

VERSION = "T-props-1"
CARRIED = ("pass_att", "pass_yds", "rush_att", "rush_yds")
DIR = ROOT / "data" / "backtests"
NPZ, REC = DIR / f"props_tabpfn_{VERSION}_context.npz", DIR / f"props_tabpfn_{VERSION}_frozen.json"
WEIGHTS = "~/.cache/tabpfn/tabpfn-v2-regressor.ckpt"


def sha(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def record_of(npz_path) -> dict:
    import os
    z = np.load(npz_path, allow_pickle=False)
    w = os.path.expanduser(WEIGHTS)
    return {"version": VERSION, "markets": list(CARRIED), "fit_seasons": list(T.FIT), "context_rows": A.CONTEXT_ROWS, "context_seed": A.CONTEXT_SEED,
            "context_sha256": {k: hashlib.sha256(z[k].tobytes()).hexdigest() for k in sorted(z.files)},
            "npz_sha256": sha(npz_path), "weights_file": "tabpfn-v2-regressor.ckpt", "weights_sha256": sha(w),
            "tabpfn_version": version("tabpfn"), "torch_version": version("torch"),
            "baselines_sha256": sha(ROOT / "data" / "backtests" / "engine_baselines.json"),
            "b11_params_sha256": sha(ROOT / "data" / "backtests" / "engine_B-1.1_params.pkl.gz")}


def main() -> int:
    if NPZ.exists() or REC.exists():
        print("REFUSED: already frozen")
        return 1
    fit = T.load(T.FIT)
    arrays = {}
    for market in CARRIED:
        rows, X, y = E.prep(fit, market)
        ix = A.context_rows(len(y))
        arrays[f"{market}|X"], arrays[f"{market}|y"] = X[ix], y[ix]
        print(market, len(y), "->", len(ix))
    np.savez_compressed(NPZ, **arrays)
    rec = record_of(NPZ)
    rec["features_sha256_fit"] = B.snapshot_hash(pl.read_parquet(N.DIR / "features" / "player_game.parquet").filter(pl.col("season").is_in(list(T.FIT))))
    REC.write_text(json.dumps(rec, indent=1) + "\n")
    print(json.dumps(rec, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

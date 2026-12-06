"""Freeze I-props-1 (TabICLv2 for rec_yds; docs/props_tracking_rules.md, "Freezing the one new model"). Reads fit seasons 2018-2021 only.
Saves every eligible fit-season rec_yds row (features and outcome) as the model's context and a record of its hashes.

  python scripts/props_ml_freeze_i.py      writes data/backtests/props_tabicl_I-props-1_context.npz and ..._frozen.json
"""
import glob
import hashlib
import json
import os
import sys
from importlib.metadata import version

import numpy as np
import polars as pl

import engine_b_tune as T
import props_ml_explore as E
from nflbet.config import ROOT
from nflbet.engine.data import nflverse as N
from nflbet.engine.features import build as B
from nflbet.propsml import bakeoff as K

VERSION, MARKETS, SEED = "I-props-1", ("rec_yds",), 42
DIR = ROOT / "data" / "backtests"
NPZ, REC = DIR / f"props_tabicl_{VERSION}_context.npz", DIR / f"props_tabicl_{VERSION}_frozen.json"


def sha(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def ckpt_path() -> str:
    hits = glob.glob(os.path.expanduser("~/.cache/huggingface/hub/models--jingang--TabICL/snapshots/*/" + K.TabICLDist.CKPT))
    if len(hits) != 1:
        raise FileNotFoundError("TabICLv2 checkpoint not cached; load the model once so it downloads")
    return hits[0]


def record_of(npz_path) -> dict:
    z = np.load(npz_path, allow_pickle=False)
    return {"version": VERSION, "markets": list(MARKETS), "fit_seasons": list(T.FIT), "random_state": SEED, "checkpoint": K.TabICLDist.CKPT,
            "context_sha256": {k: hashlib.sha256(z[k].tobytes()).hexdigest() for k in sorted(z.files)}, "context_rows": {m: int(len(z[f"{m}|y"])) for m in MARKETS},
            "npz_sha256": sha(npz_path), "checkpoint_sha256": sha(ckpt_path()), "tabicl_version": version("tabicl"), "torch_version": version("torch"),
            "baselines_sha256": sha(ROOT / "data" / "backtests" / "engine_baselines.json"),
            "b11_params_sha256": sha(ROOT / "data" / "backtests" / "engine_B-1.1_params.pkl.gz")}


def main() -> int:
    if NPZ.exists() or REC.exists():
        print("REFUSED: already frozen")
        return 1
    K.TabICLDist()                                   # makes sure the checkpoint is cached
    fit = T.load(T.FIT)
    arrays = {}
    for market in MARKETS:
        rows, X, y = E.prep(fit, market)
        arrays[f"{market}|X"], arrays[f"{market}|y"] = X, y
        print(market, len(y))
    np.savez_compressed(NPZ, **arrays)
    rec = record_of(NPZ)
    rec["features_sha256_fit"] = B.snapshot_hash(pl.read_parquet(N.DIR / "features" / "player_game.parquet").filter(pl.col("season").is_in(list(T.FIT))))
    REC.write_text(json.dumps(rec, indent=1) + "\n")
    print(json.dumps(rec, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Freeze Engine A's event layer (events-0.1) for paper fills (docs/engine/paper_rules_events.md).

Refits the layer exactly as scripts/engine_a_events.py did (fit seasons 2018-2021), refuses unless every fitted number
equals the one recorded in data/backtests/engine_a_events.json, and writes data/backtests/engine_A-1.0_events_params.pkl.gz
(the fitted rates, the touchdown flags of the fit-season plays) with its SHA-256 in data/backtests/engine_params_sha256.json.
The forecaster loads it only if it hashes as recorded. Nothing here reads a 2024-2025 outcome or any price.

  PYTHONPATH=scripts:src python scripts/engine_a_events_save.py
"""
import gzip
import hashlib
import json
import pickle
import sys

import numpy as np
import polars as pl

import engine_a_events as EA
import engine_a_tune as T
from nflbet.config import ROOT
from nflbet.engine.data import nflverse as N
from nflbet.engine.replication import events as EV

DIR = ROOT / "data" / "backtests"
NAME = "engine_A-1.0_events_params.pkl.gz"


def same(a, b) -> bool:
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    return a == b if isinstance(a, str) else bool(np.isclose(a, b, rtol=0, atol=1e-12))


def main() -> int:
    fit, pbp_fit = EA.frame(T.FIT)
    yards, flags = EV.pools(pbp_fit.filter(pl.col("season").is_in(T.FIT)), N.read("players"))
    ref = T.pools(pbp_fit.filter(pl.col("season").is_in(T.FIT)))
    if not all(np.array_equal(ref[k][p], yards[k][p]) for k in ref for p in ref[k]):
        print("REFUSED: the event layer's yard pools differ from Engine A's")
        return 1
    h_fit = EA.hist_table(T.FIT)
    fp = fit.filter(pl.col("played")).join(h_fit, on=["player_id", "game_id"], how="left").fill_null(0)
    EVp = EV.fit(fp, flags)
    recorded = json.loads((DIR / "engine_a_events.json").read_text())["params"]
    if not same(EVp, recorded):
        print("REFUSED: the refit does not reproduce the recorded parameters")
        print(json.dumps(EVp)[:600])
        return 1
    with gzip.GzipFile(DIR / NAME, "wb", mtime=0) as f:
        pickle.dump({"EV": EVp, "flags": {k: {p: np.asarray(v, bool) for p, v in d.items()} for k, d in flags.items()}}, f, protocol=5)
    path = DIR / "engine_params_sha256.json"
    shas = json.loads(path.read_text())
    shas[NAME] = hashlib.sha256((DIR / NAME).read_bytes()).hexdigest()
    path.write_text(json.dumps(shas, indent=1, sort_keys=True) + "\n")
    print(json.dumps({NAME: shas[NAME], "pool_sizes": {k: {p: int(len(v)) for p, v in d.items()} for k, d in flags.items()}}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())

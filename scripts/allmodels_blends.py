"""Last group of docs/props_all_models_preregistration.md on 2022-2023: tabpfn_v2, tft_v1 and the blends that use them (c1, c2,
c3, c6, r_tft, r_lgbm_tft). Run after allmodels_explore4.py and allmodels_tft.py; adds them to the explore table.

    PYTHONPATH=src:scripts python scripts/allmodels_blends.py
"""
from __future__ import annotations

import json
import sys

import numpy as np
import polars as pl

import allmodels_explore as E1
import allmodels_explore3 as E3
import allmodels_tft as TF
from nflbet.config import ROOT

CACHE = ROOT / "data" / "cache" / "allmodels"
BLENDS = {"c1": ("ridge_v3", "xgb_v3", "tabpfn_v2"), "c2": ("xgb_v3", "tabpfn_v2"), "c3": ("ridge_v3", "tabpfn_v2"),
          "c6": ("ridge_v3", "xgb_v3", "xgb_v3_huber", "xgb_v3_shallow", "tabpfn_v2"),
          "r_tft": ("oa_mkt", "tft_v1"), "r_lgbm_tft": ("oa_mkt", "lgbm", "tft_v1")}


def slow_models(market: str, season: np.ndarray) -> dict:
    """tabpfn_v2 and tft_v1 (mean of its seeds) from their saved files, in the row order of the market's forecasts."""
    out = {n: np.full(len(season), np.nan) for n in ("tabpfn_v2", "tft_v1")}
    for s in E1.FORECAST:
        te = season == s
        out["tabpfn_v2"][te] = np.load(CACHE / "tabpfn" / f"{market}_{s}.npy")
        out["tft_v1"][te] = np.mean([np.load(CACHE / "tft" / f"{market}_{s}_{k}.npy") for k in range(TF.SEEDS)], axis=0)
    return out


def main() -> int:
    out = json.loads(E3.OUT_JSON.read_text())
    for m in E1.ORDER:
        kept = pl.read_parquet(CACHE / f"{m}.parquet")
        season, y = kept["season"].to_numpy(), kept["outcome"].to_numpy().astype(float)
        have = slow_models(m, season)
        preds = dict(have)
        for name, parts in BLENDS.items():
            preds[name] = np.mean([have[p] if p in have else kept[p].to_numpy() for p in parts], axis=0)
        res = E3.scores(m, y, season, preds)
        out[m]["score"].update(res)
        kept.with_columns([pl.Series(n, v) for n, v in preds.items()]).write_parquet(CACHE / f"{m}.parquet")
        print(f"{m}: " + ", ".join(f"{n} {v:.4f}" for n, v in res.items()), flush=True)
    E3.write_table(out)
    E3.OUT_JSON.write_text(json.dumps(out, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

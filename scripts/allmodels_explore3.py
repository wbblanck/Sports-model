"""Third group of docs/props_all_models_preregistration.md on 2022-2023: the opponent-adjusted and past-lines versions,
LightGBM, their blends, and xgb_v3_huber on xgboost 3.5.0. Run after allmodels_explore.py and allmodels_explore2.py, with
game inputs made with a tweaks ref (scripts/mh_game_inputs.py).

    python scripts/allmodels_explore3.py <game inputs.parquet>
    PYTHONPATH=<xgboost 3.5.0 dir>:src:scripts python scripts/allmodels_explore3.py <game inputs.parquet> --huber35

Adds its rows to data/backtests/props_all_models_explore.json and rewrites docs/props_all_models_explore.md.
"""
from __future__ import annotations

import json
import sys
import time

import numpy as np
import polars as pl

import allmodels_explore as E1
import allmodels_lib as AM
import engine_test_new as TN
from nflbet.config import ROOT

MAIN = ("oa", "mkt", "oa_mkt", "xgb_huber_oa", "blend_oa", "lgbm", "r_lgbm")
HUBER = dict(objective="reg:pseudohubererror", huber_slope=10.0)
OUT_JSON = ROOT / "data" / "backtests" / "props_all_models_explore.json"


def lgbm(X, y, Xnew) -> np.ndarray:
    """Market Hawk's LightGBM settings."""
    from lightgbm import LGBMRegressor
    return LGBMRegressor(n_estimators=100, learning_rate=0.03, num_leaves=4, min_child_samples=100, subsample=0.8, subsample_freq=1,
                         colsample_bytree=0.8, reg_lambda=1.0, random_state=0, n_jobs=4, verbose=-1).fit(X, y).predict(Xnew)


def forecasts(d, y, X, names) -> dict:
    season = d["season"].to_numpy()
    preds = {n: np.full(d.height, np.nan) for n in names}
    for s in E1.FORECAST:
        tr, te = season < s, season == s
        if "xgb_v3_huber_35" in names:
            preds["xgb_v3_huber_35"][te] = AM.xgb(X["v3"][tr], y[tr], X["v3"][te], **HUBER)
            continue
        for n, k in (("oa", "oa"), ("mkt", "mkt"), ("oa_mkt", "all")):
            preds[n][te] = AM.ridge(X[k][tr], y[tr], season[tr], X[k][te])
        preds["xgb_huber_oa"][te] = AM.xgb(X["oa"][tr], y[tr], X["oa"][te], **HUBER)
        preds["lgbm"][te] = lgbm(X["all"][tr], y[tr], X["all"][te])
    if "lgbm" in names:
        preds["blend_oa"] = (preds["oa"] + preds["xgb_huber_oa"]) / 2
        preds["r_lgbm"] = (preds["oa_mkt"] + preds["lgbm"]) / 2
    return preds


def scores(market, y, season, preds) -> dict:
    res = {}
    for n, v in preds.items():
        per = np.full(len(y), np.nan)
        for s in E1.SCORED:
            past = (season >= E1.FORECAST[0]) & (season < s)
            w = AM.fit_wrapper(market, v[past], y[past])
            per[season == s] = AM.score(market, w, v[season == s], y[season == s])
        res[n] = float(per[np.isin(season, E1.SCORED)].mean())
    return res


def write_table(out: dict) -> None:
    names = list(out[E1.ORDER[0]]["score"])
    L = ["# Every model on every market: explore on 2022-2023", "",
         "`scripts/allmodels_explore.py`, `allmodels_explore2.py`, `allmodels_explore3.py`. Log loss for anytime touchdown, CRPS for",
         "the rest; lower is better. 2022-2023 only, so **these are not test results**. b3 is a reference (mean of the last 8 games),",
         f"not a model. {len(names) - 1} of the 48 Market Hawk models so far.", "",
         "| Model | " + " | ".join(E1.ORDER) + " |", "|" + "---|" * (len(E1.ORDER) + 1)]
    for n in names:
        L.append(f"| {n} | " + " | ".join(f"{out[m]['score'][n]:.4f}" for m in E1.ORDER) + " |")
    L.append("| rows | " + " | ".join(f"{out[m]['rows']:,}" for m in E1.ORDER) + " |")
    (ROOT / "docs" / "props_all_models_explore.md").write_text("\n".join(L) + "\n")


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    huber = "--huber35" in sys.argv
    if huber:
        import xgboost
        assert xgboost.__version__ == "3.5.0", xgboost.__version__
    games = pl.read_parquet(sys.argv[1])
    assert int(games["season"].max()) <= max(E1.SEASONS), "explore inputs must stop at 2023"
    names = ("xgb_v3_huber_35",) if huber else MAIN
    df = E1.add_counts(TN.frame(E1.SEASONS))
    out = json.loads(OUT_JSON.read_text())
    for m in E1.ORDER:
        t0 = time.time()
        d, y = E1.rows_of(df, m)
        preds = forecasts(d, y, E1.blocks(d, m, games), names)
        res = scores(m, y, d["season"].to_numpy(), preds)
        out[m]["score"].update(res)
        cache = ROOT / "data" / "cache" / "allmodels" / f"{m}.parquet"
        kept = pl.read_parquet(cache)
        assert kept["player_id"].equals(d["player_id"]) and kept["game_id"].equals(d["game_id"]), "row order changed"
        kept.with_columns([pl.Series(n, v) for n, v in preds.items()]).write_parquet(cache)
        print(f"{m}: " + ", ".join(f"{n} {res[n]:.4f}" for n in names) + f" ({time.time() - t0:.0f} s)", flush=True)
    write_table(out)
    OUT_JSON.write_text(json.dumps(out, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

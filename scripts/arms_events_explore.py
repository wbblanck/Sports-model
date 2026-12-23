"""R-props-1, CatBoost, T-props-1, T-props-2 and TabICLv2 on the markets they did not forecast (completions, the two combined
yardage markets, anytime touchdown, passing touchdowns, interceptions, the three longest plays).
docs/props_all_models_preregistration.md. Explore on 2022-2023 only; each model's own settings and distribution, fitted on
2018-2021 as in its own tests.

Inputs: the model's own volume design (B-1.1's for all but T-props-2, which uses B-1.2's) of the volume(s) behind the market,
plus the player's earlier games of that statistic. TabPFN and TabICLv2 keep their own context rules (TabPFN at most 4,000
rows, TabICLv2 all of them).

    PYTHONPATH=src:scripts python scripts/arms_events_explore.py <model> [<model> ...]
      models: R-props-1 CatBoost T-props-1 T-props-2 TabICLv2. One file per model and market, so a stopped run resumes.
"""
from __future__ import annotations

import json
import sys
import time

import numpy as np
import polars as pl

import allmodels_explore as E1
import allmodels_lib as AM
import engine_b_events_explore as EV
import engine_test_new as TN
from nflbet.config import ROOT
from nflbet.engine import scoring as S
from nflbet.engine.challenger import design as D, model as M
from nflbet.propsml import arms as A

MODELS = ("R-props-1", "CatBoost", "T-props-1", "T-props-2", "TabICLv2")
VOLS = {"pass_cmp": ("attempts",), "pass_rush_yds": ("attempts", "carries"), "rush_rec_yds": ("carries", "targets"),
        **EV.VOLS}
NEW = tuple(VOLS)
KMAX = {"pass_cmp": 70, "pass_rush_yds": 750, "rush_rec_yds": 450, "tds": 15, "pass_td": 15, "pass_int": 15,
        "long_rec": 110, "long_rush": 110, "long_cmp": 110}
OUT = ROOT / "data" / "cache" / "allmodels" / "arms"


def outcome(market: str) -> str:
    return "completions" if market == "pass_cmp" else f"y_{market}"


def history_columns(market: str) -> list[str]:
    # completions history is already in the attempts design
    return [] if market == "pass_cmp" else EV.history_columns(market)


def inputs(df: pl.DataFrame, market: str, list_share: bool) -> np.ndarray:
    parts = [D.matrix(df, v, False, list_share)[0] for v in VOLS[market]]
    if history_columns(market):
        parts.append(np.nan_to_num(df.select(history_columns(market)).to_numpy().astype(float)))
    return np.column_stack(parts)


def fit_rows(df: pl.DataFrame, market: str, list_share: bool) -> np.ndarray:
    """Engine B's fit sample of the volume(s): eligible and played (B-1.2: on the list, not week 1). Combined yards need
    both parts, as the scored rows do; anytime touchdown takes either."""
    samples = [M.sample(df, M.ELIG[v], list_share) for v in VOLS[market]]
    m = np.logical_and.reduce(samples) if market in TN.COMBOS else np.logical_or.reduce(samples)
    return m & df["season"].is_in(EV.FIT).to_numpy()


def forecast(model: str, X, y, season, Xnew, kmax: int) -> np.ndarray:
    """[rows, kmax + 1] CDF for the new rows."""
    if model == "R-props-1":
        return A.RidgeNB().fit(X, y, season).cdf(Xnew, kmax)
    if model == "CatBoost":
        from nflbet.propsml import bakeoff as B
        return B.CatBoostNB().fit(X, y, season).cdf(Xnew, kmax)
    if model == "TabICLv2":
        from nflbet.propsml import bakeoff as B
        return B.TabICLDist().fit(X.astype("float32"), y).cdf(Xnew.astype("float32"), kmax)
    return A.TabPFNDist().fit(X.astype("float32"), y).cdf(Xnew.astype("float32"), kmax, chunk=len(Xnew))


def score(market: str, cdf: np.ndarray, y: np.ndarray) -> np.ndarray:
    if market in AM.BINARY:
        p = np.clip(1 - cdf[:, 0], 1e-6, 1 - 1e-6)
        hit = (y > 0).astype(float)
        return -(hit * np.log(p) + (1 - hit) * np.log(1 - p))
    return S.crps(cdf, y)


def main() -> int:
    models = sys.argv[1:]
    if not models or any(m not in MODELS for m in models):
        print(__doc__)
        return 2
    OUT.mkdir(parents=True, exist_ok=True)
    frames = {}
    for model in models:
        version = "B-1.2" if model == "T-props-2" else "B-1.1"
        if version not in frames:
            frames[version] = EV.frame(version)
        df, list_share = frames[version], version == "B-1.2"
        for market in NEW:
            f = OUT / f"{model}_{market}.json"
            if f.exists():
                continue
            t0 = time.time()
            d, _ = E1.rows_of(df.filter(pl.col("season").is_in(EV.SCORED)), market)
            ref = pl.read_parquet(ROOT / "data" / "cache" / "allmodels" / f"{market}.parquet",
                                  columns=["player_id", "game_id", "season"]).filter(pl.col("season").is_in(EV.SCORED))
            assert set(zip(d["player_id"], d["game_id"])) == set(zip(ref["player_id"], ref["game_id"])), f"{market}: not the shared rows"
            fit = df.filter(pl.Series(fit_rows(df, market, list_share)))
            y = d[outcome(market)].to_numpy().astype(float)
            cdf = forecast(model, inputs(fit, market, list_share), fit[outcome(market)].to_numpy().astype(float),
                           fit["season"].to_numpy(), inputs(d, market, list_share), KMAX[market])
            per = score(market, cdf, y)
            np.save(OUT / f"{model}_{market}.npy", cdf.astype(np.float32))
            f.write_text(json.dumps({"rows": d.height, "fit_rows": fit.height, "score": float(per.mean())}) + "\n")
            print(f"{model} {market}: {per.mean():.4f} ({d.height} rows, {time.time() - t0:.0f} s)", flush=True)
    print("done", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

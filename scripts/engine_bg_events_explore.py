"""B-G (Engine B-1.1 plus Market Hawk ridge_v2's game margin and total, docs/props_game_ridge_preregistration.md) on the markets
it did not forecast, built as Engine B's (scripts/engine_b_events_explore.py). Explore on 2022-2023. Its saved forecast file is
used as it is (hash checked against its report).

    PYTHONPATH=src:scripts python scripts/engine_bg_events_explore.py <forecast csv> <forecast report json>
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

import engine_b_events_explore as EV
from nflbet.config import ROOT
from nflbet.engine.challenger import design as D, model as M

NAMES = ["g_margin", "g_total_missing", "g_total"]
OUT_JSON = ROOT / "data" / "backtests" / "engine_bg_events_explore.json"
FRANCHISE = {"OAK": "LV", "SD": "LAC", "STL": "LA"}


def attach(feats: pl.DataFrame, fc: pl.DataFrame) -> pl.DataFrame:
    """As B-G's own nflbet.gamesim.game_ridge.attach: the forecast margin from the player's team's side, and the total."""
    fc = fc.select("game_id", pl.col("home_team").replace(FRANCHISE), pl.col("away_team").replace(FRANCHISE),
                   "pred_margin", "pred_total")
    j = feats.join(fc, on="game_id", how="left", maintain_order="left")
    team = pl.col("team").replace(FRANCHISE)
    side = pl.when(team == pl.col("home_team")).then(1.0).when(team == pl.col("away_team")).then(-1.0).otherwise(None)
    return j.with_columns((side * pl.col("pred_margin")).alias("g_margin"),
                          pl.when(side.is_not_null()).then(pl.col("pred_total")).otherwise(None).alias("g_total")
                          ).drop("home_team", "away_team", "pred_margin", "pred_total")


def with_game_columns() -> None:
    """For this process only: design.matrix appends the game columns to frames that carry them."""
    orig = D.matrix

    def matrix(df, vol, *args, **kwargs):
        X, names = orig(df, vol, *args, **kwargs)
        assert "g_total" in df.columns, "a frame without the game columns"
        gm = df["g_margin"].cast(pl.Float64).fill_null(float("nan")).to_numpy()
        gt = df["g_total"].cast(pl.Float64).fill_null(float("nan")).to_numpy()
        extra = np.column_stack([np.nan_to_num(gm), np.isnan(gt).astype(float), np.nan_to_num(gt)])
        return np.column_stack([X, extra]), list(names) + NAMES

    D.matrix = matrix


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    path, report = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text())
    assert hashlib.sha256(path.read_bytes()).hexdigest() == report["sha256"], "forecast file changed"
    assert M.VERSION == "B-1.1"
    import engine_b_tune as T
    fc = pl.read_csv(path)
    with_game_columns()
    P = M.fit(attach(T.load(T.FIT), fc))
    df = attach(EV.frame("B-1.1"), fc)
    print(f"rows without a forecast, 2018-2023: {float(df['g_total'].is_null().mean()):.4%}", flush=True)
    res = EV.child("B-1.1", (P, df))
    ref = json.loads(EV.OUT_JSON.read_text())["B-1.1"]
    for m, r in res.items():
        assert r["rows"] == ref[m]["rows"], m
    OUT_JSON.write_text(json.dumps({"B-G": res}, indent=1) + "\n")
    for m, r in res.items():
        print(f"{m}: B-G {r['score']:.4f} ({r['chosen']}), B-1.1 {ref[m]['score']:.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""The P1 projection and the recalibrated projection on every market of docs/props_all_models_preregistration.md: their
number for each player-game, then the shared wrapper. Explore on 2022-2023.

P1 projection (nflbet.props.player_proj, unchanged): for season S its two exponents per market are fitted on season S-1.
Recalibrated projection (docs/recalibration_preregistration.md): exponents fitted on 2014-2016 and the forecast multiplied by
c. c is the recorded one for the five markets of that test; for the other ten it is fitted the same way (0.80 to 1.10, squared
error) on 2014-2016 rows chosen as this comparison's rows are. Both use the closing spread and total (the projection's own
team factor). A player with fewer than 3 earlier games has no projection and gets the position's mean of the fitting season.

    PYTHONPATH=src:scripts python scripts/allmodels_projection.py
"""
from __future__ import annotations

import json
import sys

import numpy as np
import polars as pl

import allmodels_explore as E1
import allmodels_lib as AM
import engine_test_new as TN
from nflbet.config import ROOT
from nflbet.props import player_proj as PP
from nflbet.props.core import STAT

NAME = {"tds": "anytime_td"}                                                    # this comparison's name -> the projection's
LONGEST = ("long_rec", "long_rush", "long_cmp")
RECORDED_C = {"rec": 0.95, "rec_yds": 0.93, "rush_att": 0.96, "rush_yds": 0.94, "pass_yds": 0.98}
GRID_C = np.round(np.arange(0.80, 1.1001, 0.01), 2)
RECAL_SEASONS = (2014, 2015, 2016)
OUT_JSON = ROOT / "data" / "backtests" / "props_sports_models_explore.json"


def stat_map() -> dict:
    out = {m: STAT[NAME.get(m, m)] for m in E1.ORDER if m not in LONGEST}
    out.update({m: pl.col(m) for m in LONGEST})
    return out


def player_stats(seasons: list[int]) -> pl.DataFrame:
    """player_proj.stats with the longest plays joined on (0 for a player with no such play)."""
    import nflreadpy as nfl

    s = nfl.load_player_stats(seasons=seasons).filter(pl.col("season_type") == "REG")
    long_ = TN.OC.longest(TN.N.read("pbp", seasons)).with_columns(
        pl.col("game_id").str.slice(0, 4).cast(pl.Int32).alias("season"), pl.col("game_id").str.slice(5, 2).cast(pl.Int32).alias("week"))
    s = (s.with_columns(pl.col("season").cast(pl.Int32), pl.col("week").cast(pl.Int32))
         .join(long_.drop("game_id"), on=["player_id", "season", "week"], how="left")
         .with_columns([pl.col(c).fill_null(0) for c in LONGEST])
         .with_columns(pl.col("position").replace_strict(PP.POS_GROUP, default=None).alias("pos"))
         .filter(pl.col("pos").is_not_null()))
    return (s.select("player_id", "season", "week", "team", "opponent_team", "pos", *[e.alias(m) for m, e in stat_map().items()])
            .with_columns((pl.col("season") * 100 + pl.col("week")).alias("t")).sort("t"))


def usage(seasons: list[int]) -> pl.DataFrame:
    """Long form (one row per player-game-market) with usage and factors, for those seasons' history only."""
    stat = stat_map()
    imp = PP.implied_points(seasons).with_columns(pl.col("season").cast(pl.Int32), pl.col("week").cast(pl.Int32))
    return PP.long(PP.features(player_stats(seasons), imp, stat), stat)


def forecast(rows: pl.DataFrame, table: pl.DataFrame, fit: pl.DataFrame, params: dict, market: str, c: float = 1.0):
    """The projection for the given (player_id, season, week, position) rows, and how many had none."""
    p = PP.project(table.filter(pl.col("market") == market), params).select("player_id", "season", "week", "proj")
    j = rows.join(p, on=["player_id", "season", "week"], how="left", maintain_order="left")
    base = dict(fit.filter(pl.col("market") == market).group_by("pos").agg(pl.col("actual").mean()).iter_rows())
    overall = float(fit.filter(pl.col("market") == market)["actual"].mean())
    fill = np.array([base.get(PP.POS_GROUP.get(p_, p_), overall) for p_ in j["position"].to_list()])
    v = j["proj"].to_numpy().astype(float)
    none = np.isnan(v)
    return np.where(none, fill, v * c), int(none.sum())


def recalibration_c(recal: pl.DataFrame, params: dict) -> dict:
    df = E1.add_counts(TN.frame(E1.SEASONS)).filter(pl.col("season").is_in(RECAL_SEASONS))
    out = {}
    for m in E1.ORDER:
        if m in RECORDED_C:
            out[m] = RECORDED_C[m]
            continue
        d, y = E1.rows_of(df, m)
        v, _ = forecast(d.select("player_id", "season", "week", "position"), recal, recal, params, m)
        out[m] = float(min(GRID_C, key=lambda c: float(np.mean((v * c - y) ** 2))))
    return out


def main() -> int:
    recal = usage([2012, 2013, *RECAL_SEASONS])
    recal = recal.filter(pl.col("season").is_in(RECAL_SEASONS))
    params_r = PP.fit(recal)
    c = recalibration_c(recal, params_r)
    print("recalibration c:", c, flush=True)
    by_season = {}
    for s in E1.FORECAST:
        t = usage([s - 2, s - 1, s])
        by_season[s] = (t.filter(pl.col("season") == s), PP.fit(t.filter(pl.col("season") == s - 1)), t.filter(pl.col("season") == s - 1))
    ref = json.loads((ROOT / "data" / "backtests" / "props_all_models_explore.json").read_text())
    out = json.loads(OUT_JSON.read_text()) if OUT_JSON.exists() else {}
    for m in E1.ORDER:
        d = pl.read_parquet(ROOT / "data" / "cache" / "allmodels" / f"{m}.parquet",
                            columns=["player_id", "game_id", "season", "week", "position", "outcome"])
        d = d.filter(pl.col("season").is_in(E1.FORECAST))
        y, season = d["outcome"].to_numpy().astype(float), d["season"].to_numpy()
        preds = {n: np.full(d.height, np.nan) for n in ("P1 projection", "recalibrated projection")}
        missing = 0
        for s, (table, params, fit) in by_season.items():
            te = season == s
            rows = d.filter(pl.col("season") == s).select("player_id", pl.col("season").cast(pl.Int32),
                                                         pl.col("week").cast(pl.Int32), "position")
            preds["P1 projection"][te], miss = forecast(rows, table, fit, params, m)
            preds["recalibrated projection"][te], _ = forecast(rows, table, recal, params_r, m, c[m])
            missing += miss
        res = {}
        for n, v in preds.items():
            assert np.isfinite(v).all(), (m, n)
            per = np.full(len(y), np.nan)
            for s in E1.SCORED:
                past = season < s
                w = AM.fit_wrapper(m, v[past], y[past])
                per[season == s] = AM.score(m, w, v[season == s], y[season == s])
            res[n] = float(per[np.isin(season, E1.SCORED)].mean())
        assert int(np.isin(season, E1.SCORED).sum()) == ref[m]["rows"], m
        out.setdefault(m, {}).update(res)
        out[m]["rows"] = ref[m]["rows"]
        out[m]["no projection, forecasts 2019-2023"] = missing
        print(f"{m}: " + ", ".join(f"{n} {v:.4f}" for n, v in res.items()) + f" (no projection {missing} of {d.height})", flush=True)
    OUT_JSON.write_text(json.dumps(out, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

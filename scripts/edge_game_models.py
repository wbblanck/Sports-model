"""Every spread and total model's pre-game forecast for past games, one table (docs/edge_audit/methodology_v1.md).

    python scripts/edge_game_models.py ratings <nflverse dir>      Elo, Elo + QB, Kalman, NB, TD/FG, shared-TD, ridge rating, market-start Elo,
                                                                    XGBoost margin and the ATS rating, all with their saved settings
    python scripts/edge_game_models.py combine <market-hawk repo> <market-hawk research branch repo>
                                                                    + saved simulator forecasts + Market Hawk's walk-forward forecasts + its research branch
                                                                    -> data/cache/edge_audit/game_models.parquet: model, game_id, season, week, margin, total
<nflverse dir> holds schedules.parquet, injuries.parquet and pbp_<season>.parquet for 1999-2026. Results of games are used only as history here."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).parent))
from nflbet.ats import batch5 as B5, elo as E, kalman as K, rating as A, tdfg as T, xgb as X  # noqa: E402
from nflbet.config import ROOT  # noqa: E402
from nflbet.gamesim import personnel as P  # noqa: E402

BT, OUT = ROOT / "data" / "backtests", ROOT / "data" / "cache" / "edge_audit"
PBP = ["season_type", "qb_dropback", "qb_epa", "passer_player_id", "rusher_player_id", "posteam", "defteam", "game_id", "game_date", "season", "week", "epa", "play_type"]
J = lambda n: json.loads((BT / f"{n}.json").read_text())  # noqa: E731


def ratings(d: str) -> None:
    import batch4
    import xgboost as xgb
    ek, k1, gk, k5 = J("elo_constants"), J("batch1_constants"), J("gamesim_constants"), J("batch5_constants")
    sched = pl.read_parquet(f"{d}/schedules.parquet").filter(pl.col("season") <= 2026)
    games = E.prep(sched)
    lv = E.scoring_level(games)
    out = {}

    def keep(name, r, b):
        r = r.join(lv, on="game_id")
        mh, ma = E.means(r["d"], r["level"], b)
        out[name] = r.select("game_id", pl.Series("margin", mh - ma), pl.Series("total", mh + ma), "d", "level")
    keep("elo", E.run(games, ek["k"], ek["h"], ek["c"]), ek["b"])
    pbp = pl.concat([pl.read_parquet(f"{d}/pbp_{s}.parquet", columns=PBP) for s in range(1999, 2027)], how="diagonal_relaxed")
    qg = P.qb_games(pbp)
    inj = pl.read_parquet(f"{d}/injuries.parquet").filter(pl.col("game_type") == "REG")
    exp = T.expected_starters(sched, qg, inj, E.FRANCHISE, P._day)
    qk = k1["eloqb"]
    for name, src in (("elo_qb_expected_starter", exp), ("elo_qb_actual_starter", sched)):
        qbd = P.qb_delta(src, qg, P.QBRater(qg, gk["personnel"]["replacement"]))
        m = {(g, E.FRANCHISE.get(t, t)): v for g, t, v in zip(qbd["game_id"], qbd["team"], qbd["qb_delta"])}
        keep(name, E.run(games, qk["k"], qk["h"], qk["c"], m, qk["q"]), qk["b"])
    kf, _, _ = K.run(games, k1["kalman"])
    out["kalman"] = kf.select("game_id", pl.col("kalman").alias("margin"))
    r2 = k5["r2"]
    reg = games.filter(pl.col("game_type") == "REG").select("season", "week", "game_id", "home_team", "away_team", "result", "neutral")
    out["ridge_rating"] = B5.ridge_run(reg, r2["h"], r2["lam"], r2["rho"]).rename({"ridge": "margin"})
    close = {g: v for g, v in sched.select("game_id", "spread_line").iter_rows() if v is not None}
    ms = B5.run_market_start(games, ek["k"], ek["h"], ek["c"], ek["b"], dict(lv.select("game_id", "level").iter_rows()), close).join(lv, on="game_id")
    first = set(games.filter(pl.col("week") == 1)["game_id"])                       # week 1 is set from that game's own closing line: no forecast there
    ms = ms.filter(~pl.col("game_id").is_in(list(first)))
    out["elo_market_start"] = ms.select("game_id", pl.Series("margin", B5.fair(ms["d"], ms["level"], ek["b"])))
    del pbp
    s = batch4.build(d, 2026).filter(pl.col("season") >= 2022)            # its training seasons are 2016-2021 and its rounds were chosen on them
    bst = xgb.Booster()
    bst.load_model(str(BT / "batch4_model.json"))
    out["xgb_margin"] = s.select("game_id", pl.Series("margin", bst.predict(xgb.DMatrix(s.select(X.FEATURES).to_numpy().astype(float))).astype(float)))
    ac = J("ats_constants")
    tg = pl.concat([A.team_games([y]) for y in range(2010, 2027)])
    g = sched.filter(pl.col("game_type") == "REG", pl.col("season") >= 2010).select("season", "week", "game_id", "home_team", "away_team", (pl.col("location") == "Neutral").alias("neutral"))
    h = float("inf") if ac["h"] in (None, "inf", float("inf")) else ac["h"]
    f = A.fair(A.with_ratings(g, A.ratings(tg, h, ac["k"], ac["r"])), ac["c"], ac["hfa"])
    out["ats_rating"] = f.select("game_id", pl.col("fair").alias("margin"))
    for n, f in out.items():
        print(n, f.height, "last", f["game_id"].max(), flush=True)
    pl.concat([f.with_columns(pl.lit(n).alias("model")) for n, f in out.items()], how="diagonal").write_parquet(OUT / "game_ratings.parquet")


SIMS = {1: "G2", 2: "G2 + Part A", 3: "G3", 4: "G3 + Part A", 5: "Step C engine", 6: "Step C engine + Part A", 7: "Step C engine, 2025-centered", 8: "Step C engine + Part A, 2025-centered"}


MH_BLENDS = {"blend_rx3": ("ridge_v3", "xgb_v3"), "blend_rx2": ("ridge_v3", "xgb_v2"), "blend_rxe3": ("ridge_v3", "xgb_v3", "elo_v1"),       # shadow_track.COMBOS
             "c1": ("ridge_v3", "xgb_v3", "tabpfn_v2"), "c2": ("xgb_v3", "tabpfn_v2"), "c3": ("ridge_v3", "tabpfn_v2"), "c4": ("xgb_v3", "xgb_v3_huber", "xgb_v3_shallow"),
             "c5": ("ridge_v3", "xgb_v3", "xgb_v3_huber", "xgb_v3_shallow"), "c6": ("ridge_v3", "xgb_v3", "xgb_v3_huber", "xgb_v3_shallow", "tabpfn_v2"),
             "c1w": ("ridge_v3", "xgb_v3", "tabpfn_v2_wk"), "c2w": ("xgb_v3", "tabpfn_v2_wk"), "c3w": ("ridge_v3", "tabpfn_v2_wk"),
             "c6w": ("ridge_v3", "xgb_v3", "xgb_v3_huber", "xgb_v3_shallow", "tabpfn_v2_wk"),
             "blend_oa": ("oa", "xgb_huber_oa"), "blend_rx": ("ridge_v3", "xgb_v3_huber"), "r_lgbm": ("oa_mkt", "lgbm"), "r_tft": ("oa_mkt", "tft_v1"),      # tweaks/eval_*.py
             "r_lgbm_tft": ("oa_mkt", "lgbm", "tft_v1")}


def research(tw: Path) -> list[pl.DataFrame]:
    """The research branch's forecasts: files with columns <model>__margin / <model>__total, and one file per idea, variant and target."""
    P, wide = tw / "data" / "processed", {}
    ids = pl.read_parquet(P / "tweak_table_oa.parquet", columns=["game_id"])["game_id"]
    for name in ("tweak_preds", "tft_preds", *[p.stem for p in sorted(P.glob("tree_*.parquet"))]):
        if (P / f"{name}.parquet").exists():
            d = pl.read_parquet(P / f"{name}.parquet")
            assert d.height == len(ids) and ("game_id" not in d.columns or (d["game_id"] == ids).all()), name
            wide.update({c: pl.DataFrame({"game_id": ids, "v": d[c].cast(pl.Float64)}) for c in d.columns if "__" in c and not c.startswith("__")})
    for p in sorted(P.glob("idea_*.parquet")):
        _, m, *var, t = p.stem.split("_")
        n = "tabpfn_v2" if (m, var) == ("tabpfn", ["base"]) else f"{m} {'_'.join(var)}"
        wide[f"{n}__{t}"] = pl.read_parquet(p).select("game_id", pl.col("p").cast(pl.Float64).alias("v"))
    out = []
    for n in sorted({c.split("__")[0] for c in wide}):   # main's own ridge_v3, xgb_v3 and xgb_v3_huber rows come first
        a, b = (wide.get(f"{n}__{t}") for t in ("margin", "total"))
        if a is None or b is None:
            print("only one target for", n)
            continue
        d = a.rename({"v": "margin"}).join(b.rename({"v": "total"}), on="game_id", how="full", coalesce=True).filter(pl.col("game_id") < "2025")      # its 2026 inputs (day-ahead weather, efficiency) are not saved here
        out.append(d.with_columns(pl.lit("mh " + {"tft": "tft_v1"}.get(n, n)).alias("model")).select("model", "game_id", "margin", "total"))
    return out


def blends(d: pl.DataFrame) -> list[pl.DataFrame]:
    out = []
    for n, parts in MH_BLENDS.items():
        x = d.filter(pl.col("model").is_in(["mh " + p for p in parts])).drop_nulls(["margin", "total"])
        x = x.group_by("game_id").agg(pl.len(), pl.col("margin", "total").mean()).filter(pl.col("len") == len(parts))
        out.append(x.select(pl.lit(f"mh {n}").alias("model"), "game_id", "margin", "total"))
    return out


def bias2(d: pl.DataFrame) -> pl.DataFrame:
    """Market Hawk's bias2 (its tweaks/eval_tweaks.py): ridge_v3 plus its own mean miss over the two seasons before and this season's earlier weeks. Left out of part 1 by
    mistake (no saved file), so it runs with part 2 (docs/edge_audit/amendments.md)."""
    y = pl.read_parquet("/tmp/gm/schedules.parquet").select("game_id", pl.col("result").cast(pl.Float64).alias("_m"), pl.col("total").cast(pl.Float64).alias("_t"))
    x = d.filter(pl.col("model") == "mh ridge_v3", pl.col("game_id") < "2025").select("game_id", "margin", "total").join(y, on="game_id")
    x = x.with_columns(pl.col("game_id").str.slice(0, 4).cast(pl.Int64).alias("s"), pl.col("game_id").str.slice(5, 2).cast(pl.Int64).alias("w"))
    out = []
    for (s, w), g in x.filter(pl.col("s") >= 2015).group_by(["s", "w"], maintain_order=True):
        past = x.filter(pl.col("s") >= s - 2, (pl.col("s") < s) | ((pl.col("s") == s) & (pl.col("w") < w)))
        a, b = past.select((pl.col("_m") - pl.col("margin")).mean().alias("a"), (pl.col("_t") - pl.col("total")).mean().alias("b")).row(0)
        out.append(g.select(pl.lit("mh bias2").alias("model"), "game_id", pl.col("margin") + a, pl.col("total") + b))
    return pl.concat(out)


def average(d: pl.DataFrame) -> pl.DataFrame:
    """The plain average of every model with a forecast, one vote each; needs 10 or more."""
    x = d.group_by("game_id").agg(pl.col("margin").mean(), pl.col("total").mean(), pl.col("margin").count().alias("a"), pl.col("total").count().alias("b"))
    return x.select(pl.lit("average of all models").alias("model"), "game_id", pl.when(pl.col("a") >= 10).then("margin"), pl.when(pl.col("b") >= 10).then("total"))


SLOW = ("tabpfn", "tft")                                  # part 2 of the audit, except the weekly TabPFN whose forecasts were already saved
WITH_SLOW = ("mh bias2", "mh c1", "mh c2", "mh c3", "mh c6", "mh r_tft", "mh r_lgbm_tft")


def part2_model(n: str) -> bool:
    return n in WITH_SLOW or (any(k in n for k in SLOW) and n != "mh tabpfn_v2_wk")


def combine(mh: str, tw: str, part2: str = "") -> None:
    f = [pl.read_parquet(OUT / "game_ratings.parquet").select("model", "game_id", "margin", "total")]

    def add(name, *files):
        d = pl.concat([pl.read_parquet(BT / x) for x in files], how="diagonal_relaxed")
        tot = pl.col("sim_total").cast(pl.Float64) if "sim_total" in d.columns else pl.lit(None, dtype=pl.Float64)
        f.append(d.select(pl.lit(name).alias("model"), "game_id", pl.col("fair").cast(pl.Float64).alias("margin"), tot.alias("total")))
    for k, n in SIMS.items():
        add(f"sim {n}", f"gamesim_close_row{k}.parquet")
    add("sim fair inputs", *[f"gamesim_inputs_fair_{x}.parquet" for x in ("explore", "confirm", "desc2026")])
    for v in ("base", "bundle"):
        add(f"sim special teams {v}", *[f"gamesim_st_{x}_{v}.parquet" for x in ("explore", "confirm", "desc2026")])
        add(f"sim special teams step C {v}", f"gamesim_st_confirm_stepc_{v}.parquet")
    for v in ("fg", "ko", "punt"):
        add(f"sim special teams {v}", f"gamesim_st_confirm_{v}.parquet")
    for v in ("B0", "B0c", "O1c", "P1c", "T1", "T1c", "T2c", "V1c"):
        back = [f"gamesim_tempo_back_{v}.parquet"] if (BT / f"gamesim_tempo_back_{v}.parquet").exists() else []
        add(f"sim tempo {v}", *back, f"gamesim_tempo_confirm_{v}.parquet", f"gamesim_tempo_desc2026_{v}.parquet")
    add("sim week 1", *[f"week1_fair_{x}.parquet" for x in ("explore", "confirm", "desc2026")])
    w = pl.read_parquet(BT / "wintotal_confirm_fair.parquet")
    for c in ("A", "B"):
        f.append(w.select(pl.lit(f"sim win totals {c}").alias("model"), "game_id", pl.col(c).cast(pl.Float64).alias("margin"), pl.lit(None, dtype=pl.Float64).alias("total")))
    g = pl.read_csv(OUT / "game_ridge_v2_forecasts_2018_2026.csv")
    f.append(g.select(pl.lit("ridge_v2 (Sports-model copy)").alias("model"), "game_id", pl.col("pred_margin").alias("margin"), pl.col("pred_total").alias("total")))
    for p in [*sorted((Path(mh) / "data/processed").glob("*.parquet")), *sorted((Path(mh) / "docs/results/experiments/tabpfn_weekly").glob("*.parquet"))]:
        d = pl.read_parquet(p)
        if {"model_id", "pred_margin", "pred_total", "game_id"} <= set(d.columns):
            f.append(d.select(("mh " + pl.col("model_id")).alias("model"), "game_id", pl.col("pred_margin").cast(pl.Float64).alias("margin"), pl.col("pred_total").cast(pl.Float64).alias("total")))
    live = pl.read_csv(Path(tw) / "docs/results/experiments/tabpfn_wk_2026_wk1_13.csv")
    f.append(live.select(pl.lit("mh tabpfn_v2_wk").alias("model"), "game_id", pl.col("pred_margin").alias("margin"), pl.col("pred_total").alias("total")))
    e = pl.read_parquet(Path(mh) / "data/processed/ebm_ngb_predictions.parquet")                    # its features use no 2025 game
    f += [e.select(pl.lit(f"mh {name}").alias("model"), "game_id", pl.col(f"{c}_margin").cast(pl.Float64).alias("margin"), pl.col(f"{c}_total").cast(pl.Float64).alias("total")) for c, name in (("ebm", "ebm"), ("ngb", "ngboost"), ("xgbS", "xgb refitted once a season"))]
    f += research(Path(tw))
    d = pl.concat(f).with_columns(pl.col("margin", "total").fill_nan(None)).filter(pl.col("margin").is_not_null() | pl.col("total").is_not_null())
    d = d.unique(["model", "game_id"], keep="first", maintain_order=True)
    d = pl.concat([d, *blends(d), bias2(d)])
    slow = pl.col("model").map_elements(part2_model, return_dtype=pl.Boolean)
    d = d.filter(slow) if part2 else d.filter(~slow)
    if not part2:
        d = pl.concat([d, average(d.filter(pl.col("model") != "mh constant_v1"))])
    d = d.with_columns(pl.col("game_id").str.slice(0, 4).cast(pl.Int32).alias("season"), pl.col("game_id").str.slice(5, 2).cast(pl.Int32).alias("week"))
    d.write_parquet(OUT / ("game_models_part2.parquet" if part2 else "game_models.parquet"))
    print(d.group_by("model").agg(pl.len(), pl.col("season").min().alias("from"), pl.col("season").max().alias("to"), pl.col("total").is_not_null().sum().alias("totals")).sort("model").write_csv())


if __name__ == "__main__":
    {"ratings": ratings, "combine": combine}[sys.argv[1]](*sys.argv[2:])

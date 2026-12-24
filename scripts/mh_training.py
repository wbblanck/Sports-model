"""Market Hawk's 35 quick models, trained for player props instead of carrying game-score settings (docs/mh_training.md).

    python scripts/mh_training.py inputs <game inputs.parquet> <play-by-play weather.parquet ...>   fills wind and cold from the recorded text
    python scripts/mh_training.py choose            settings picked on 2019-2021 only, every attempt logged
    python scripts/mh_training.py forecast <name> <season ...>      forecasts of those seasons (name: explore | test)
    PYTHONPATH=<xgboost 3.5.0>:src:scripts python scripts/mh_training.py forecast35 <name> <season ...>

What differs from the first port (scripts/allmodels_*.py, unchanged and still used by the frozen paper rules):
  weather   missing wind and temperature come from the play-by-play text
  refits    every week (linear models) or before weeks 1, 5, 9 and 13 (tree models), as Market Hawk itself refits in season
  penalty   ridge penalty from the last three seasons on a finer grid, not from one season on five values
  trees     number of trees per prop type; Huber's bend is set from the stat's own spread and its average put back to the training average
  ratings   Elo, Kalman and Bayes settings from wider grids
  rows      the two combined yardage props also learn from players who mostly do one of the two
  level     where chosen, a count forecast is straightened with a line fitted on its own earlier forecasts
"""
from __future__ import annotations

import json
import os
import sys
import time
from itertools import product
from multiprocessing import get_context

os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np
import polars as pl

from nflbet.config import ROOT

HERE = ROOT / "data" / "cache" / "mh_training"
INPUTS = HERE / "inputs.parquet"
FRAME = ROOT / "data" / "cache" / "edge_audit" / "frame.parquet"
SETTINGS = ROOT / "data" / "backtests" / "mh_training_settings.json"
CHOOSE, CHECK, FIRST = (2019, 2020, 2021), (2022, 2023), 2019
PENALTY = 10.0 ** np.arange(0, 6.01, 0.5)
TREES = (50, 75, 100, 150, 200, 300, 400, 600)
BLOCKS = (1, 5, 9, 13)                                    # tree models are refit before these weeks
ELO = list(product((0.01, 0.02, 0.03, 0.05, 0.07, 0.12, 0.2, 0.3, 0.45), (0.0, 0.01, 0.03, 0.06), (0.0, 0.05, 0.15, 0.35, 0.6)))
KALMAN = list(product((0.0003, 0.001, 0.003, 0.01, 0.03, 0.1, 0.3), (0.02, 0.06, 0.2, 0.6, 2.0, 6.0), (0.5, 0.8, 0.95, 0.99)))
BAYES = list(product((0.03, 0.1, 0.3, 1.0, 3.0, 8.0, 20.0, 60.0), (0.3, 1.0, 3.0, 10.0, 40.0, 150.0, 600.0, 2000.0), (1.0, 2.0, 4.0, 8.0, 17.0, 34.0, np.inf)))
RIDGES = {"ridge_v1": ("v1", ""), "ridge_v2": ("v2", ""), "ridge_v3": ("v3", ""), "ridge_v3_int": ("int", ""), "ridge_v2_open": ("open", ""),
          "win10": ("v3", "win10"), "w6": ("v3", "w6"), "wins": ("v3", "wins"), "oa": ("oa", ""), "mkt": ("mkt", ""), "oa_mkt": ("all", "")}
XGB = dict(max_depth=3, eta=0.03, subsample=0.8, colsample_bytree=0.8, min_child_weight=20, reg_lambda=1.0, tree_method="hist", seed=0, nthread=1)
TREE = {"xgb_v1": ("v1", {}), "xgb_v2": ("v2", {}), "xgb_v3": ("v3", {}), "xgb_v3_shallow": ("v3", dict(max_depth=2)),
        "xgb_v3_deep": ("v3", dict(max_depth=4, eta=0.02)), "xgb_v3_huber": ("v3", "huber"), "xgb_huber_oa": ("oa", "huber"), "lgbm": ("all", "lgbm")}
HUBER35 = {"xgb_v3_huber_35": ("v3", "huber")}
SLOPES = {"10": None, "0.75 sd": 0.75}                    # Market Hawk's bend, or three quarters of the outcome's standard deviation
COMBOS = {"pass_rush_yds": "pass_att", "rush_rec_yds": "rush_att"}
WIND, TEMP = r"(?i)Wind:.*?(\d+)\s*(?:-|to)?\s*\d*\s*mph", r"(?i)Temp:\s*(-?\d+)"


def fill_weather(g: pl.DataFrame, text: pl.DataFrame) -> pl.DataFrame:
    """Wind, wind above 10 and cold of outdoor games without them, read from the play-by-play weather text. Known values stay."""
    t = (g.select("game_id").join(text.unique("game_id"), on="game_id", how="left", maintain_order="left")
         .select(pl.col("weather").str.extract(WIND).cast(pl.Float64).alias("wind"), pl.col("weather").str.extract(TEMP).cast(pl.Float64).alias("temp")))
    new = {"wx_wind": t["wind"], "wx_wind_10": (t["wind"] - 10).clip(0), "wx_cold": (40 - t["temp"]).clip(0)}
    g = g.with_columns([pl.col(c).cast(pl.Float64).fill_nan(None) for c in new])
    return g.with_columns([pl.when((pl.col("wx_outdoor") == 1) & pl.col(c).is_null()).then(v).otherwise(pl.col(c)).alias(c) for c, v in new.items()])


# ------------------------------------------------------------------------------------------ data of one prop type

def load(market: str, last: int) -> dict:
    """The prop type's rows (as the first port), and for the two combined props the wider training rows."""
    import allmodels_explore as E1
    df = pl.read_parquet(FRAME).filter(pl.col("season") <= last)
    g = pl.read_parquet(INPUTS)
    d, y = E1.rows_of(df, market)
    D = {"d": d, "own": pack(E1.blocks(d, market, g), y, d)}
    if market in COMBOS:
        w, _ = E1.rows_of(df, COMBOS[market])
        if market == "rush_rec_yds":
            w = w.filter(pl.col("position") != "QB")
        D["wide"] = pack(E1.blocks(w, market, g), w[f"y_{market}"].fill_null(0).to_numpy().astype(float), w)
    return D


def pack(X: dict, y: np.ndarray, d: pl.DataFrame) -> dict:
    return {"X": X, "y": np.asarray(y, float), "season": d["season"].to_numpy(), "week": d["week"].to_numpy(), "position": d["position"].to_numpy()}


# ------------------------------------------------------------------------------------------ linear models

class Ridge:
    """Market Hawk's steps (median fill with "was missing" columns, standardize, ridge) with the running sums kept, so that a refit
    on a few more weeks is cheap. Medians and scales are those of the seasons before the forecast season."""

    def __init__(self, X, y, w):
        fin = np.where(np.isfinite(X), X, np.nan)
        keep = ~np.isnan(fin).all(0)
        self.med = np.zeros(X.shape[1])
        self.med[keep] = np.nanmedian(fin[:, keep], axis=0)
        self.ind = np.isnan(fin).any(0)
        A = self._fill(X)
        self.mu, self.sd = A.mean(0), A.std(0)
        self.sd[self.sd == 0] = 1.0
        k = A.shape[1]
        self.sw, self.sy, self.sx, self.sxx, self.sxy = 0.0, 0.0, np.zeros(k), np.zeros((k, k)), np.zeros(k)
        self.add(X, y, w)

    def _fill(self, X):
        nan = ~np.isfinite(X)
        return np.hstack([np.where(nan, self.med, X), nan[:, self.ind].astype(float)])

    def scale(self, X):
        return (self._fill(X) - self.mu) / self.sd

    def add(self, X, y, w):
        Z = self.scale(X)
        ZW = Z * w[:, None]
        self.sw += w.sum()
        self.sy += float(w @ y)
        self.sx += ZW.sum(0)
        self.sxx += ZW.T @ Z
        self.sxy += ZW.T @ y

    def predict(self, X, penalties) -> np.ndarray:
        """(rows, penalties)"""
        C = self.sxx - np.outer(self.sx, self.sx) / self.sw
        c = self.sxy - self.sx * self.sy / self.sw
        lam, V = np.linalg.eigh(C)
        B = V @ ((V.T @ c)[:, None] / (np.maximum(lam, 0)[:, None] + np.asarray(penalties)))
        return self.sy / self.sw + (self.scale(X) - self.sx / self.sw) @ B


def linear(train: dict, test: dict, key: str, kind: str, s: int, memo: dict, weekly: bool = True) -> tuple[np.ndarray, float]:
    """One linear model's forecasts of season s: penalty with the lowest error over the three seasons before, refit each week."""
    X, y, season, week = train["X"][key].astype(float), train["y"], train["season"], train["week"]
    Xt, yt, st = test["X"][key].astype(float), test["y"], test["season"]

    def start(t):
        a = season < t
        if kind == "win10":
            a &= season >= t - 10
        w = 0.5 ** ((t - season) / 6.0) if kind == "w6" else np.ones(len(y))
        clip = np.quantile(y[a], [0.01, 0.99]) if kind == "wins" else (-np.inf, np.inf)
        return Ridge(X[a], np.clip(y[a], *clip), w[a]), w, clip

    for t in (s - 1, s - 2, s - 3):
        if t not in memo:
            P = start(t)[0].predict(Xt[st == t], PENALTY)
            memo[t] = (((P - yt[st == t][:, None]) ** 2).sum(0), int((st == t).sum()))
    tried = sum(memo[t][0] for t in (s - 1, s - 2, s - 3)) / sum(memo[t][1] for t in (s - 1, s - 2, s - 3))
    best = PENALTY[int(tried.argmin())]
    model, w, clip = start(s)
    te = np.flatnonzero(st == s)
    if not weekly:
        return model.predict(Xt[te], [best])[:, 0], best
    out = np.empty(len(te))
    done = 0
    for wk in np.unique(test["week"][te]):
        new = (season == s) & (week > done) & (week < wk)
        if new.any():
            model.add(X[new], np.clip(y[new], *clip), w[new])
        done = wk - 1
        k = test["week"][te] == wk
        out[k] = model.predict(Xt[te[k]], [best])[:, 0]
    return out, best


# ------------------------------------------------------------------------------------------ tree models

def grow(X, y, kind, slope: str | None, trees: int):
    """Returns predict(X, number of trees). A Huber model aims below the average of a lopsided stat, so its average is put back."""
    if kind == "lgbm":
        from lightgbm import LGBMRegressor
        m = LGBMRegressor(n_estimators=trees, learning_rate=0.03, num_leaves=4, min_child_samples=100, subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
                          reg_lambda=1.0, random_state=0, n_jobs=1, verbose=-1).fit(X, y)
        return lambda Z, n: m.predict(Z, num_iteration=n)
    import xgboost as xgb
    p = dict(XGB, base_score=float(y.mean()))
    if kind == "huber":
        p |= dict(objective="reg:pseudohubererror", huber_slope=10.0 if SLOPES[slope] is None else SLOPES[slope] * float(y.std()))
    else:
        p |= kind
    own = xgb.DMatrix(X)
    m = xgb.train(p, xgb.DMatrix(X, y), trees)
    f = lambda D, n: m.predict(D, iteration_range=(0, n))
    if kind == "huber":
        return lambda Z, n: f(xgb.DMatrix(Z), n) * float(y.mean() / f(own, n).mean())
    return lambda Z, n: f(xgb.DMatrix(Z), n)


def forest(train: dict, test: dict, key: str, kind, s: int, set_: dict) -> np.ndarray:
    X, y, season, week = train["X"][key].astype(np.float32), train["y"], train["season"], train["week"]
    te = np.flatnonzero(test["season"] == s)
    out = np.full(len(te), np.nan)
    for lo, hi in zip(BLOCKS, (*BLOCKS[1:], 99)):
        k = (test["week"][te] >= lo) & (test["week"][te] < hi)
        if k.any():
            a = (season < s) | ((season == s) & (week < lo))
            out[k] = grow(X[a], y[a], kind, set_.get("slope"), set_["trees"])(test["X"][key][te[k]].astype(np.float32), set_["trees"])
    return out


# ------------------------------------------------------------------------------------------ choosing settings on 2019-2021

def choose_trees(D: dict, rows: str, names: dict) -> dict:
    out = {}
    tr, te = D[rows], D["own"]
    for n, (key, kind) in names.items():
        tried = []
        for slope in (SLOPES if kind == "huber" else (None,)):
            miss, rows_n = np.zeros(len(TREES)), 0
            for s in CHOOSE:
                a, b = tr["season"] < s, te["season"] == s
                f = grow(tr["X"][key][a].astype(np.float32), tr["y"][a], kind, slope, max(TREES))
                Z = te["X"][key][b].astype(np.float32)
                miss += [((f(Z, t) - te["y"][b]) ** 2).sum() for t in TREES]
                rows_n += int(b.sum())
            tried += [{"trees": t, **({"slope": slope} if slope else {}), "mse": round(float(v / rows_n), 6)} for t, v in zip(TREES, miss)]
        best = min(tried, key=lambda r: r["mse"])
        out[n] = {"chosen": {k: v for k, v in best.items() if k != "mse"}, "tried": tried}
    return out


def ratings(market: str, last: int, chosen: dict | None = None) -> tuple[dict, dict]:
    """Elo, Kalman and Bayes on every game played; settings from `chosen`, or picked on 2019-2021."""
    import allmodels_explore as E1
    import allmodels_explore2 as E2
    import allmodels_lib as AM
    df = pl.read_parquet(FRAME).filter(pl.col("season") <= last)
    sd, sy = E1.rows_of(df, market)
    sample = sd.select("player_id", "game_id", "season", "week", "position").with_columns(pl.Series("outcome", sy))
    d, y = E2.history(df, market, sample)
    at = sample.select("player_id", "game_id").join(d.select("player_id", "game_id").with_row_index("i"), on=["player_id", "game_id"], how="left",
                                                    maintain_order="left")["i"].to_numpy()
    game, season, player, opp = (d[c].to_numpy() for c in ("game_id", "season", "player_id", "opponent"))
    week = season * 100 + d["week"].to_numpy()
    use, prior = np.ones(d.height, bool), E2.priors(d, sample)
    pick = np.isin(sample["season"].to_numpy(), CHOOSE)
    runs = {"elo_v1": (ELO, lambda g: AM.elo_means(game, season, player, opp, y, use, prior, *g)),
            "kalman_gs_v1": (KALMAN, lambda g: AM.kalman_means(game, season, player, y, use, prior, *g, 1.0)[0]),
            "bayes_od_v1": (BAYES, lambda g: AM.bayes_means(week, player, opp, y, use, prior, FIRST * 100, *g))}
    preds, log = {}, {}
    for n, (grid, run) in runs.items():
        if chosen is None:
            tried = [[[str(v) if v == np.inf else v for v in g], round(float(((sy[pick] - run(g)[at][pick]) ** 2).mean()), 6)] for g in grid]
            log[n] = {"chosen": min(tried, key=lambda t: t[1])[0], "tried": tried}
        else:
            preds[n] = run([float(v) for v in chosen[n]["chosen"]])[at]
    return preds, log


def choose_one(job: tuple) -> tuple:
    market, part = job
    t0 = time.time()
    if part == "ratings":
        return market, part, ratings(market, max(CHOOSE))[1], time.time() - t0
    D = load(market, max(CHOOSE))
    assert D["own"]["season"].max() == max(CHOOSE)
    if part == "huber35":
        rows = json.loads(SETTINGS.read_text())[market]["rows"]["trees"]
        return market, part, choose_trees(D, rows, HUBER35), time.time() - t0
    rows, log = {"linear": "own", "trees": "own"}, {}
    if market in COMBOS:                                    # which rows to learn from, by the error of ridge_v3 and of xgb_v3
        for kind in rows:
            miss = {}
            for r in ("own", "wide"):
                if kind == "linear":
                    memo = {}
                    miss[r] = float(np.mean(np.concatenate([(linear(D[r], D["own"], "v3", "", s, memo, False)[0] - D["own"]["y"][D["own"]["season"] == s]) ** 2 for s in CHOOSE])))
                else:
                    miss[r] = min(t["mse"] for t in choose_trees(D, r, {"xgb_v3": TREE["xgb_v3"]})["xgb_v3"]["tried"])
            rows[kind], log[kind] = min(miss, key=miss.get), miss
    return market, part, {"rows": rows, "rows_tried": log, **choose_trees(D, rows["trees"], TREE)}, time.time() - t0


# ------------------------------------------------------------------------------------------ forecasts

def straighten(f: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    """Line through earlier forecasts and outcomes; slope held between 0 and 2."""
    b = float(np.clip(np.cov(f, y, bias=True)[0, 1] / max(f.var(), 1e-12), 0, 2))
    return float(y.mean() - b * f.mean()), b


def forecast_one(job: tuple) -> str:
    """Forecasts of one season's rows from the single models; blends, stacks and the level step are made by `finish`."""
    market, s, name, which = job
    set_ = json.loads(SETTINGS.read_text())[market]
    D = load(market, s)
    te = D["own"]["season"] == s
    out = {}
    if which == "35":
        out["xgb_v3_huber_35"] = forest(D[set_["rows"]["trees"]], D["own"], "v3", "huber", s, set_["xgb_v3_huber_35"]["chosen"])
    else:
        out["constant_v1"] = weekly_mean(D["own"], s)
        memo: dict = {}
        for n, (key, kind) in RIDGES.items():
            out[n], _ = linear(D[set_["rows"]["linear"]], D["own"], key, kind, s, memo.setdefault((key, kind), {}))
        for n, (key, kind) in TREE.items():
            out[n] = forest(D[set_["rows"]["trees"]], D["own"], key, kind, s, set_[n]["chosen"])
        r, _ = ratings(market, s, set_)
        out |= {n: v[te] for n, v in r.items()}
    keys = D["d"].filter(pl.Series(te)).select("player_id", "game_id", "season", "week", "position")
    f = HERE / name / f"{market}_{s}{'_35' if which == '35' else ''}.parquet"
    f.parent.mkdir(parents=True, exist_ok=True)
    keys.with_columns(pl.Series("outcome", D["own"]["y"][te]), *[pl.Series(n, np.asarray(v, float)) for n, v in out.items()]).write_parquet(f)
    return f.name


def weekly_mean(o: dict, s: int) -> np.ndarray:
    """constant_v1: the position's average so far."""
    import allmodels_lib as AM
    te = np.flatnonzero(o["season"] == s)
    out = np.empty(len(te))
    for wk in np.unique(o["week"][te]):
        a, k = (o["season"] < s) | ((o["season"] == s) & (o["week"] < wk)), o["week"][te] == wk
        out[k] = AM.position_mean(o["y"][a], o["position"][a], o["position"][te[k]])
    return out


def finish(d: pl.DataFrame) -> pl.DataFrame:
    """Adds the models made of other models' forecasts. d: one prop type, every season from 2019."""
    import allmodels_explore as E1
    import allmodels_explore2 as E2
    import allmodels_lib as AM
    season, y = d["season"].to_numpy(), d["outcome"].to_numpy()
    have = {n: d[n].to_numpy() for n in d.columns if n not in ("player_id", "game_id", "season", "week", "position", "outcome")}
    new = {n: np.mean([have[p] for p in parts], axis=0) for n, parts in E2.BLENDS.items()}
    new["blend_oa"] = (have["oa"] + have["xgb_huber_oa"]) / 2
    new["r_lgbm"] = (have["oa_mkt"] + have["lgbm"]) / 2
    F = np.column_stack([have[p] for p in E2.STACK])
    stack, bias = np.full(d.height, np.nan), np.full(d.height, np.nan)
    for s in np.unique(season):
        past, te = season < s, season == s
        stack[te] = F[te] @ AM.simplex_weights(F[past], y[past]) if past.any() else F[te].mean(1)
        bias[te] = E1.bias2(d, y, np.where(season <= s, have["ridge_v3"], np.nan), int(s))
    return d.with_columns([pl.Series(n, v) for n, v in (new | {"stack_v2": stack, "bias2": bias}).items()])


def pool(jobs: list, work, n: int = 4):
    with get_context("spawn").Pool(n) as p:
        yield from p.imap_unordered(work, jobs, chunksize=1)


HEAVY = ("tds", "rec", "rec_yds", "long_rec", "rush_att", "rush_yds", "long_rush", "rush_rec_yds", "pass_att", "pass_cmp", "pass_yds", "pass_td", "pass_int", "long_cmp", "pass_rush_yds")


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    HERE.mkdir(parents=True, exist_ok=True)
    stage, rest = sys.argv[1], sys.argv[2:]
    if stage == "inputs":
        g = pl.read_parquet(rest[0])
        t = pl.concat([pl.read_parquet(f, columns=["game_id", "weather"]).group_by("game_id").agg(pl.col("weather").drop_nulls().first()) for f in rest[1:]])
        out = fill_weather(g, t.group_by("game_id").agg(pl.col("weather").drop_nulls().last()))
        gap = lambda x: x.filter((pl.col("wx_outdoor") == 1) & pl.col("wx_wind").cast(pl.Float64).fill_nan(None).is_null()).group_by("season").len().sort("season").rows()
        print("outdoor games without wind before", gap(g), "after", gap(out))
        out.write_parquet(INPUTS)
    elif stage == "choose":
        got = json.loads(SETTINGS.read_text()) if SETTINGS.exists() else {}
        jobs = [(m, "huber35") for m in HEAVY] if rest == ["huber35"] else [(m, p) for m in HEAVY for p in ("trees", "ratings")]
        for m, p, r, secs in pool(jobs, choose_one):
            got.setdefault(m, {}).update(r)
            SETTINGS.write_text(json.dumps(got, separators=(",", ":")) + "\n")
            print(f"{m} {p} ({secs:.0f} s): " + "; ".join(f"{k} {v['chosen']}" for k, v in r.items() if isinstance(v, dict) and "chosen" in v), r.get("rows", ""), flush=True)
    elif stage in ("forecast", "forecast35"):
        which = "35" if stage == "forecast35" else "all"
        if which == "35":
            import xgboost
            assert xgboost.__version__ == "3.5.0", xgboost.__version__
        t0 = time.time()
        for f in pool([(m, int(s), rest[0], which) for m in HEAVY for s in rest[1:]], forecast_one):
            print(f"{f} ({time.time() - t0:.0f} s)", flush=True)
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

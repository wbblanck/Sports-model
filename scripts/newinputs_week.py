"""TabFM and the target depth and red-zone versions of the prop models for one coming week, for the dashboard's All models
page. Display only and untested for any bet: no price is read, no side is chosen and no paper record reads these files.

It runs the weekly stages of scripts/edge_week.py unchanged, in a folder of its own, with the 22 columns added
(scripts/newinputs.py) and the models that had frozen settings refitted the way the test refitted them
(docs/props_newinputs_preregistration.md).

  python scripts/newinputs_week.py past                      once: the 2019-2025 forecasts with the columns (spreads and levels)
  python scripts/newinputs_week.py past35                    the same for xgb_v3_huber_35 (xgboost 3.5.0)
  python scripts/newinputs_week.py setup 2026 17 <folder>    <folder>: that week's data/cache/edge_week files
  python scripts/newinputs_week.py refit 2026 17 B-1.1       and B-1.2
  python scripts/newinputs_week.py stage 2026 17 mh|mh35|b11|b12|arms R-props-1|arms CatBoost
  python scripts/newinputs_week.py tprops1 2026 17
  python scripts/newinputs_week.py tabfm 2026 17 [SECONDS]
  python scripts/newinputs_week.py save 2026 17

mh and past run under xgboost 3.4.1 (PYTHONPATH=/tmp/xgb341:src:scripts), as the weekly stages do."""
from __future__ import annotations

import os
import sys

WHAT = sys.argv[1] if len(sys.argv) > 1 else ""
# the engine reads its version when first imported: the week's stages run under B-1.2 (as edge_week.py runs them), a refit under its own
os.environ["ENGINE_B_VERSION"] = sys.argv[4] if WHAT == "refit" else "B-1.2"
os.environ.setdefault("OMP_NUM_THREADS", "1")

import datetime as dt
import hashlib
import json
import pickle
import shutil
import time
import warnings
from pathlib import Path

import numpy as np
import polars as pl

import newinputs as NI
from nflbet.config import ROOT
from nflbet.engine.data import nflverse as N

warnings.filterwarnings("ignore")
HERE = ROOT / "data" / "cache" / "newinputs_week"
PAST = HERE / "past"                                              # data/cache/... as the weekly mh stage reads it
FOUR = ("pass_att", "pass_yds", "rush_att", "rush_yds")
NO_INPUTS = ("constant_v1", "elo_v1", "kalman_gs_v1", "bayes_od_v1")   # they read no inputs, so the columns change nothing
TAG = " + new inputs"
AVERAGE = "average of every quick model" + TAG


def week_dir(season: int, week: int) -> Path:
    return HERE / f"{season}_w{week:02d}"


def past(only35: bool) -> None:
    """The models' own forecasts of 2019-2025 with the columns: the week's level and spread are set from their misses."""
    import props_newinputs_fast as F
    import xgboost
    assert xgboost.__version__ == ("3.5.0" if only35 else "3.4.1"), xgboost.__version__
    NI.patch(pl.read_parquet(ROOT / "data" / "cache" / "newinputs.parquet"))
    import allmodels_test as AT
    F.KEEP = {}
    saved = Path(F.SAVED) / "mh" if not only35 else Path(F.SAVED).parent
    out = PAST / ("data/cache/allmodels" if only35 else "allmodels_test/mh")
    out.mkdir(parents=True, exist_ok=True)
    for m in AT.MARKETS:
        if (out / f"{m}.parquet").exists():
            continue
        t0 = time.time()
        (F.h35 if only35 else F.mh)(m, "with")
        keys, preds = F.KEEP.pop(m)
        old = pl.read_parquet(saved / f"{m}.parquet")
        new = keys.with_columns([pl.Series(n, v) for n, v in preds.items() if n not in NO_INPUTS])
        cols = [c for c in new.columns if c not in ("player_id", "game_id")]
        j = old.join(new, on=["player_id", "game_id"], how="left", suffix="_new", maintain_order="left")
        j = j.with_columns([pl.coalesce(f"{c}_new", c).alias(c) for c in cols if c in old.columns])
        j.drop([f"{c}_new" for c in cols if c in old.columns]).write_parquet(out / f"{m}.parquet")
        print(f"past{'35' if only35 else ''} {m}: {len(cols)} models ({time.time() - t0:.0f} s)", flush=True)
    print("DONE", flush=True)


def setup(season: int, week: int, source: Path) -> None:
    """A folder of its own with the week's inputs linked in, and the new columns of every row built from them."""
    W = week_dir(season, week)
    (W / str(season) / "scores").mkdir(parents=True, exist_ok=True)
    for f in ("engine", "frame.parquet", "mh_game_inputs.parquet", "lines.parquet", "players.parquet", "info.json",
              f"game_ridge_v2_forecasts_2018_{season}.csv"):
        if (source / f).exists() and not (W / f).exists():
            (W / f).symlink_to((source / f).resolve())
    N.DIR = W / "engine"
    NI.build().write_parquet(W / "newinputs.parquet")
    print("setup", W, pl.read_parquet(W / "newinputs.parquet").height, "rows")


def use(season: int, week: int) -> Path:
    """Point the warehouse at the week's inputs and add the columns."""
    W = week_dir(season, week)
    N.DIR = W / "engine"
    NI.patch(pl.read_parquet(W / "newinputs.parquet"))
    return W


def refit(season: int, week: int, version: str) -> None:
    """Engine B with the columns: fit on 2018-2021, tails on 2022-2023, its frozen correlations, as in the test."""
    import engine_b_events_explore as EV
    import engine_b_tune as T
    from nflbet.engine.challenger import model as M
    assert M.VERSION == version
    W = use(season, week)
    P = M.fit_tails(M.fit(T.load(T.FIT)), T.load((2022, 2023)))
    P["rho"] = EV.load_params(version)["rho"]
    P["list_share"] = True if version == "B-1.1" else P.get("list_share")      # B-1.1 as it runs live (edge_chances.b11)
    with open(W / f"params_{version}.pkl", "wb") as f:
        pickle.dump(P, f)
    print("refit", version)


def stage(season: int, week: int, name: list[str]) -> None:
    import edge_week as EW
    import engine_b_events_explore as EV
    W = use(season, week)
    EW.work = lambda s, w: W
    if name[0] in ("b11", "b12"):
        def params(version: str) -> dict:
            with open(W / f"params_{version}.pkl", "rb") as f:          # this script's own file, written by refit above
                return pickle.load(f)
        EV.load_params = params
    if name[0] in ("mh", "mh35"):
        import edge_chances as EC
        EC.ROOT = PAST                                               # mh35 reads <root>/data/cache/allmodels
        keep = EC.setup

        def setup_(era):
            out = keep(era)
            out[1].SRC = PAST / "allmodels_test"                     # mh reads <SRC>/mh
            return out
        EC.setup = setup_
    EW.stage(season, week, name)


def chances(keys: pl.DataFrame, market: str, model: str, cdf: np.ndarray, lines: pl.DataFrame) -> pl.DataFrame:
    """Each model's chance of going over each of the week's lines, from a [rows, k] cdf."""
    j = keys.select("player_id", "game_id").with_row_index("_i").join(lines.filter(pl.col("market") == market), on=["player_id", "game_id"], how="inner")
    at = np.clip(np.floor(j["line"].to_numpy()).astype(int), 0, cdf.shape[1] - 1)
    p = np.clip(1 - cdf[j["_i"].to_numpy(), at], 0.0, 1.0)
    return j.select(pl.lit(market).alias("market"), "game_id", "player_id", "line", pl.lit(model).alias("model"), pl.Series("p", p))


def tprops1(season: int, week: int) -> None:
    """T-props-1: its frozen context rows with the columns beside them (as in the test), forecasting the week's rows."""
    import engine_b_tune as T
    import props_ml_explore as E
    from nflbet.propsml import arms as A
    W = use(season, week)
    frozen = np.load(ROOT / "data" / "backtests" / "props_tabpfn_T-props-1_context.npz")
    fit, new = T.load(T.FIT), T.load((season,)).filter(pl.col("week") == week)
    lines, out, k = pl.read_parquet(W / "lines.parquet"), [], len(NI.NAMES)
    for m in FOUR:
        _, Xf, yf = E.prep(fit, m)
        ctx = A.context_rows(len(yf))
        gap = np.abs(Xf[ctx, :-k].astype("float32") - frozen[f"{m}|X"].astype("float32")).max(1)
        assert (gap > 1e-5).sum() <= 5 and np.allclose(yf[ctx], frozen[f"{m}|y"]), (m, "context rows differ")
        rows, X, _ = E.prep(new, m)
        t = A.TabPFNDist()
        t.model.memory_saving_mode = False
        t.model.fit(np.column_stack([frozen[f"{m}|X"], Xf[ctx, -k:]]), frozen[f"{m}|y"])
        out.append(chances(rows, m, "T-props-1", t.cdf(X, T.KMAX[m]), lines))
        print(f"T-props-1 {m}: {rows.height} rows", flush=True)
    pl.concat(out).write_parquet(W / str(season) / "scores" / "tprops1.parquet")


def tabfm_rows(season: int, week: int, W: Path) -> None:
    """The week's TabFM input rows with and without the columns. Context rows and fold files are the saved ones."""
    import allmodels_explore as E1
    import arms_events_explore as AE
    import engine_b_events_explore as EV
    import engine_b_tune as T
    import props_tabfm as P
    from nflbet.engine.challenger import model as M
    from nflbet.propsml import b12 as B
    test6 = T.load((season,)).filter(pl.col("week") == week)
    E1.SEASONS = tuple(range(2012, season + 1))
    EV.SCORED = tuple(range(2022, season + 1))                 # every season the frame holds after the fit ones
    df = EV.frame("B-1.2")
    for arm, saved in (("without", ROOT / "data" / "cache" / "tabfm"), ("with", ROOT / "data" / "cache" / "tabfm_nx")):
        NI.unpatch()
        if arm == "with":
            NI.patch(pl.read_parquet(W / "newinputs.parquet"))
        d_ = W / f"tabfm_{arm}"
        for sub in ("explore", "week"):
            (d_ / sub).mkdir(parents=True, exist_ok=True)
        for f in [*saved.glob("folds_*.npz"), *(saved / "explore").glob("rows_*.npz")]:
            to = d_ / f.relative_to(saved)
            if not to.exists():
                to.symlink_to(f)
        for m in P.MARKETS:
            if m in P.SIX:
                d, Xt, yt = B.prep(test6, m)
            else:
                d, _ = E1.rows_of(df.filter(pl.col("season") == season, pl.col("week") == week), m)
                d = d.filter((pl.col("listed") == 1) & pl.col("played"))
                Xt, yt = AE.inputs(d, m, True), d[AE.outcome(m)].to_numpy().astype(float)
            with np.load(saved / "explore" / f"rows_{m}.npz") as z:
                assert Xt.shape[1] == z["X"].shape[1], (arm, m, "columns differ", Xt.shape[1], z["X"].shape[1])
            np.savez(d_ / "week" / f"rows_{m}.npz", Xt=Xt.astype("float32"), yt=yt, player=d["player_id"].to_numpy().astype(str),
                     game=d["game_id"].to_numpy().astype(str))
        print("tabfm rows", arm, flush=True)


def tabfm(season: int, week: int, budget: float) -> None:
    import props_tabfm as P
    W = week_dir(season, week)
    N.DIR = W / "engine"
    if not (W / "tabfm_with" / "week" / f"rows_{P.MARKETS[-1]}.npz").exists():
        tabfm_rows(season, week, W)
    arms = {m: v["arm"] for m, v in P.frozen()["markets"].items()}
    lines, t0 = pl.read_parquet(W / "lines.parquet"), time.time()
    for arm, label in (("without", "TabFM"), ("with", "TabFM" + TAG)):
        P.CACHE = W / f"tabfm_{arm}"
        if not P.stage_run("week", budget - (time.time() - t0), P.MARKETS, arms):
            print("MORE LEFT: run the same command again", flush=True)
            return
        out = []
        for m in P.MARKETS:
            r = P.rows("week", m)
            keys = pl.DataFrame({"player_id": r["player"], "game_id": r["game"]})
            out.append(chances(keys, m, label, P.arm_cdfs("week", m, [arms[m]])[arms[m]], lines))
        pl.concat(out).write_parquet(W / str(season) / "scores" / f"tabfm_{arm}.parquet")
    print("DONE", flush=True)


def gathered(season: int, week: int) -> pl.DataFrame:
    """Every new chance of the week, each model under the name the page will show."""
    W, cols = week_dir(season, week), ["model", "market", "game_id", "player_id", "line", "p"]
    files = sorted((W / str(season) / "scores").glob("*.parquet"))
    d = pl.concat([pl.read_parquet(f).select(cols).with_columns(pl.col("p").cast(pl.Float64), pl.col("line").cast(pl.Float64)) for f in files])
    d = d.filter(~pl.col("model").is_in(NO_INPUTS), pl.col("p").is_finite(), pl.col("game_id").str.starts_with(f"{season}_{week:02d}_"))
    d = d.with_columns(pl.when(pl.col("model").str.starts_with("TabFM")).then(pl.col("model")).otherwise(pl.col("model") + TAG).alias("model"))
    assert d.unique(cols[:5]).height == d.height and d["p"].is_between(0, 1).all()
    return d


def save(season: int, week: int) -> None:
    import edge_week as EW
    import nflreadpy as nr
    from model_forecasts import HOME, KEY, WHO, own_line
    W, home = week_dir(season, week), HOME / f"{season}_w{week:02d}"
    src = json.loads((home / "manifest.json").read_text())
    d = gathered(season, week)
    quick = d.filter(~pl.col("model").str.starts_with("TabFM"), ~pl.col("model").str.starts_with("T-props"))
    avg = EW.average(quick).select(*KEY, pl.col("p_average").alias("p"), pl.lit(AVERAGE).alias("model"))
    out = own_line(pl.concat([d.select(*KEY, "p", "model"), avg.with_columns(pl.col("line").cast(pl.Float64))]))
    assert out.height == out.unique(WHO).height
    shown = pl.read_parquet(home / "forecasts.parquet").select("market", "game_id", "player_id").unique()
    out = out.join(shown, on=["market", "game_id", "player_id"], how="semi")          # one page, one list of players
    missing = shown.join(out.select("market", "game_id", "player_id").unique(), on=["market", "game_id", "player_id"], how="anti")
    ro = (nr.load_rosters_weekly([season]).filter(pl.col("week") < week, pl.col("gsis_id").is_not_null()).sort("week").group_by("gsis_id")
          .agg(pl.col("full_name").last(), pl.col("team").last()).rename({"gsis_id": "player_id", "full_name": "player_name"}))
    out = out.join(ro, on="player_id", how="left").with_columns(pl.col("value").round(3).cast(pl.Float32))
    f = home / "newinputs.parquet"
    out.write_parquet(f, compression="zstd", compression_level=19)
    models = sorted(d["model"].unique().to_list())
    (home / "newinputs.json").write_text(json.dumps({"season": season, "week": week, "saved_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                                                     "injuries": json.loads((W / "info.json").read_text())["injury_file"], "beside": src["sha256"], "models": models,
                                                     "average_of": quick["model"].n_unique(), "players_without": missing.height, "rows": out.height,
                                                     "sha256": hashlib.sha256(f.read_bytes()).hexdigest()}, indent=1) + "\n")
    print(out.group_by("model").len().sort("model"), out.height, f"{f.stat().st_size / 1e3:.0f} KB", "players with no new forecast:", missing.height)


def main() -> int:
    if WHAT in ("past", "past35"):
        past(WHAT == "past35")
        return 0
    season, week, rest = int(sys.argv[2]), int(sys.argv[3]), sys.argv[4:]
    {"setup": lambda: setup(season, week, Path(rest[0])), "refit": lambda: refit(season, week, rest[0]), "stage": lambda: stage(season, week, rest),
     "tprops1": lambda: tprops1(season, week), "tabfm": lambda: tabfm(season, week, float(rest[0]) if rest else 1e9),
     "save": lambda: save(season, week)}[WHAT]()
    return 0


if __name__ == "__main__":
    sys.exit(main())

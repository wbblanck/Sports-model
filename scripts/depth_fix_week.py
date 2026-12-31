"""The depth chart fix for the All models page (docs/full_games_result.md): where a listed starting quarterback is ruled out, the next one up counts as
the starter. Made beside the week's saved files, which stay as they are; no paper record reads this file and no price is read.

Only the models that were tested with the fix: the 35 quick Market Hawk models (every prop type), and B-1.2, R-props-1 and CatBoost (passing and rushing
attempts and yards). Each is refitted on past seasons with the ranks counted the same way.

Run after mh_training_week.py save for the same week, before the week's first kickoff:
    python scripts/depth_fix_week.py frame 2026 17       the quick models' table with quarterback ranks counted over the pregame list
    python scripts/depth_fix_week.py quick 2026 17       the 34 quick models on it (xgboost 3.4.1)
    PYTHONPATH=<xgboost 3.5.0>:src:scripts python scripts/depth_fix_week.py quick35 2026 17
    python scripts/depth_fix_week.py engine 2026 17      B-1.2, R-props-1 and CatBoost
    python scripts/depth_fix_week.py save 2026 17 <by_model.parquet>     depthfix.parquet and depthfix.json (the same by_model as mh_training_week.py)
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import shutil
import sys
import time
from multiprocessing import get_context

if len(sys.argv) > 1 and sys.argv[1] == "engine":
    os.environ["ENGINE_B_VERSION"] = "B-1.2"                              # before the model is imported
os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np
import polars as pl

import mh_training as T
import mh_training_week as MW
from nflbet.engine.data import nflverse as N
from nflbet.engine.features import full_games as FG

WHO = ["market", "game_id", "player_id", "model"]
MARKETS = ("pass_att", "pass_yds", "rush_att", "rush_yds")                # the tested markets of B-1.2, R-props-1 and CatBoost
OTHERS = ("B-1.2", "R-props-1", "CatBoost")


def listed(W) -> pl.DataFrame:
    """The week's own tables: every season's pregame lists, the coming week's without the players ruled out."""
    return pl.read_parquet(W / "engine" / "features" / "player_game_b12.parquet").filter(pl.col("listed") == 1)


def moved(season: int, week: int) -> list[dict]:
    """Quarterbacks of the coming week who are number 1 only because of the fix."""
    W = MW.home(season, week)
    d = listed(W).filter(pl.col("season") == season, pl.col("week") == week)
    new = FG.listed_rank(d, d).filter(pl.col("position") == "QB", pl.col("depth_rank") == 1)
    up = new.join(d.select("player_id", "game_id", pl.col("depth_rank").alias("was")), on=["player_id", "game_id"]).filter(pl.col("was") != 1)
    names = pl.read_parquet(W / "engine" / "players" / "all.parquet").select(pl.col("gsis_id").alias("player_id"), "display_name")
    return up.join(names, on="player_id", how="left").select("player_id", "game_id", "team", pl.col("display_name").alias("name")).sort("game_id", "team").to_dicts()


def frame(season: int, week: int) -> None:
    W = MW.home(season, week)
    shutil.rmtree(W / "depth_fix", ignore_errors=True)                   # nothing made from an earlier build of the week may be saved
    (W / "depth_fix").mkdir()
    d = pl.read_parquet(W / "frame.parquet")
    out = FG.listed_rank(d, listed(W))
    out.write_parquet(W / "frame_depth.parquet")
    print("rows with a new rank:", int((out["depth_rank"] != d["depth_rank"]).sum()), "starters moved up this week:", [x["name"] for x in moved(season, week)])


def point(season: int, week: int):
    W = MW.patch(season, week)
    T.FRAME, T.HERE = W / "frame_depth.parquet", W / "depth_fix"
    T.HERE.mkdir(exist_ok=True)
    return W


def quick_one(job: tuple) -> str:
    season, week, market, which = job
    point(season, week)
    return T.forecast_one((market, season, "week", which))


def quick(season: int, week: int, which: str) -> None:
    import xgboost
    assert xgboost.__version__ == ("3.5.0" if which == "35" else "3.4.1"), xgboost.__version__       # the version each was tested with
    t0 = time.time()
    with get_context("spawn").Pool(int(os.environ.get("WORKERS", 4))) as p:
        for f in p.imap_unordered(quick_one, [(season, week, m, which) for m in T.HEAVY], chunksize=1):
            print(f"{f} ({time.time() - t0:.0f} s)", flush=True)


def engine(season: int, week: int) -> None:
    """B-1.2 (refitted as the confirm did: fit seasons, tail scales on the tune seasons), R-props-1 and CatBoost, chances at every line."""
    import arms_events_explore as AE
    import edge_week as EW
    import engine_b_tune as TB
    import full_games_explore as E
    from nflbet.engine import baselines as BL
    from nflbet.engine.challenger import design as D, model as M
    assert M.VERSION == "B-1.2"
    W = MW.home(season, week)
    N.DIR = W / "engine"
    pw, tg = E.inputs(range(2010, season + 1))
    fit, tune = E.frame("B-1.2", "D", E.FIT, pw, tg), E.frame("B-1.2", "D", E.TUNE, pw, tg)
    new = E.frame("B-1.2", "D", (season,), pw, tg).filter(pl.col("week") == week)
    P = M.fit_tails(M.fit(fit), tune)
    out = []
    for i, market in enumerate(MARKETS):
        rows = new.filter(pl.Series(M.sample(new, market)))
        a = fit.filter(pl.Series(M.sample(fit, market, True)))
        col = BL.MARKETS[market][0]
        X = lambda f: D.matrix(f, M.VOLUME[market], False, True)[0]
        lines = np.arange(*EW.GRID[market]) + 0.5
        draws = M.simulate(P, rows, market, E.SIMS, np.random.default_rng([season, week, i]))
        chance = {"B-1.2": np.stack([(draws > x).mean(axis=1) for x in lines], axis=1)}
        for model in ("R-props-1", "CatBoost"):
            cdf = AE.forecast(model, X(a), a[col].to_numpy().astype(float), a["season"].to_numpy(), X(rows), TB.KMAX[market])
            chance[model] = 1 - cdf[:, (lines - 0.5).astype(int)]
        keys = rows.select("game_id", "player_id")
        for model, p in chance.items():
            for j, x in enumerate(lines):
                out.append(keys.with_columns(pl.lit(model).alias("model"), pl.lit(market).alias("market"), pl.lit(x).alias("line"), pl.Series("p", np.clip(p[:, j], 0.0, 1.0))))
        print(market, rows.height, flush=True)
    (W / "depth_fix").mkdir(exist_ok=True)
    pl.concat(out).write_parquet(W / "depth_fix" / "engine.parquet")


def chances(season: int, week: int, by_model: str, markets=T.HEAVY) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    """The chances at every line behind the page: the quick Market Hawk models with the fix, the fixed ones of the other three, and every other quick model with those in place."""
    import edge_week as EW
    import mh_training_eval as V
    from model_forecasts import KEY
    W = MW.home(season, week)
    span = lambda m: [0.5] if m == "tds" else [x + 0.5 for x in range(*(MW.GRID | EW.GRID)[m])]
    d = pl.concat([MW.chances(season, week, m, span(m), False, W / "depth_fix") for m in markets]).select(*KEY, "p", "model")
    d = d.filter(pl.col("model").is_in(V.MODELS))
    rest = pl.read_parquet(by_model).select(d.columns).filter(pl.col("market").is_in(markets), ~pl.col("model").is_in(V.MODELS), ~pl.col("model").str.starts_with("T-props")).cast({"p": pl.Float64})
    new = pl.read_parquet(W / "depth_fix" / "engine.parquet").select(d.columns).cast(dict(d.schema))
    fixed = new.join(rest.select(*KEY, "model"), on=[*KEY, "model"], how="semi")
    # every player and line these models had in the saved files gets the fixed number, so no one is left on the old one unsaid
    old = rest.filter(pl.col("model").is_in(OTHERS), pl.col("market").is_in(MARKETS))
    games = set(pl.read_parquet(W / "frame.parquet").filter(pl.col("season") == season, pl.col("week") == week)["game_id"])
    assert old.height and set(old["game_id"]) <= games, "by_model is not this week's"
    assert fixed.height == old.height, f"{old.height - fixed.height} saved chances have no fixed one"
    return d, fixed, pl.concat([rest.join(fixed.select(*KEY, "model"), on=[*KEY, "model"], how="anti"), fixed.cast(dict(rest.schema))])


def pieces(season: int, week: int, by_model: str) -> pl.DataFrame:
    """Every changed model's own line, and the average of every quick model with them in place of the saved ones. Built as mh_training_week.save builds its file."""
    import edge_week as EW
    from model_forecasts import KEY, own_line
    d, fixed, rest = chances(season, week, by_model)
    avg = EW.average(pl.concat([d, rest])).select(*KEY, pl.col("p_average").alias("p"), pl.lit(MW.AVERAGE).alias("model"))
    return own_line(pl.concat([d, fixed, avg.cast(dict(d.schema))]))


def save(season: int, week: int, by_model: str) -> None:
    from model_forecasts import HOME
    W, out_dir = MW.home(season, week), HOME / f"{season}_w{week:02d}"
    assert (out_dir / "retrained.parquet").exists(), "run mh_training_week.py save first"
    built = max((W / f).stat().st_mtime for f in ("frame.parquet", "engine/features/player_game_b12.parquet"))
    made = [W / "frame_depth.parquet", W / "depth_fix" / "engine.parquet", *(W / "depth_fix" / "week" / f"{m}_{season}{t}.parquet" for m in T.HEAVY for t in ("", "_35"))]
    stale = [f.name for f in made if not f.exists() or f.stat().st_mtime < built]
    assert not stale, f"missing or older than the week's tables, run the steps again: {stale[:5]}"
    out = pieces(season, week, by_model)
    assert out.height == out.unique(WHO).height
    old = pl.read_parquet(out_dir / "forecasts.parquet")
    names = old.select("game_id", "player_id", "player_name", "team").unique(["game_id", "player_id"])
    re = pl.read_parquet(out_dir / "retrained.parquet")
    for (market, model), x in out.group_by("market", "model"):             # one page, one list of players
        who = [f.filter(pl.col("market") == market, pl.col("model") == model).select("game_id", "player_id") for f in (old, re)]
        a = set((who[0] if who[0].height else who[1]).iter_rows())         # the retrained file alone has the longest plays
        if a:
            b = set(x.select("game_id", "player_id").iter_rows())
            assert a == b, f"{market} {model}: the saved and fixed files differ by {len(a ^ b)} players"
    out = out.join(names, on=["game_id", "player_id"], how="left").with_columns(pl.col("value").round(3).cast(pl.Float32))
    assert out["player_name"].null_count() == 0
    f = out_dir / "depthfix.parquet"
    out.write_parquet(f, compression="zstd", compression_level=19)
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    (out_dir / "depthfix.json").write_text(json.dumps({"season": season, "week": week, "saved_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                                                       "beside": {p: sha(out_dir / p) for p in ("forecasts.parquet", "retrained.parquet") if (out_dir / p).exists()},
                                                       "models": sorted(out["model"].unique().to_list()), "starters": moved(season, week), "rows": out.height, "sha256": sha(f)}, indent=1) + "\n")
    print(out.group_by("market").len().sort("market"), out.height, f"{f.stat().st_size / 1e3:.0f} KB", moved(season, week))


def main() -> int:
    if len(sys.argv) < 4:
        print(__doc__)
        return 2
    what, season, week, rest = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4:]
    {"frame": lambda: frame(season, week), "quick": lambda: quick(season, week, "all"), "quick35": lambda: quick(season, week, "35"),
     "engine": lambda: engine(season, week), "save": lambda: save(season, week, rest[0])}[what]()
    return 0


if __name__ == "__main__":
    sys.exit(main())

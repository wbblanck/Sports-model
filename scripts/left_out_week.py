"""The tested passing models' forecasts for expected starters the All models page leaves out (docs/left_out_starters_result.md), for a coming week.

Same code as the test (scripts/left_out_starters.py), on the week's own tables. Works in data/cache/left_out_week/<season>_w<week>/. Display only: no paper record
reads it. Run after backup_fix_week.py sims, before the week's first kickoff of these starters:
    python scripts/left_out_week.py build 2026 18
    XGB341=<xgboost 3.4.1> python scripts/left_out_week.py quick 2026 18                          (this Python has xgboost 3.5.0)
    ENGINE_B_VERSION=B-1.2 python scripts/left_out_week.py stage 2026 18 <b11|b12|bg12|a10|proj|R-props-1|CatBoost>      each of the seven
    python scripts/left_out_week.py check 2026 18 <by_model.parquet>                              everyone else's forecasts must be the ones on the page
Then backup_fix_week.py save, which reads chances.parquet from there.
"""
from __future__ import annotations

import json
import os
import sys
from multiprocessing import get_context

os.environ.setdefault("OMP_NUM_THREADS", "1")

import polars as pl

import left_out_starters as S
from mh_training_week import AVERAGE
from nflbet.config import ROOT
from nflbet.engine.data import nflverse as N

COLS = [*S.COLS]
XGB = {"xgb_v1", "xgb_v2", "xgb_v3", "xgb_v3_shallow", "xgb_v3_deep", "xgb_v3_huber", "xgb_huber_oa", "blend_rx", "blend_rx2", "blend_rx3", "blend_rxe3", "blend_oa", "c4", "c5", "stack_v2", "stack_eq_v2"}


def point(season: int, week: int):
    """left_out_starters works on the week from here on, in this process."""
    S.W = ROOT / "data" / "cache" / "edge_week" / f"{season}_w{week:02d}"
    S.LO = ROOT / "data" / "cache" / "left_out_week" / f"{season}_w{week:02d}"
    S.QUICK, S.SEASONS, S.LAST = S.LO / "quick", (season,), week
    return S.W


def build(season: int, week: int) -> None:
    import full_games_explore as E
    from nflbet.engine import baselines as BL
    from nflbet.engine.features import build as B, full_games as FG
    W = point(season, week)
    N.DIR = W / "engine"
    now = [pl.col("season") == season, pl.col("week") == week]
    names = json.loads((W / "backup_fix" / "starters.json").read_text())["starters"]
    pw, tg = E.inputs(range(2010, season + 1))
    d = {r: E.frame(r, "D6", (season,), pw, tg).filter(*now) for r in ("B-1.1", "B-1.2")}
    x = d["B-1.2"].filter(pl.col("player_id").is_in([r["player_id"] for r in names]))
    bare = x.drop([c for c in x.columns if c.startswith("all_p_")])        # eligible() then reads the windows without the short games
    s = x.filter(~BL.eligible(x, "pass_att") & BL.eligible(bare, "pass_att")).select("player_id", "game_id", "season", "week", "team", *S.OUTCOME.values()).sort("game_id", "team")
    S.LO.mkdir(parents=True, exist_ok=True)
    s.write_parquet(S.LO / "starts.parquet")
    test = s.select("player_id", "game_id")
    print("left out by the page, and with enough passes in games of half the snaps or more:", [r["name"] for r in names if r["player_id"] in test["player_id"]])
    fr = pl.read_parquet(W / "frame_depth.parquet")
    ys, keep = [c for c in fr.columns if c.startswith("y_")], [c for c in fr.columns if c.startswith("h_")]
    q = fr.filter(pl.col("player_id").is_in(test["player_id"].implode())).join(FG.counts(pw, tg.select("game_id", "team", "kickoff"), "K6"), on=["player_id", "game_id"], how="left").with_columns((pl.col("played") & pl.col("counts").fill_null(True)).alias("played"))
    h = B._windows(q.select("player_id", "game_id", "season", "kickoff", "played", *ys), ["player_id"], ys, "h_").select("player_id", "game_id", *keep).join(test, on=["player_id", "game_id"], how="semi")
    assert h.height == s.height
    (S.LO / "engine" / "features").mkdir(parents=True, exist_ok=True)
    for t in (W / "engine").iterdir():
        if t.name != "features" and not (S.LO / "engine" / t.name).exists():
            (S.LO / "engine" / t.name).symlink_to(t.resolve())
    for r, f in (("B-1.1", "player_game.parquet"), ("B-1.2", "player_game_b12.parquet")):
        old = pl.read_parquet(W / "engine" / "features" / f)
        new = d[r].join(test, on=["player_id", "game_id"], how="semi").select(old.columns)
        assert new.height == s.height
        S.swap(old, new).write_parquet(S.LO / "engine" / "features" / f)
    mine = d["B-1.1"].join(test, on=["player_id", "game_id"], how="semi")
    out = S.swap(S.swap(fr, mine.select([c for c in mine.columns if c in fr.columns and not c.startswith("y_")])), h)
    assert out.select(ys).equals(fr.select(ys))
    for f in ("frame.parquet", f"frame_{season}.parquet"):
        out.write_parquet(S.LO / f)
    for f in ("mh_training_inputs.parquet", "mh_game_inputs.parquet", "game_ridge_v2_forecasts_2018_2026.csv"):
        if not (S.LO / f).exists():
            (S.LO / f).symlink_to((W / f).resolve())
    usual = fr.filter(*now)
    who = pl.concat([test, usual.filter(BL.eligible(usual, "pass_att")).select("player_id", "game_id")]).with_columns(pl.lit(season, pl.Int64).alias("season"), pl.lit(week, pl.Int64).alias("week"))
    pl.concat([who.with_columns(pl.lit(m).alias("market")).join(pl.DataFrame({"line": [x + 0.5 for x in range(*S.GRID[m])]}), how="cross") for m in S.MARKETS]).write_parquet(S.LO / "lines.parquet")


def quick_one(job: tuple) -> str:
    point(*job[0])
    return S.quick_one(job[1])


def chances_one(job: tuple) -> pl.DataFrame:
    point(*job[0])
    return S.chances_one(job[1])


def quick(season: int, week: int) -> None:
    at = (season, week)
    with get_context("spawn").Pool(4, maxtasksperchild=1) as p:
        print(p.map(quick_one, [(at, (m, season, w)) for w in ("all", "35") for m in S.MARKETS], chunksize=1))
        pl.concat(p.map(chances_one, [(at, (m, season)) for m in S.MARKETS], chunksize=1)).select(COLS).write_parquet(S.LO / "chances_quick.parquet")


def stage(season: int, week: int, name: str) -> None:
    import edge_week as EW
    patch = EW.patch
    EW.patch = lambda *a: patch(season, week)                             # left_out_starters.stage asks for the week its own test ran in
    S.stage("2026", "arms", name) if name in ("R-props-1", "CatBoost") else S.stage("2026", name, str(season) if name == "proj" else "")


def check(season: int, week: int, by_model: str) -> None:
    """Everyone else must come out as on the page; then the left-out starters' chances are kept."""
    W, k = S.W, ["player_id", "game_id"]
    test = S.starts().select(k)
    made = pl.concat([pl.read_parquet(f).select(COLS) for f in sorted((S.LO / "swapped" / "2026" / "scores").glob("*.parquet"))])
    hawk = pl.read_parquet(S.LO / "chances_quick.parquet")
    saved = pl.read_parquet(by_model).select(COLS)
    g = S.gap(made.join(test, on=k, how="anti"), saved)
    print(g)
    assert g.height == 8 and (g.filter(pl.col("model").is_in(["A-1.0", "CatBoost", "R-props-1", "P1 projection", "recalibrated projection"]))["largest"] < 0.02).all() and (g["largest"] < 0.05).all()
    import depth_fix_week as DF
    page, _, _ = DF.chances(season, week, by_model, S.MARKETS)
    h = S.gap(hawk.join(test, on=k, how="anti"), page.select(COLS))
    print("the 35 Market Hawk models:", h.height, "compared", h["compared"].sum(), "largest difference", h["largest"].max())
    # week 17 of 2026: the page's XGBoost models but xgb_v3_huber_35 were made with 3.5.0, not the tested 3.4.1. They and the blends made with them differ there
    off = h.filter(pl.col("largest") > 1e-9)
    print(off)
    assert h.height == 35 and (off.height == 0 or ((season, week) == (2026, 17) and set(off["model"]) <= XGB))
    d = pl.concat([hawk, made]).join(test, on=k, how="semi")
    n = d.group_by("market", "player_id").agg(pl.col("model").n_unique()).sort("market", "player_id")
    print(n)
    assert (n["model"] >= 42).all() and d.unique(COLS[:-1]).height == d.height
    avg = S.together(d).select(pl.lit(AVERAGE).alias("model"), *COLS[1:])
    pl.concat([d, avg]).write_parquet(S.LO / "chances.parquet")


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    at = (int(sys.argv[2]), int(sys.argv[3]))
    point(*at)
    {"build": build, "quick": quick, "stage": stage, "check": check}[sys.argv[1]](*at, *sys.argv[4:])

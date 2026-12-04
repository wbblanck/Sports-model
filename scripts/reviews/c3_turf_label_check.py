"""Review check C3: the turf indicator in src/nflbet/props/pbp_columns.py treats the 2021 label 'grass ' (trailing space, 93 games) and
the empty label '' (6 games in 2022, 35 in 2023) as turf. The registered definition says X = 1 only if the surface is recorded and is not
grass. This script (a) counts the mislabeled rows by season and (b) reruns ONLY the three E tests with the registered definition
(strip spaces; blank = not recorded = 0), same training/confirm seasons, same code otherwise. Descriptive sensitivity, not a replacement for
the registered result; the registered confirm data have now been read twice for these three tests, so no verdict is taken from this.
Usage: PYTHONPATH=src python scripts/reviews/c3_turf_label_check.py"""
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).parents[1]))
import pbp_columns_eval as E  # noqa: E402

from nflbet import config  # noqa: E402
from nflbet.props import pbp_columns as B, player_proj as M, pressure as P  # noqa: E402

import nflreadpy as nfl  # noqa: E402

s = nfl.load_schedules(seasons=list(range(2018, 2024))).filter(pl.col("game_type") == "REG")
lab = s.with_columns(pl.when(pl.col("surface") == "").then(pl.lit("blank")).when(pl.col("surface") == "grass ").then(pl.lit("grass_trailing_space"))
                     .otherwise(pl.lit("ok")).alias("lab"))
cnt = {int(k): v for k, v in lab.filter(pl.col("lab") != "ok").group_by("season").agg(pl.len()).iter_rows()}
print("mislabeled games by season (as turf in the registered code):", cnt)
orig_turf = B.turf


def fixed_turf(sched):
    sc = sched.with_columns(pl.col("surface").str.strip_chars().replace("", None).alias("surface"))
    return orig_turf(sc)


res = {}
for name, fn in (("registered code", orig_turf), ("registered definition", fixed_turf)):
    B.turf = fn
    x, meta = E.rows([E.BURN, *E.TRAIN, *E.CONFIRM])
    params = M.fit(x.filter(pl.col("season").is_in(E.TRAIN)))
    x = M.project(x.filter(pl.col("season").is_in(E.TRAIN + E.CONFIRM)), params)
    res[name] = {"turf_share": meta["turf_share"], "turf_missing_surface": meta["turf_missing_surface"]}
    for tid in ("E:pass_yds", "E:rush_yds", "E:rec_yds"):
        g, m, key = B.TESTS[tid]
        par = B.fit(x.filter(pl.col("market") == m, pl.col("season").is_in(E.TRAIN)), key)
        z = x.filter(pl.col("market") == m, pl.col("season").is_in(E.CONFIRM))
        a_, p_ = z["actual"].to_numpy().astype(float), z["proj"].to_numpy().astype(float)
        diff = (B.adjust(z, key, par) - a_) ** 2 - (p_ - a_) ** 2
        bs = P.cluster_boot(diff, (z["season"] * 100 + z["week"]).to_numpy())
        a, _ = B.log_terms(z, key)
        # centered version (level-bias control): same e, X minus its training mean
        tr = x.filter(pl.col("market") == m, pl.col("season").is_in(E.TRAIN))
        adjc = p_ * np.exp(par[0] * (a - B.log_terms(tr, key)[0].mean()))
        res[name][tid] = {"e": par[0], "diff": float(diff.mean()), "p": P.boot_p(bs), "diff_centered": float(np.mean((adjc - a_) ** 2 - (p_ - a_) ** 2)),
                          "share_X1_confirm": float(a.mean())}
        print(name, tid, res[name][tid])
    print(name, {k: v for k, v in res[name].items() if not k.startswith("E:")})
json.dump({"mislabeled_by_season": cnt, "res": res}, open(config.ROOT / "data" / "backtests" / "review_c3_turf_label_check.json", "w"), indent=1)

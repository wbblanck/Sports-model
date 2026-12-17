"""nfelohfa walk-forward test (docs/nfelohfa_walkforward_preregistration.md).

  python scripts/nfelohfa_walkforward.py check   <cache> <external>   known answers 3-7 on real data (reads 2016-2020 outcomes
                                                                      and the published file; nothing from the confirm samples)
  python scripts/nfelohfa_walkforward.py explore <cache> [<external>] scores 2016-2021, picks lambda; writes explore json
  python scripts/nfelohfa_walkforward.py freeze  <cache> [<external>] fits the confirm folds, writes the frozen json
  python scripts/nfelohfa_walkforward.py score   <cache> [<external>] scores confirm A and B once, writes the results json

<cache> is the frozen nflverse snapshot (schedules.parquet); <external> holds the clones of greerreNFL/nfelohfa and
greerreNFL/nfeloqb (read at run time, never committed).
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

from nflbet import config
from nflbet.ats import elo as E, hfa_wf as H

BT = config.ROOT / "data" / "backtests"
A_SEASONS, B_SEASONS = list(range(2010, 2016)), list(range(2022, 2026))
EXPLORE = list(range(2016, 2022))


def load(cache):
    sched = pl.read_parquet(f"{cache}/schedules.parquet").filter(pl.col("season") <= 2025)
    return sched, json.loads((BT / "elo_constants.json").read_text())


def qbelo_frame(sched, ext):
    """nfelo's qbelo rating margin per regular-season game, joined on season, week and franchise-mapped team pair."""
    q = pl.read_csv(f"{ext}/nfeloqb/qb_elos.csv", infer_schema_length=20000).filter(
        (pl.col("season").is_between(1999, 2025)) & (pl.col("game_type") == "REG"))
    fm = lambda c: pl.col(c).replace(E.FRANCHISE)  # noqa: E731
    q = q.with_columns(fm("team1").alias("t1"), fm("team2").alias("t2"), pl.col("week").cast(pl.Int64).alias("wk"))
    q = q.with_columns(pl.min_horizontal("t1", "t2").alias("lo"), pl.max_horizontal("t1", "t2").alias("hi"))
    s = sched.filter(pl.col("game_type") == "REG").with_columns(fm("home_team").alias("ht"), fm("away_team").alias("at"))
    s = s.with_columns(pl.min_horizontal("ht", "at").alias("lo"), pl.max_horizontal("ht", "at").alias("hi"), pl.col("week").cast(pl.Int64).alias("wk"))
    j = s.join(q, on=["season", "wk", "lo", "hi"], how="left", suffix="_q")
    cover = j.filter(pl.col("qbelo1_pre").is_not_null()).height / j.height
    home1 = (j["t1"] == j["ht"]).to_numpy()
    r1 = ((j["qbelo1_pre"] + j["qb1_adj"].fill_null(0) - 1505) / 25).to_numpy()
    r2 = ((j["qbelo2_pre"] + j["qb2_adj"].fill_null(0) - 1505) / 25).to_numpy()
    rh, ra = np.where(home1, r1, r2), np.where(home1, r2, r1)
    out = j.select("game_id").with_columns(pl.Series("mq", rh - ra))
    return out, cover, float(home1[~np.isnan(rh)].mean())


def check(cache, ext):
    sched, consts = load(cache)
    out = {}
    # 3: surface strings (flags raises on anything outside the list); gametime is Eastern
    fl = H.flags(sched)
    out["flags_rows"] = fl.height
    west = sched.filter((pl.col("game_type") == "REG") & pl.col("season").is_between(2010, 2019)
                        & (pl.col("home_team").is_in(["SF", "SEA", "LAC", "SD", "OAK", "LV"]) | ((pl.col("home_team") == "LA") & (pl.col("season") >= 2016)))
                        & pl.col("gametime").is_not_null())
    out["west_home_late_share"] = float((west["gametime"] >= "16:00").mean())
    out["west_home_n"] = west.height
    # 5: sign of spread_line (outcomes 2016-2020)
    x = sched.filter((pl.col("game_type") == "REG") & pl.col("season").is_between(2016, 2020) & pl.col("result").is_not_null() & pl.col("spread_line").is_not_null())
    out["spread_result_corr_2016_2020"] = float(np.corrcoef(x["spread_line"], x["result"])[0, 1])
    # 4 + 6: reproduce the published file on 2015-2019
    qf, cover, home1 = qbelo_frame(sched, ext)
    out["qbelo_join_cover"], out["qbelo_team1_is_home_share"] = cover, home1
    pub = pl.read_csv(f"{ext}/nfelohfa/estimated_hfa.csv")
    fm = lambda c: pl.col(c).replace(E.FRANCHISE)  # noqa: E731
    pub = pub.with_columns(fm("home_team").alias("ht"), fm("away_team").alias("at"))
    s = E.prep(sched).select("game_id", "season", "week", "game_type", "home_team", "away_team", "result", "neutral", "spread_line").join(qf, on="game_id")
    s = s.join(fl, on="game_id").with_columns((pl.col("result") - pl.col("mq")).alias("e"), (pl.col("season") * 100 + pl.col("week")).alias("cl"))
    fr = s.filter((pl.col("game_type") == "REG") & ~pl.col("neutral") & (pl.col("season") != 2020) & (pl.col("season") <= 2019)
                  & pl.col("mq").is_not_null()).sort("season", "week", "game_id")
    y, wi = H.week_series(fr)
    pb = H.PUB_BASE
    roll = H.base_path(y, pb["level"], pb["level_weeks"], pb["reg_weeks"], pb["kick_in"])[wi]
    fr = fr.with_columns(pl.Series("base", roll))
    w = np.array([H.PUB_WEIGHTS[k] for k in H.FLAGS])
    fr = fr.with_columns(pl.Series("adj", roll * H.bliss(fr.select(H.FLAGS).to_numpy().astype(float), w)))
    pj = pub.select("season", "week", pl.col("ht").alias("home_team"), pl.col("at").alias("away_team"), "hfa_base", "hfa_adj", *H.FLAGS)
    j = fr.join(pj, on=["season", "week", "home_team", "away_team"], how="inner", suffix="_p").filter(pl.col("season") >= 2015)
    out["repro_n"] = j.height
    out["repro_max_abs_base"] = float((j["base"] - j["hfa_base"]).abs().max())
    out["repro_max_abs_adj"] = float((j["adj"] - j["hfa_adj"]).abs().max())
    out["repro_mean_abs_adj"] = float((j["adj"] - j["hfa_adj"]).abs().mean())
    out["flag_agreement"] = {k: float((j[k] == j[k + "_p"]).mean()) for k in H.FLAGS}
    out["ok_base"] = out["repro_max_abs_base"] <= 0.005
    out["ok_adj"] = out["repro_max_abs_adj"] <= 0.005
    (BT / "nfelohfa_wf_check.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    cmd, cache = sys.argv[1], sys.argv[2]
    ext = sys.argv[3] if len(sys.argv) > 3 else None
    {"check": lambda: check(cache, ext)}[cmd]()

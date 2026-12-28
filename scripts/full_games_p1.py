"""Exploration of docs/full_games_preregistration.md with the weighted projection (props/player_proj.py, P1 and D1) on
2022-2023: squared error on the rows Engine B was scored on, each rule against K0.

    python scripts/full_games_p1.py [seasons]"""
from __future__ import annotations

import sys

import numpy as np
import polars as pl

from nflbet.engine.data import nflverse as N
from nflbet.engine.features import full_games as FG
from nflbet.props import player_proj as P
import full_games_explore as E
import full_games_sim as FS

MARKETS = FS.MARKETS


def projections(st: pl.DataFrame, imp: pl.DataFrame, params: dict, rule: str, pw: pl.DataFrame, expected: pl.DataFrame) -> pl.DataFrame:
    """P.features and P.project, with the rule's games left out of the player's weighted mean for the rows it applies to."""
    f = P.features(st, imp)
    if rule != "K0":
        d = st.with_columns(FS.dropped(st, rule, pw).alias("_drop"))
        u = d.with_columns(*[pl.when("_drop").then(None).otherwise(pl.col(m).cast(pl.Float64)).ewm_mean(half_life=P.HALF_LIFE, ignore_nulls=True)
                             .forward_fill().shift(1).over("player_id").alias(f"n_{m}") for m in MARKETS]).select("player_id", "t", *[f"n_{m}" for m in MARKETS])
        f = f.join(u, on=["player_id", "t"], how="left", maintain_order="left")
        who = FG.RULES[rule][2]
        if who == "expected_qb":
            f = f.join(expected.with_columns(pl.lit(True).alias("_use")), on=["player_id", "season", "week"], how="left", maintain_order="left")
        elif who == "now_starter":
            pct = pw.select("player_id", "season", "week", "offense_pct").unique(["player_id", "season", "week"]).with_columns((pl.col("season") * 100 + pl.col("week")).alias("t")).sort("t")
            pct = pct.with_columns(pl.col("offense_pct").rolling_mean(3, min_samples=1).shift(1).over("player_id").alias("recent"))
            f = f.join(pct.select("player_id", "t", (pl.col("recent") >= 0.5).alias("_use")), on=["player_id", "t"], how="left", maintain_order="left")
        else:
            f = f.with_columns((pl.col("pos") == "QB" if who == "qb" else pl.lit(True)).alias("_use"))
        f = f.with_columns([pl.when(pl.col("_use").fill_null(False) & pl.col(f"n_{m}").is_not_null()).then(pl.col(f"n_{m}")).otherwise(pl.col(f"u_{m}")).alias(f"u_{m}") for m in MARKETS])
    return P.project(P.long(f), params)


def main() -> int:
    seasons = [int(x) for x in sys.argv[1:]] or [2022, 2023]
    rules = list(FS.RULES)
    pw, _ = E.inputs(range(2010, max(seasons) + 1))
    listed = pl.read_parquet(N.DIR / "features" / E.TABLE["B-1.2"]).filter(pl.col("listed") == 1)
    expected = FG.expected_qbs(listed).join(listed.select("player_id", "game_id", "season", "week"), on=["player_id", "game_id"]).select("player_id", "season", "week")
    expected = expected.with_columns(pl.col("season").cast(pl.Int32), pl.col("week").cast(pl.Int32))
    rows = pl.read_parquet(E.OUT / "B-1.1__K0.parquet").select("market", "player_id", "season", "week").with_columns(pl.col("season").cast(pl.Int32), pl.col("week").cast(pl.Int32))
    hist = range(min(seasons) - 3, max(seasons) + 1)
    st, imp = P.stats(list(hist)), P.implied_points(list(hist))
    st = st.with_columns(pl.col("season").cast(pl.Int32), pl.col("week").cast(pl.Int32))
    imp = imp.with_columns(pl.col("season").cast(pl.Int32), pl.col("week").cast(pl.Int32))
    params = P.fit(P.long(P.features(st, imp)).filter(pl.col("season") == min(seasons) - 1))
    res = []
    for rule in rules:
        j = projections(st, imp, params, rule, pw, expected).join(rows, on=["market", "player_id", "season", "week"], how="semi")
        res.append(j.select(pl.lit(rule).alias("rule"), "market", "player_id", "season", "week", ((pl.col("proj") - pl.col("actual")) ** 2).alias("se"), "proj"))
    t = pl.concat(res)
    key = ["market", "player_id", "season", "week"]
    j = t.join(t.filter(pl.col("rule") == "K0").select(*key, pl.col("se").alias("k0"), pl.col("proj").alias("m0")), on=key)
    per = j.group_by("rule", "market").agg((pl.col("se").mean() / pl.col("k0").mean()).alias("ratio"), ((pl.col("proj") - pl.col("m0")).abs() > 0.05 * pl.col("m0")).sum().alias("moved"), pl.len().alias("rows"))
    pl.Config.set_tbl_rows(60)
    print(per.sort("market", "rule"))
    print(per.group_by("rule").agg(pl.col("ratio").mean().alias("score")).sort("score"))
    t.write_parquet(E.OUT / "sim" / "p1_rows.parquet")
    return 0


if __name__ == "__main__":
    sys.exit(main())

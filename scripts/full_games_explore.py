"""Exploration of docs/full_games_preregistration.md: each rule scored with Engine B on 2022-2023 only.

    python scripts/full_games_explore.py score B-1.1 K0      one rule, one recipe (writes its rows' CRPS)
    python scripts/full_games_explore.py table               the scores of every run saved so far

Reads data/cache/engine/features/player_game{,_b12}.parquet (engine_feature_check.py, engine_b12_features.py)."""
from __future__ import annotations

import os
import sys

if len(sys.argv) > 2 and sys.argv[1] == "score":
    os.environ["ENGINE_B_VERSION"] = sys.argv[2]        # before the model is imported

import numpy as np
import polars as pl

from nflbet.config import ROOT
from nflbet.engine import baselines as BL, scoring as S
from nflbet.engine.data import nflverse as N, player_week as PW
from nflbet.engine.features import facts as F, full_games as FG

OUT = ROOT / "data" / "cache" / "full_games"
FIT, TUNE, SIMS = (2018, 2019, 2020, 2021), (2022, 2023), 4000
TABLE = {"B-1.1": "player_game.parquet", "B-1.2": "player_game_b12.parquet"}
OUTCOMES = ["attempts", "completions", "passing_yards", "carries", "rushing_yards", "targets", "receptions", "receiving_yards"]


def inputs(seasons) -> tuple[pl.DataFrame, pl.DataFrame]:
    """(player-week table, team-game facts): what the windows are built from."""
    import engine_feature_check as FC
    raw = FC.load(list(seasons))
    pw, _ = PW.build(raw["stats"], raw["snaps"], N.read("players"))
    return pw, F.team_game(raw["stats"], raw["pbp"], F.games(N.read("schedules")), F.scores(raw["sched"]))


def frame(recipe: str, rule: str, seasons, pw: pl.DataFrame, tg: pl.DataFrame) -> pl.DataFrame:
    """Feature rows of the seasons under the rule, with each game's outcomes (zeros for a listed player who did not play)."""
    feats = pl.read_parquet(N.DIR / "features" / TABLE[recipe])
    if rule != "K0":
        listed = pl.read_parquet(N.DIR / "features" / TABLE["B-1.2"]).filter(pl.col("listed") == 1)
        if rule.startswith("D"):                       # chart rank among the listed quarterbacks, then the K rule if any
            listed = FG.listed_rank(listed, listed)
            feats = FG.listed_rank(feats, listed)
        k = "K" + rule[1:] if rule.startswith("D") else rule
        if k != "K":
            feats = FG.apply(feats, pw, tg, k, FG.expected_qbs(listed))
    df = feats.filter(pl.col("season").is_in(list(seasons))).join(pw.select("player_id", "game_id", *OUTCOMES), on=["player_id", "game_id"], how="left", maintain_order="left")
    assert df.filter(pl.col("played"))[OUTCOMES[0]].null_count() == 0
    return df.with_columns([pl.col(c).fill_null(0) for c in OUTCOMES])


def score_rows(seasons) -> pl.DataFrame:
    """(market, player_id, season, week, y) of the seasons: each market's outcome for every player-week."""
    pw, _ = inputs(range(min(seasons), max(seasons) + 1))
    return pl.concat([pw.select(pl.lit(m).alias("market"), "player_id", "season", "week", pl.col(c).cast(pl.Float64).alias("y")) for m, (c, _, _) in BL.MARKETS.items()])


def rows_scored(df: pl.DataFrame, market: str, x: np.ndarray, rows: pl.DataFrame, y: np.ndarray, rule: str) -> pl.DataFrame:
    hit = FG.changed(rows) if "all_p_n_w8" in rows.columns else pl.Series([False] * rows.height)
    return rows.select("player_id", "game_id", "season", "week", "position").with_columns(
        pl.lit(market).alias("market"), pl.Series("crps", S.crps_samples(x, y)), pl.Series("mean", x.mean(axis=1)), pl.Series("y", y), hit.alias("changed"))


def score(recipe: str, rule: str, train, evaluate) -> pl.DataFrame:
    from nflbet.engine.challenger import model as M
    assert M.VERSION == recipe
    pw, tg = inputs(range(2010, max(evaluate) + 1))
    fit, ev = frame(recipe, rule, train[0], pw, tg), frame(recipe, rule, evaluate, pw, tg)
    P = M.fit_tails(M.fit(fit), frame(recipe, rule, train[1], pw, tg))
    out = []
    for i, (market, (ycol, _, _)) in enumerate(BL.MARKETS.items()):
        m = M.sample(ev, market)
        rows = ev.filter(pl.Series(m))
        x = M.simulate(P, rows, market, SIMS, np.random.default_rng([1, i]))
        out.append(rows_scored(ev, market, x, rows, rows[ycol].to_numpy(), rule))
    return pl.concat(out)


def table() -> None:
    d = pl.concat([pl.read_parquet(p).with_columns(pl.lit(p.stem.split("__")[0]).alias("recipe"), pl.lit(p.stem.split("__")[1]).alias("rule"))
                   for p in sorted(OUT.glob("*__[KD]*.parquet"))])
    key = ["recipe", "market", "player_id", "game_id"]
    base = d.filter(pl.col("rule") == "K0").select(*key, pl.col("crps").alias("k0"))
    j = d.join(base, on=key, how="inner")
    assert j.height == d.height, "the rules were not scored on the same rows"
    per = j.group_by("rule", "recipe", "market").agg(pl.col("crps").mean(), pl.col("k0").mean(), pl.col("changed").sum(), pl.len().alias("rows"),
                                                     pl.col("crps").filter("changed").mean().alias("crps_ch"), pl.col("k0").filter("changed").mean().alias("k0_ch"))
    per = per.with_columns((pl.col("crps") / pl.col("k0")).alias("ratio"), (pl.col("crps_ch") / pl.col("k0_ch")).alias("ratio_changed"))
    total = per.group_by("rule").agg(pl.col("ratio").mean().alias("score"), pl.col("ratio_changed").mean().alias("score_changed_rows"),
                                     (pl.col("changed").sum() / pl.col("rows").sum()).alias("share_changed"), pl.len().alias("cells")).sort("score")
    pl.Config.set_tbl_rows(200)
    pl.Config.set_tbl_cols(20)
    print(per.sort("recipe", "market", "rule").select("recipe", "market", "rule", "rows", "changed", "ratio", "ratio_changed"))
    print(total)


def main() -> int:
    if sys.argv[1] == "table":
        table()
        return 0
    recipe, rule = sys.argv[2], sys.argv[3]
    OUT.mkdir(parents=True, exist_ok=True)
    score(recipe, rule, (FIT, TUNE), TUNE).write_parquet(OUT / f"{recipe}__{rule}.parquet")
    print(recipe, rule, "done")
    return 0


if __name__ == "__main__":
    sys.exit(main())

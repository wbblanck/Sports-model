"""Exploration of docs/full_games_preregistration.md with the retrained quick models (docs/mh_training.md), 2022-2023.

    python scripts/full_games_quick.py frame K0                the frame under one rule
    python scripts/full_games_quick.py forecast K0 [markets]   every quick model's forecasts, 2021-2023 (earlier ones set each spread)
    python scripts/full_games_quick.py table K0 D ...          scores against K0

Needs data/cache/mh_training/inputs.parquet (the retrained models' game columns) and xgboost 3.5.0."""
from __future__ import annotations

import os
import sys

os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np
import polars as pl

import mh_training as T
import mh_training_eval as EV
from nflbet.config import ROOT

BASE = ROOT / "data" / "cache" / "full_games" / "quick"
SEASONS = (2021, 2022, 2023)          # 2021 sets the first spread
SCORED = (2022, 2023)


def build(rule: str) -> pl.DataFrame:
    """engine_test_new.frame for 2012-2023 with the rule on the player's usage windows and on the history of each prop."""
    import engine_test_new as TN
    import full_games_explore as E
    from nflbet.engine import baselines as BL
    from nflbet.engine import outcomes as OC
    from nflbet.engine.data import nflverse as N, player_week as PW
    from nflbet.engine.features import build as B, full_games as FG
    seasons = range(2012, SEASONS[-1] + 1)
    all_s = list(range(min(seasons) - 1, max(seasons) + 1))
    pw, tg = E.inputs(range(2010, max(seasons) + 1))
    feats = E.frame("B-1.1", rule, all_s, pw, tg)
    mine, _ = PW.build(N.read("player_stats", all_s), N.read("snap_counts", all_s), N.read("players"))
    extra = [c for c in TN.STATS if c not in E.OUTCOMES]
    df = (feats.join(mine.select("player_id", "game_id", *extra), on=["player_id", "game_id"], how="left", maintain_order="left")
          .join(OC.longest(N.read("pbp", all_s)), on=["player_id", "game_id"], how="left", maintain_order="left")
          .with_columns([pl.col(c).fill_null(0) for c in [*TN.STATS, *OC.LONGEST]]))
    df = df.with_columns([sum(pl.col(c) for c in OC.SUMS[m]).alias(f"y_{m}") if m in OC.SUMS else pl.col(m).alias(f"y_{m}") for m in TN.MARKETS])
    ys = [f"y_{m}" for m in TN.MARKETS]
    keep = ["h_n_std", "h_n_prev", "h_n_w8"] + [f"h_{y}_{k}" for y in ys for k in ("std", "prev", "w8")]
    cols = ["player_id", "game_id", "season", "kickoff", "played", *ys]
    w = B._windows(df.select(cols), ["player_id"], ys, "h_").select("player_id", "game_id", *keep)
    df = df.join(w, on=["player_id", "game_id"], how="left", maintain_order="left")
    k = "K" + rule[1:] if rule.startswith("D") else rule
    if k not in ("K", "K0"):
        # the history of each prop is filtered on the same games, for the same rows as the usage windows
        flag = FG.counts(pw, tg.select("game_id", "team", "kickoff"), k)
        d2 = df.join(flag, on=["player_id", "game_id"], how="left", maintain_order="left").with_columns(
            (pl.col("played") & pl.col("counts").fill_null(True)).alias("played"))
        new = B._windows(d2.select(cols), ["player_id"], ys, "h_").select("player_id", "game_id", *[pl.col(c).alias(f"new_{c}") for c in keep])
        use = pl.Series("_use", FG.changed(df).to_numpy())
        df = df.with_columns(use).join(new, on=["player_id", "game_id"], how="left", maintain_order="left")
        df = df.with_columns([pl.when(pl.col("_use")).then(pl.col(f"new_{c}")).otherwise(pl.col(c)).cast(df.schema[c]).alias(c) for c in keep])
        df = df.drop("_use", *[f"new_{c}" for c in keep])
    return df.filter(pl.col("season").is_in(list(seasons))).sort("game_id", "team", "player_id")


def build_to(rule: str, last: int) -> None:
    """The rule's frame carried to a later season (the exploration's frame ends at 2023)."""
    f = BASE / rule / "frame.parquet"
    if pl.read_parquet(f, columns=["season"])["season"].max() < last:
        f.parent.mkdir(parents=True, exist_ok=True)
        build(rule).write_parquet(f)


def point(rule: str) -> None:
    T.FRAME, T.HERE = BASE / rule / "frame.parquet", BASE / rule
    T.INPUTS = ROOT / "data" / "cache" / "mh_training" / "inputs.parquet"


def one(job: tuple) -> str:
    rule, market, season, which = job
    point(rule)
    return T.forecast_one((market, season, "explore", which))


def forecast(rule: str, markets) -> None:
    jobs = [(rule, m, s, w) for m in markets for s in SEASONS for w in ("all", "35") if not (BASE / rule / "explore" / f"{m}_{s}{'_35' if w == '35' else ''}.parquet").exists()]
    for f in T.pool(jobs, one, 4):
        print(rule, f, flush=True)


def forecasts(market: str) -> pl.DataFrame:
    """mh_training_eval.new_forecasts over the seasons run here (the blends and stacks included)."""
    parts = []
    for s in SEASONS:
        p, h = (pl.read_parquet(T.HERE / "explore" / f"{market}_{s}{t}.parquet") for t in ("", "_35"))
        parts.append(p.join(h.select(*EV.KEY, "xgb_v3_huber_35"), on=EV.KEY, how="left", maintain_order="left"))
    return T.finish(pl.concat(parts))


def table(rules) -> None:
    out = []
    for m in EV.ORDER:
        if not all((BASE / r / "explore" / f"{m}_{s}_35.parquet").exists() and (BASE / r / "explore" / f"{m}_{s}.parquet").exists() for r in rules for s in SEASONS):
            continue
        per = {}
        for r in rules:
            point(r)
            d = forecasts(m)
            y, season = d["outcome"].to_numpy(), d["season"].to_numpy()
            per[r] = (d, {n: EV.scores(m, d[n].to_numpy(), y, season, SCORED) for n in EV.MODELS})
        base_d, base_s = per[rules[0]]
        for r in rules:
            d, s = per[r]
            assert d.select("player_id", "game_id").equals(base_d.select("player_id", "game_id")), "not the same rows"
            te = np.isin(d["season"].to_numpy(), SCORED)
            moved = np.abs(d["ridge_v3"].to_numpy() - base_d["ridge_v3"].to_numpy()) > 0.05 * np.maximum(np.abs(base_d["ridge_v3"].to_numpy()), 1.0)
            for n in EV.MODELS:
                out.append((r, m, n, float(np.mean(s[n][te]) / np.mean(base_s[n][te])), int((te & moved).sum()),
                            float(np.mean(s[n][te & moved]) / np.mean(base_s[n][te & moved])) if (te & moved).any() else None))
    t = pl.DataFrame(out, schema=["rule", "market", "model", "ratio", "moved", "ratio_moved"], orient="row")
    BASE.mkdir(parents=True, exist_ok=True)
    t.write_parquet(BASE / "table.parquet")
    pl.Config.set_tbl_rows(100)
    print(t.group_by("rule", "market").agg(pl.col("ratio").mean(), (pl.col("ratio") < 1).sum().alias("models_better"), pl.col("moved").first(), pl.col("ratio_moved").mean()).sort("market", "rule"))
    print(t.group_by("rule").agg(pl.col("ratio").mean().alias("score"), (pl.col("ratio") < 1).sum().alias("better"), pl.len().alias("cells"), pl.col("ratio_moved").mean(), pl.col("market").n_unique().alias("markets")).sort("score"))


def main() -> int:
    stage, rest = sys.argv[1], sys.argv[2:]
    if stage == "frame":
        (BASE / rest[0]).mkdir(parents=True, exist_ok=True)
        build(rest[0]).write_parquet(BASE / rest[0] / "frame.parquet")
    elif stage == "forecast":
        forecast(rest[0], rest[1:] or T.HEAVY)
    elif stage == "table":
        table(rest)
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Engine B-1.2 feature table (docs/engine_b12_preregistration.md): the B-1.1 features, but the list of players a game is
built on is the list a LIVE forecast has, and the list share is computed before any row is dropped.

For every regular-season team-game 2010-2025 the list is `forecast.projected_active`: the latest weekly roster row before the
game's week with status ACT or INA at QB/RB/WR/TE, minus anyone the nflverse injury report for that week lists Out or Doubtful
(the stand-in for the ESPN statuses the live run uses); for 2025 the dated depth chart corrects it, as live. Rows exist for
everyone who played and everyone on the list who did not; `listed` marks the list. No outcome is read except through the
earlier-games sums the feature builder already makes.

    python scripts/engine_b12_features.py [first_season last_season]    # default 2010 2025; writes features/player_game_b12.parquet
"""
import os as _os; _os.environ.setdefault("ENGINE_B_VERSION", "B-1.2")   # shadow/research: B-1.2 (live default is B-1.1, model.py)
from __future__ import annotations

import sys

import polars as pl

import engine_feature_check as FC
from nflbet.engine import forecast as FO
from nflbet.engine.challenger import design as D
from nflbet.engine.data import nflverse as N, player_week as PW
from nflbet.engine.features import build as B, facts as F

ABSENT_STATUS = ("Out", "Doubtful")


def lists(raw: dict, games_: pl.DataFrame, injuries: pl.DataFrame, seasons: list[int]) -> pl.DataFrame:
    """(player_id, game_id, team, position) lists for every regular-season team-game of the seasons, built the live way."""
    out = []
    for season in seasons:
        targets = pl.concat([FO.target_games(games_, season, w) for w in range(1, 19)])
        if not targets.height:
            continue
        inj = injuries.filter((pl.col("season") == season) & pl.col("report_status").is_in(ABSENT_STATUS)).select(
            pl.col("gsis_id").alias("player_id"), pl.col("week").cast(pl.Int64)).drop_nulls().unique()
        by_week = {w: set(g["player_id"].to_list()) for (w,), g in inj.group_by("week")}
        absent = {gid: by_week.get(wk, set()) for gid, wk in targets.select("game_id", "week").unique().iter_rows()}
        charts = FO.chart_teams(raw["depth_dated"], targets) if season >= 2025 and raw["depth_dated"] is not None else {}
        out.append(FO.projected_active(raw["rosters"].filter(pl.col("season") == season), absent, targets, charts))
    return pl.concat(out)


def build(seasons: list[int]) -> pl.DataFrame:
    raw = FC.load(seasons)
    players, sched = N.read("players"), N.read("schedules")
    games_ = F.games(sched)
    injuries = N.read("injuries", seasons).with_columns(pl.col("season").cast(pl.Int64), pl.col("week").cast(pl.Int64))
    pw, _ = PW.build(raw["stats"], raw["snaps"], players)
    tg = F.team_game(raw["stats"], raw["pbp"], games_, F.scores(sched))
    dr = F.depth_rank(raw["depth_weekly"], raw["depth_dated"], tg)
    lst = lists(raw, games_, injuries, seasons)
    feats = B.build(pw, tg, None, lst, dr)
    flag = lst.select("player_id", "game_id").unique().with_columns(pl.lit(1.0).alias("listed"))
    feats = feats.join(flag, on=["player_id", "game_id"], how="left").with_columns(pl.col("listed").fill_null(0.0))
    return D.list_share(feats)


def main() -> int:
    a = [int(x) for x in sys.argv[1:3]] or [2010, 2025]
    seasons = list(range(a[0], a[-1] + 1))
    df = build(seasons)
    (N.DIR / "features").mkdir(parents=True, exist_ok=True)
    df.write_parquet(N.DIR / "features" / "player_game_b12.parquet")
    print(f"{df.height:,} player-games, {int(df['played'].sum()):,} played, {int(df['listed'].sum()):,} listed; seasons {seasons[0]}-{seasons[-1]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

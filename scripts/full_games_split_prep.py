"""Inputs of docs/full_games_split_preregistration.md: nflverse tables cut at 2026 week 13, and the quarterback expected to
start each team's game, by the rule frozen in docs/full_games_preregistration.md.

    PYTHONPATH=src:scripts python scripts/full_games_split_prep.py fetch <gamesim cache>    (weeks 14-18 of 2026 are dropped before a file is written)
    PYTHONPATH=src:scripts python scripts/full_games_split_prep.py starters                 writes features/player_game_b12.parquet and split_expected.parquet
    PYTHONPATH=src:scripts python scripts/full_games_split_prep.py counts                   how many starters the rule changes: no outcome is read"""
from __future__ import annotations

import os
import sys

os.environ.setdefault("ENGINE_B_VERSION", "B-1.2")

import polars as pl

from nflbet.engine.data import nflverse as N

SEASONS = range(2021, 2027)
LAST_2026 = 13
TABLES = ("pbp", "player_stats", "rosters_weekly", "snap_counts", "participation", "depth_charts", "injuries")


def cut(d: pl.DataFrame, season: int, week14: str) -> pl.DataFrame:
    """2026 rows up to week 13 only. The dated depth chart has no week: rows before week 14's first game day."""
    if season != 2026:
        return d
    if "week" in d.columns:
        return d.filter(pl.col("week") <= LAST_2026)
    if "dt" in d.columns:
        return d.filter(pl.col("dt").cast(pl.Utf8).str.slice(0, 10) < week14)
    raise ValueError("no week or date to cut 2026 at")


def fetch(cache: str) -> None:
    import nflreadpy as nfl
    sched = pl.read_parquet(f"{cache}/schedules.parquet")
    late = sched.filter(pl.col("season") == 2026, pl.col("week") > LAST_2026, pl.col("home_score").is_not_null())
    assert not late.height, "the schedule holds scores of weeks 14-18 of 2026"
    week14 = sched.filter(pl.col("season") == 2026, pl.col("week") == LAST_2026 + 1)["gameday"].min()
    for t, d in (("schedules", sched), ("players", pl.read_parquet(f"{cache}/players.parquet"))):
        N.path(t).parent.mkdir(parents=True, exist_ok=True)
        d.write_parquet(N.path(t))
    for t in TABLES:
        for s in SEASONS:
            if N.path(t, s).exists():
                continue
            try:
                d = pl.read_parquet(f"{cache}/pbp_{s}.parquet") if t == "pbp" else getattr(nfl, N.TABLES[t][0])(seasons=[s])
            except Exception as e:  # noqa: BLE001 - a table a season lacks (participation 2026) is named, not filled in
                print(t, s, "not available:", str(e)[:100])
                continue
            d = cut(d.filter(pl.col("season") == s) if "season" in d.columns else d, s, week14)
            N.path(t, s).parent.mkdir(parents=True, exist_ok=True)
            d.write_parquet(N.path(t, s))
            print(t, s, d.height, "last week", d["week"].max() if "week" in d.columns else "-", flush=True)


def starters() -> None:
    import engine_b12_features as B12
    from nflbet.engine.features import full_games as FG
    f = B12.build(list(SEASONS))
    f = f.filter((pl.col("season") < 2026) | (pl.col("week") <= LAST_2026))
    (N.DIR / "features").mkdir(parents=True, exist_ok=True)
    f.write_parquet(N.DIR / "features" / "player_game_b12.parquet")
    listed = f.filter(pl.col("listed") == 1)
    e = FG.expected_qbs(listed).join(listed.select("player_id", "game_id", "season", "week", "team", "played"), on=["player_id", "game_id"])
    e.write_parquet(N.DIR / "split_expected.parquet")
    print(e.group_by("season").agg(pl.len(), pl.col("played").sum(), pl.col("week").max()).sort("season"))


def counts() -> None:
    import full_games_explore as E
    import full_games_sim as FS
    from nflbet.props import sim as SIM
    guard()
    key = ["player_id", "season", "week"]
    pw, _ = E.inputs(SEASONS)
    expected = pl.read_parquet(N.DIR / "split_expected.parquet").select(key)
    pg = SIM.player_games(list(SEASONS))
    mean = SIM.position_means(pg.filter(pl.col("season") == 2024))
    a, b = (FS.rates(pg, mean, r, pw, expected).filter(pl.col("n_prior") >= SIM.MIN_GAMES) for r in ("K0", "K6"))
    j = a.join(b.select(*key, new="att_share", new_car="car_share"), on=key)
    off = lambda x, y: (pl.col(x) - pl.col(y)).abs() > 0.05 * pl.col(y)  # noqa: E731
    assert not j.join(expected, on=key, how="anti").filter(pl.col("new") != pl.col("att_share")).height
    j = j.join(expected, on=key, how="semi")
    print(j.group_by("season").agg(pl.len().alias("starters"), off("new", "att_share").sum().alias("throws share moved"),
                                   pl.col("att_share").filter(off("new", "att_share")).mean().alias("share now"),
                                   pl.col("new").filter(off("new", "att_share")).mean().alias("share under K6"),
                                   off("new_car", "car_share").sum().alias("carries share moved")).sort("season"))


def guard() -> None:
    """Every nflverse weekly table loaded after this call stops at 2026 week 13, and the schedule is the cut one."""
    import nflreadpy as nfl
    stats = nfl.load_player_stats
    if getattr(stats, "guarded", False):
        return

    def cut_stats(seasons=None, **k):
        d = stats(seasons=seasons, **k)
        return d.filter((pl.col("season") < 2026) | (pl.col("week") <= LAST_2026))
    cut_stats.guarded = True
    nfl.load_player_stats = cut_stats
    nfl.load_schedules = lambda seasons=None, **k: N.read("schedules").filter(pl.col("season").is_in(list(seasons)))


if __name__ == "__main__":
    {"fetch": fetch, "starters": starters, "counts": counts}[sys.argv[1]](*sys.argv[2:])

"""One simulator run and everything saved from it (docs/sim_record.md): the forecast record and the games the Simulator page
replays. The same run gives props mix v2 its team volumes, so no two numbers on the page come from different runs.

The record is a log of forecasts. It names no side and no line."""
from __future__ import annotations

import datetime as dt
import json
import os
import subprocess
from pathlib import Path

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import mix_live as ML, mix_v2 as M, replays as RP, starters as ST
from nflbet.props import live as Lv

FORECASTS = Lv.LIVE / f"sim_forecasts_{M.SEASON}.csv"    # every run's forecast of every game not yet started
RESULTS = Lv.LIVE / f"sim_results_{M.SEASON}.csv"        # finished games: the last forecast before kickoff, graded
VERSION = "next"                                          # docs/gamesim_next_version.md; a changed model gets a new name
SEED = 202                                                # props mix v2's (docs/mix_v2_rules.md)
LIKELY = (10, 90)                                         # the likely range: the middle 80% of simulated games
NUMBERS = ("margin", "total", "home_win", "away_win", "margin_lo", "margin_hi", "total_lo", "total_hi")


def run(season: int, week: int, data: dict, sims: int = ML.SIMS):
    """(volumes, run): the one run. volumes is what props mix v2 reads; run holds the forecast and the games to watch."""
    kept = {"keep": RP.KEEP}
    return M.volumes(season, week, data, sims, SEED, run=kept), kept


def code() -> str:
    """The commit checked out when the run was made (a queued job checks out the branch head, not the commit it was started
    from), "" if unknown."""
    got = subprocess.run(["git", "rev-parse", "HEAD"], cwd=config.ROOT, capture_output=True, text=True, check=False)
    return (got.stdout.strip() or os.environ.get("GITHUB_SHA", ""))[:7]


def rows(run: dict, season: int, week: int, data: dict, now: dt.datetime) -> pl.DataFrame:
    """One row per game not started at `now`. Margins are home points minus away points."""
    kick = ST.kickoffs(run["sched"], season, week)
    picks = {(r["game_id"], r["side"]): r for r in run["picks"].iter_rows(named=True)}
    who = dict(data["players"].select("gsis_id", "display_name").drop_nulls().iter_rows())
    pbp = data["pbp"].filter(pl.col("season") == season)
    ftn = data["ftn"].filter(pl.col("season") == season)
    base = {"run_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "season": season, "week": week, "version": VERSION, "code": code(),
            "sims": run["sims"], "seed": run["seed"], "pbp_through_week": int(pbp["week"].max()) if pbp.height else 0,
            "ftn_through_week": int(ftn["week"].max()) if ftn.height else 0}
    out = []
    for i, r in enumerate(run["games"].iter_rows(named=True)):
        gid = r["game_id"]
        if kick[gid] <= now:
            continue
        m, t = run["margins"][i].astype(float), run["totals"][i].astype(float)
        two = [picks.get((gid, side), {}) for side in ("home", "away")]
        qb = [p.get("qb_id") or r[f"{side}_qb_id"] for p, side in zip(two, ("home", "away"))]
        out.append({**base, "game_id": gid, "start_time": kick[gid].strftime("%Y-%m-%dT%H:%M:%SZ"), "home": r["home_team"], "away": r["away_team"],
                    "margin": round(float(m.mean()), 2), "total": round(float(t.mean()), 2),
                    "home_win": round(float((m > 0).mean()), 4), "away_win": round(float((m < 0).mean()), 4),
                    "margin_lo": round(float(np.percentile(m, LIKELY[0])), 1), "margin_hi": round(float(np.percentile(m, LIKELY[1])), 1),
                    "total_lo": round(float(np.percentile(t, LIKELY[0])), 1), "total_hi": round(float(np.percentile(t, LIKELY[1])), 1),
                    "home_qb": who.get(qb[0], qb[0]), "away_qb": who.get(qb[1], qb[1]),
                    "phase": "gameday" if all(p.get("phase") == "gameday" for p in two) else "projected",
                    "espn_taken": two[0].get("espn_taken")})
    return pl.DataFrame(out, infer_schema_length=None)


def results(saved: pl.DataFrame, sched: pl.DataFrame) -> pl.DataFrame:
    """Each finished game's last forecast saved before kickoff, beside the score and nflverse's closing spread and total: how
    far each missed, whether the score landed in the likely range, and the win chance's squared error (empty for a tie)."""
    d = M.results(saved.with_columns(*[pl.col(c).cast(pl.Float64) for c in NUMBERS]), sched)
    if not d.height:
        return d
    won = pl.when(pl.col("actual_margin") > 0).then(1.0).when(pl.col("actual_margin") < 0).then(0.0)
    return d.with_columns(
        *[(pl.col(a) - pl.col(f"actual_{what}")).abs().round(2).alias(name)
          for what in ("margin", "total") for a, name in ((what, f"{what}_miss"), (f"close_{what}", f"close_{what}_miss"))],
        *[pl.col(f"actual_{what}").is_between(pl.col(f"{what}_lo"), pl.col(f"{what}_hi")).alias(f"{what}_in_range") for what in ("margin", "total")],
        ((pl.col("home_win") / (pl.col("home_win") + pl.col("away_win")) - won) ** 2).round(4).alias("win_brier"))


def save(run: dict, season: int, week: int, data: dict, now: dt.datetime, forecasts: Path = FORECASTS, folder: Path = RP.DIR,
         log: Path = ST.LOG) -> tuple[int, dict]:
    """Append the run's forecasts and replace the week's games to watch. Returns (games recorded, saved week)."""
    ST.log(run["picks"], now, log)
    d = rows(run, season, week, data, now)
    if d.height:
        Lv.append(d, forecasts)
    p = RP.path(season, week, folder)
    before = json.loads(p.read_text()) if p.exists() else None
    games = RP.week(season, week, data, run, now, before)
    RP.save(games, folder)
    return d.height, games


def grade(sched: pl.DataFrame, forecasts: Path = FORECASTS, out: Path = RESULTS) -> int:
    """Write the graded record; the number of finished games in it."""
    if not forecasts.exists() or not forecasts.stat().st_size:
        return 0
    d = results(pl.read_csv(forecasts, infer_schema_length=0), sched)
    if d.height:
        d.write_csv(out)
    return d.height

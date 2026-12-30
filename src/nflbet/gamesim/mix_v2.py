"""Props mix v2 (docs/mix_v2_rules.md). Unvalidated; tracker records, not recommendations.

The first props mix (`mix_live`, frozen) with one change: each team's pass attempts and carries come from the simulator's
next version (docs/gamesim_next_version.md), with blend weights fitted again for it. Lines, screens, the player layer and
grading are `mix_live`'s own code: `score` runs it twice, once per simulator, so both probabilities sit on the same prop.
"""
from __future__ import annotations

import contextlib
import datetime as dt
import hashlib
import json
import urllib.request
from pathlib import Path

import numpy as np
import polars as pl

from nflbet.gamesim import mix_live as ML, next_version as NV, package as PK, starters as ST, wintotal as WT
from nflbet.props import live as Lv

SEASON = ML.SEASON
BT = ML.BT
PROPS = Lv.LIVE / f"mix_v2_props_{SEASON}.csv"      # every scored prop at every run, both versions' probability
RUNS = Lv.LIVE / f"mix_v2_runs_{SEASON}.csv"
RECORD = Lv.LIVE / f"mix_v2_record_{SEASON}.csv"    # official v2 picks, graded
GAMES = Lv.LIVE / f"mix_v2_games_{SEASON}.csv"      # each run's margin and total for both simulators
RESULTS = Lv.LIVE / f"mix_v2_results_{SEASON}.csv"  # finished games: the last forecast, the score, the closing lines
# the charting columns play action reads; the file's other columns change type between seasons
FTN_COLS = ["season", "week", "nflverse_game_id", "nflverse_play_id", "is_play_action", "is_throw_away", "is_catchable_ball", "n_blitzers"]
PROP_COLS = ML.PROP_COLS + ["p_sim_v1", "p_mix_v1"]
GAME_COLS = ["run_utc", "season", "week", "game_id", "start_time", "home", "away", "margin_v2", "total_v2", "margin_v1", "total_v1"]
WIN_URL = ("https://raw.githubusercontent.com/greerreNFL/nfelosrs/8f0503703c6d199368352407acab974cf2d66d3b/"
           "nfelosrs/Manual%20Data/win_totals.csv")
WIN_SHA = "f8806756ab873564398c74b38006ec939d64372e803323c406e1dd5d707fa360"


def coefs() -> dict:
    return json.loads((BT / "mix_v2_coefs.json").read_text())["coefs"]


def win_totals(path: Path) -> dict:
    """The pinned preseason win totals (downloaded once per run, never committed); refuses any other file."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(WIN_URL, timeout=60) as r:
            path.write_bytes(r.read())
    if hashlib.sha256(path.read_bytes()).hexdigest() != WIN_SHA:
        path.unlink()
        raise ValueError("props mix v2: the win totals file is not the pinned one, so nothing is recorded")
    return WT.z_values(WT.load_win_totals(path), "zp")


def load_inputs(season: int = SEASON) -> dict:
    import nflreadpy as nfl

    data = ML._load_inputs(season)
    data["ftn"] = pl.concat([nfl.load_ftn_charting(seasons=[s]).select(FTN_COLS) for s in range(NV.BASE[0], season + 1)],
                            how="vertical_relaxed")
    if not data["ftn"].filter(pl.col("season") == season).height:
        raise ValueError(f"props mix v2: no FTN charting for {season} yet, so nothing is recorded")
    data["zv"] = win_totals(Lv.LIVE / "tmp" / "win_totals.csv")
    return data


def volumes(season: int, week: int, data: dict, sims: int = ML.SIMS, seed: int = 202, run: dict | None = None):
    """The next version for the week's games: (games frame, att, car), shaped as `mix_live.game_volumes`. With `data["now"]`
    (a live run) each game not yet started takes its quarterbacks and Out list from ESPN (starters.py), and the picks used are
    left in `data["starters_used"]`.
    `run` ({"keep": n}) also receives the same run's games, margins, totals and first n simulated games, play by play."""
    pbp, sched, report = data["pbp"], data["sched"], data["inj"]
    if data.get("now"):
        sched, report, data["starters_used"] = ST.current(data, season, week, data["now"])
    games = sched.filter(pl.col("game_type") == "REG", pl.col("season") == season, pl.col("week") == week).select(
        "season", "week", "game_id", "home_team", "away_team", (pl.col("location") == "Neutral").alias("neutral"), "gameday", "gametime", "home_qb_id", "away_qb_id").sort("game_id")
    inp = PK.build(pbp, season - 1, data["zv"], upcoming=games)
    pa = NV.play_action_shift(pbp.filter(pl.col("season") >= NV.BASE[0]), data["ftn"], upcoming=games)
    qb = NV.qb_injury_shift(pbp, sched, report, data["snaps"], data["players"])
    draws: dict = {}
    sample = None if run is None else {"keep": run["keep"]}
    out, margins, att, car = NV.simulate(games, inp, pa, qb, sims=sims, seed=seed, want_counts=True, draws=draws, sample=sample)
    if run is not None:
        run.update(games=games, sched=sched, report=report, margins=margins, totals=draws["totals"], plays=sample["plays"], sims=sims, seed=seed,
                   picks=data.get("starters_used"))
    return out, att, car


@contextlib.contextmanager
def _volumes_from(fn, kept: dict, name: str):
    """Run `mix_live.score` with `fn` as its source of team volumes, keeping the games frame. mix_live's file is frozen
    (its hash is part of another record), so it is not edited."""
    frozen = ML.game_volumes

    def wrapped(season, week, data=None, sims=ML.SIMS, seed=202):
        out, att, car = fn(season, week, data, sims, seed)
        kept[name] = out
        return out, att, car

    ML.game_volumes = wrapped
    try:
        yield
    finally:
        ML.game_volumes = frozen


def combine(v2: pl.DataFrame, v1: pl.DataFrame, cf: dict | None = None) -> pl.DataFrame:
    """v2's props with its own blend weights, and v1's simulator and blend probability for the same prop beside them."""
    key = ["an_game_id", "player_id", "market", "line"]
    d = v2.join(v1.select(*key, pl.col("p_sim").alias("p_sim_v1"), pl.col("p_mix").alias("p_mix_v1")), on=key, how="left",
                maintain_order="left")
    p = ML.mix(d["market"].to_list(), d["p_over_dk"].to_numpy(), d["p_sim"].to_numpy(), cf or coefs())
    return d.with_columns(pl.Series("p_mix", p, dtype=pl.Float64)).select(PROP_COLS)


def score(season: int, lines_path: Path, when: dt.datetime, snapshot: str, data: dict, sims: int = ML.SIMS, ran: tuple | None = None):
    """(props, log, games) for games not started at `when`. `ran`: what `volumes` already returned for this week, so the props use
    the very run the forecast was saved from."""
    kept: dict = {}
    with _volumes_from(ML.game_volumes, kept, "v1"):
        v1, _ = ML.score(season, lines_path, when, snapshot, data, sims)
    with _volumes_from(volumes if ran is None else (lambda *_: ran), kept, "v2"):
        v2, log = ML.score(season, lines_path, when, snapshot, data, sims)
    ftn_week = int(data["ftn"].filter(pl.col("season") == season)["week"].max())
    log = log.with_columns(pl.lit(ftn_week).alias("ftn_through_week"))
    return combine(v2, v1), log, game_rows(kept["v2"], kept["v1"], data["sched"], when)


def game_rows(v2: pl.DataFrame, v1: pl.DataFrame, sched: pl.DataFrame, when: dt.datetime) -> pl.DataFrame:
    """Home margin and total from both simulators for games not started at `when` (kickoff times are US Eastern)."""
    from zoneinfo import ZoneInfo

    kick = {r["game_id"]: dt.datetime.fromisoformat(f"{r['gameday']}T{r['gametime'] or '00:00'}").replace(tzinfo=ZoneInfo("America/New_York"))
            .astimezone(dt.timezone.utc) for r in sched.filter(pl.col("game_id").is_in(v2["game_id"].implode())).iter_rows(named=True)}
    old = {r["game_id"]: r for r in v1.iter_rows(named=True)}
    stamp = when.strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = [{"run_utc": stamp, "season": r["season"], "week": r["week"], "game_id": r["game_id"],
             "start_time": kick[r["game_id"]].strftime("%Y-%m-%dT%H:%M:%SZ"), "home": r["home_team"], "away": r["away_team"],
             "margin_v2": round(r["fair"], 2), "total_v2": round(r["sim_total"], 2),
             "margin_v1": round(old[r["game_id"]]["fair"], 2), "total_v1": round(old[r["game_id"]]["sim_total"], 2)}
            for r in v2.sort("game_id").iter_rows(named=True) if kick[r["game_id"]] > when]
    return pl.DataFrame(rows, schema={c: (pl.Float64 if c.startswith(("margin", "total")) else pl.Int64 if c in ("season", "week") else pl.Utf8)
                                      for c in GAME_COLS})


def results(games: pl.DataFrame, sched: pl.DataFrame) -> pl.DataFrame:
    """Each finished game's last forecast saved before kickoff, beside the final score and nflverse's closing spread
    (home margin) and total."""
    last = games.filter(pl.col("run_utc") < pl.col("start_time")).sort("run_utc").unique("game_id", keep="last", maintain_order=True)
    s = sched.filter(pl.col("result").is_not_null()).select(
        "game_id", pl.col("result").cast(pl.Float64).alias("actual_margin"), pl.col("total").cast(pl.Float64).alias("actual_total"),
        pl.col("spread_line").cast(pl.Float64).alias("close_margin"), pl.col("total_line").cast(pl.Float64).alias("close_total"))
    return last.join(s, on="game_id", how="inner").sort("start_time", "game_id")


def judge(props: pl.DataFrame, runs: pl.DataFrame, season: int = SEASON, sched: pl.DataFrame | None = None,
          stats: pl.DataFrame | None = None, snaps: pl.DataFrame | None = None) -> dict:
    """Running log loss on official props of final games: v2 blend, v1 blend and DraftKings (descriptive until the judgment).
    Outcomes are settled as picks are (`live.settle_official`): snaps and no stat row count 0, neither is void."""
    num = ["p_over_dk", "p_mix", "p_mix_v1"]
    off = ML.official_props(props, runs).with_columns(*[pl.col(c).cast(pl.Float64) for c in num], pl.lit("over").alias("side"),
                                                     pl.col("over_odds").alias("odds"))
    d = Lv.settle_official(off, runs, season, sched, stats, snaps).filter(pl.col("result").is_in(["W", "L"])).drop_nulls("p_mix_v1")
    if not d.height:
        return {"n": 0}
    y = (d["result"] == "W").cast(pl.Float64).to_numpy()

    def ll(col):
        p = np.clip(d[col].to_numpy(), 0.02, 0.98)
        return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    return {"n": int(d.height), "weeks": int(d["week"].n_unique()), "ll_v2": ll("p_mix"), "ll_v1": ll("p_mix_v1"), "ll_dk": ll("p_over_dk")}

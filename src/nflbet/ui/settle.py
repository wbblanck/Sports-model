"""Page-build grading for the GitHub Pages dashboard (display only).

The saved records under data/live/ are graded by the grade jobs (`live_s1.py grade`, `mix_live.py grade`), which are
started by hand. The pages job (the "Refresh now" link) only rebuilds the page from those saved files, so a pick in a game
that has since been played stays "pending" until somebody runs a grade job. `display_grades` closes that gap for what the
page shows: it settles the still-pending picks against nflverse with the same code the grade jobs use
(`props.live.settle_official`), in memory. It writes nothing; the saved record changes only when a grade job runs.

Rules kept on purpose:
- a pick the saved record has already graded is never replaced (a later nflverse revision cannot change the record shown);
- a pick is graded only when nflverse shows the game final AND has published that team's player stats (the same guard as
  the grade jobs: grading in the gap between the final score and the stats would void every pick);
- if nflverse cannot be read, the page builds from the saved record and says so.
"""
from __future__ import annotations

import polars as pl

from nflbet.props import live as Lv

KEYS = ["an_game_id", "player_id", "market"]
GRADED = ("W", "L", "P", "void")


def overlay(rec: pl.DataFrame, fresh: pl.DataFrame) -> tuple[pl.DataFrame, int]:
    """The saved record with its pending picks replaced by freshly graded ones. Returns (record, picks newly graded).
    A saved pick that is already W / L / P / void is kept exactly as saved."""
    if not fresh.height:
        return rec, 0
    new = fresh.filter(pl.col("result").is_in(GRADED))
    if not rec.height:
        return new, new.height
    saved_done = rec.filter(pl.col("result").is_in(GRADED)).select(KEYS).unique()
    new = new.join(saved_done, on=KEYS, how="anti")
    if not new.height:
        return rec, 0
    new = new.with_columns([pl.col(c).cast(t, strict=False) for c, t in rec.schema.items() if c in new.columns])
    out = pl.concat([rec.join(new.select(KEYS).unique(), on=KEYS, how="anti"), new], how="diagonal_relaxed")
    sort = [c for c in ("start_time", "player") if c in out.columns]
    return (out.sort(sort) if sort else out), new.height


def display_grades(data: dict, season: int, tables: dict | None = None) -> dict:
    """Grade, in memory, the pending picks of finished games in the props-mix, official S1 and S1-on-ParlayAPI records.

    Returns {"mix_rec", "rec", "pa_rec": replacement records (absent if unchanged), "final_ids": an_game_ids whose game
    is final in nflverse's schedule, "newly": {record: picks newly graded}}. `tables`: nflverse sched/stats/snaps for tests."""
    from nflbet.gamesim import mix_live as Mx

    t = tables or {}
    sched, stats, snaps = t.get("sched"), t.get("stats"), t.get("snaps")
    live = data["live"]
    rd = lambda p: pl.read_csv(p, infer_schema_length=0) if p.exists() and p.stat().st_size else pl.DataFrame()  # noqa: E731
    out: dict = {"newly": {}, "final_ids": set()}
    runs_all = []

    mp, mr = data.get("mix_props", pl.DataFrame()), data.get("mix_runs", pl.DataFrame())
    if mp.height and mr.height:
        runs_all.append(mr)
        fresh = Mx.with_best(Mx.grade(mp, mr, season, sched, stats, snaps), data.get("mix_best"))
        out["mix_rec"], out["newly"]["mix"] = overlay(data.get("mix_rec", pl.DataFrame()), fresh)

    for name, picks, runs, key, guard in (("s1", data.get("picks", pl.DataFrame()), data.get("runs", pl.DataFrame()), "rec", "pa_"),
                                          ("s1pa", rd(live / f"s1pa_picks_{season}.csv"), rd(live / f"s1pa_runs_{season}.csv"), "pa_rec", None)):
        if not picks.height or not runs.height:
            continue
        runs_all.append(runs)
        off = Lv.official_mixed(picks, runs, 0.5, guard)
        fresh = Lv.settle_official(off, runs, season, sched, stats, snaps)
        out[key], out["newly"][name] = overlay(data.get(key, pl.DataFrame()), fresh)
    if runs_all:
        out["final_ids"] = Lv.finished_games(pl.concat(runs_all, how="diagonal_relaxed"), season, sched)
    return out


def apply(data: dict, season: int, tables: dict | None = None) -> dict:
    """Run `display_grades` and put its records into `data` (the build's copy, never the files). Returns a summary for the
    page banner: {"ok", "newly", "error"}. Any failure leaves `data` as loaded."""
    try:
        res = display_grades(data, season, tables)
    except Exception as e:  # noqa: BLE001 - nflverse unreachable or changed: the page still builds from the saved record
        return {"ok": False, "newly": 0, "error": f"{type(e).__name__}: {e}"}
    for k in ("mix_rec", "rec", "pa_rec"):
        if k in res:
            data[k] = res[k]
    data["final_ids"] = res["final_ids"]
    return {"ok": True, "newly": sum(res["newly"].values()), "error": None}

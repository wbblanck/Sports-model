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

import datetime as dt
import importlib.util

import polars as pl

from nflbet import config
from nflbet.ats import live as AL
from nflbet.props import agreement as AG
from nflbet.props import agreement_added as AD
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


def agreement_grades(data: dict, now: dt.datetime, tables: dict | None = None) -> dict:
    """Agreement tab: grade the saved ledger's pending sides against nflverse (same rules as the Agreement job, shared code in
    props.agreement) and rebuild the tab's summary tables from it. Returns {"agree_led", "agree_sum", "newly"}.
    `tables["pw"]`: the nflverse player-week table for tests (default: fetched)."""
    led = data.get("agree_led")
    old = data.get("agree_sum")
    if led is None or not led.height or not old:
        return {"newly": 0}
    pw = (tables or {}).get("pw")
    if pw is None:
        import nflreadpy as nr
        from nflbet.engine import outcomes as OC
        from nflbet.engine.data import player_week as PW

        pw, _ = PW.graded(nr.load_player_stats([2026]), nr.load_snap_counts([2026]), nr.load_players())
        try:                                 # longest-play sides need play-by-play; if it fails they stay pending
            pw = OC.with_longest(pw, nr.load_pbp([2026]))
        except Exception:                    # noqa: BLE001
            pass
    more = {} if data.get("agree_added") is None else {"agree_added": AD.regrade(data["agree_added"], pw, now)}
    led2, n = AG.grade_pending(led, pw, now)
    if not n:
        return {"newly": 0, **more}
    summ = AG.summarize(led2, old.get("unmatched_outliers", 0))
    summ["built_utc"], summ["graded"] = old.get("built_utc"), True
    return {"agree_led": led2, "agree_sum": summ, "newly": n, **more}


def ats_grades(data: dict, season: int, sched: pl.DataFrame | None = None) -> dict:
    """Spreads: grade the official rows of finished games with the grade job's own code (ats.live.grade). A game the saved
    record has already graded is kept exactly as saved. Returns {"ats_rec", "newly"}."""
    runs, rec = data.get("ats_runs", pl.DataFrame()), data.get("ats_rec", pl.DataFrame())
    if not runs.height:
        return {"newly": 0}
    new = AL.grade(runs, season, sched).filter(pl.col("result_ats").is_in(["W", "L", "P"]))
    if rec.height:
        done = rec.filter(pl.col("result_ats").is_in(["W", "L", "P"])).select("game_id").unique()
        new = new.join(done, on="game_id", how="anti")
        if not new.height:
            return {"newly": 0}
        new = new.with_columns([pl.col(c).cast(t, strict=False) for c, t in rec.schema.items() if c in new.columns])
        rec = pl.concat([rec.join(new.select("game_id").unique(), on="game_id", how="anti"), new], how="diagonal_relaxed").sort("start_time")
    else:
        rec = new
    return {"ats_rec": rec, "newly": new.height}


def script(name: str):
    """A module from scripts/ (the jobs keep their grading there), loaded by file."""
    spec = importlib.util.spec_from_file_location(name, config.ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def outlier_grades(data: dict, now: dt.datetime) -> dict:
    """Outliers: rows whose game has started stop being "open", using the Outliers job's own grade step (it needs only the
    Pinnacle quotes already saved in the row, no download). Returns {"out_rec", "out_sum", "newly"}."""
    rec = data.get("out_rec")
    if rec is None or not rec.height or "status" not in rec.columns or not (rec["status"] == "open").any():
        return {"newly": 0}
    OL = script("outliers_live")
    new = OL.grade_rows(rec, now)
    n = int((rec["status"] == "open").sum()) - int((new["status"] == "open").sum())
    return {"out_rec": new, "out_sum": OL.summarize(new), "newly": n} if n else {"newly": 0}


def apply(data: dict, season: int, tables: dict | None = None, now: dt.datetime | None = None) -> dict:
    """Run the grading and put its records into `data` (the build's copy, never the files). Returns a summary for the page
    banner: {"ok", "newly", "agree", "ats", "error"}. A failure leaves that part of `data` as loaded; each record is graded
    independently, so one failing does not stop the next."""
    now = now or dt.datetime.now(dt.timezone.utc)
    out: dict = {"ok": True, "newly": 0, "agree": 0, "ats": 0, "error": None}

    def failed(what: str, e: Exception) -> None:
        out.update(ok=False, error=(out["error"] + "; " if out["error"] else "") + f"{what}{type(e).__name__}: {e}")
    try:
        res = display_grades(data, season, tables)
        for k in ("mix_rec", "rec", "pa_rec"):
            if k in res:
                data[k] = res[k]
        data["final_ids"] = res["final_ids"]
        out["newly"] = sum(res["newly"].values())
    except Exception as e:  # noqa: BLE001 - nflverse unreachable or changed: the page still builds from the saved record
        failed("", e)
    try:
        ag = agreement_grades(data, now, tables)
        for k in ("agree_led", "agree_sum", "agree_added"):
            if k in ag:
                data[k] = ag[k]
        out["agree"] = ag["newly"]
    except Exception as e:  # noqa: BLE001
        failed("Agreement: ", e)
    try:
        ats = ats_grades(data, season, (tables or {}).get("sched"))
        if "ats_rec" in ats:
            data["ats_rec"] = ats["ats_rec"]
        out["ats"] = ats["newly"]
    except Exception as e:  # noqa: BLE001
        failed("Spreads: ", e)
    try:
        ol = outlier_grades(data, now)
        for k in ("out_rec", "out_sum"):
            if k in ol:
                data[k] = ol[k]
    except Exception as e:  # noqa: BLE001
        failed("Outliers: ", e)
    return out

"""One manual "Refresh all" run (docs/refresh_all.md): the dashboard feeds that can run on GitHub Actions, in order, each
with its own skip guard. Orchestration only: every number still comes from the existing scripts, whose rules are frozen.

Nothing here schedules, loops or waits. One call makes one pass over the feeds of one group and ends. A feed that fails
never stops the next; the pass exits 1 if any feed failed (so GitHub turns the job red and emails Will).

Skip guards (a double click must cost nothing):
  * free feeds: skipped if the same feed finished OK less than GAP_MIN minutes ago (data/live/refresh/ledger.csv);
  * ParlayAPI feed: skipped if the newest saved ParlayAPI snapshot, or the last attempt, is less than GAP_MIN minutes old;
  * PinnRadar feeds: skipped on the same gap, and once PINN_DAILY_SOFT calls were made today (UTC) by any job;
  * `force` removes the gap rule only. It never removes the daily PinnRadar cap, a missing secret or a missing dependency.
Usage lines from the sources ("requests left", rate-limit headers) and e-mail addresses are never echoed: the repository
and its Actions logs are public.
"""
from __future__ import annotations

import csv
import dataclasses as dc
import datetime as dt
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[3]
GAP_MIN = 15                 # minutes between runs of one feed
PINN_DAILY_SOFT = 90         # PinnRadar free key allows 100 a day in total; stop optional calls here (outliers has its own 55 cap)
LEDGER_COLS = ["run_utc", "feed", "status", "seconds", "note"]
_HIDE = re.compile(r"(?i)(x-requests?|x-ratelimit|requests? left|requests? remaining|\bremaining\b|quota|usage)")
_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")


def scrub(line: str) -> str:
    """A line safe to print in a public log: usage/quota lines and e-mail addresses are removed."""
    if _HIDE.search(line):
        return "[usage line hidden]"
    return _EMAIL.sub("[email hidden]", line)


def ts(t: dt.datetime) -> str:
    return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_ts(s: str) -> dt.datetime:
    return dt.datetime.strptime(s.strip(), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)


# ------------------------------------------------------------------------------------------ run context

@dc.dataclass
class Ctx:
    root: Path = ROOT
    now: dt.datetime = dc.field(default_factory=lambda: dt.datetime.now(dt.timezone.utc))
    force: bool = False
    plan: bool = False
    recap: bool = False
    hours: str = "6"
    env: dict = dc.field(default_factory=lambda: dict(os.environ))
    results: dict = dc.field(default_factory=dict)         # feed key -> Result of this pass

    @property
    def live(self) -> Path:
        return self.root / "data" / "live"

    @property
    def ledger_path(self) -> Path:
        return self.live / "refresh" / "ledger.csv"


@dc.dataclass
class Result:
    key: str
    status: str            # ran, empty, failed, skipped, planned
    note: str = ""
    seconds: float = 0.0


@dc.dataclass
class Feed:
    key: str
    label: str
    tabs: str
    cmds: list                                             # list of argv lists, run in order, all must exit 0
    gap: bool = True                                       # apply the minimum-gap guard
    gap_min: int = GAP_MIN                                 # the guard's length in minutes
    fail_on: tuple = ()                                    # output text that means the script failed although it exited 0
    quota: bool = False                                    # spends a limited quota: a failed attempt also counts for the gap
    needs: tuple = ()                                      # feeds that must have run OK earlier in this pass
    secrets: tuple = ()                                    # environment variables that must be set
    pinn: bool = False                                     # spends PinnRadar calls (daily soft cap)
    parlay: bool = False                                   # newest saved ParlayAPI snapshot also counts for the gap
    empty_on: tuple = ()                                   # output text that means the script ran but its source had nothing
    alert_file: str | None = None                          # a file the script writes to say it could not do its job
    skip_marker: str | None = None                         # output text meaning "the script's own guard skipped"
    optional_flag: str | None = None                       # Ctx attribute that must be true for this feed to run
    timeout: int = 1500                                    # seconds each command may run (the Novig books step needs about 50 minutes for a 120 h window)
    env: dict = dc.field(default_factory=dict)


# ------------------------------------------------------------------------------------------ ledger and guards

def read_ledger(ctx: Ctx) -> list[dict]:
    p = ctx.ledger_path
    if not p.exists():
        return []
    with p.open(newline="") as f:
        return list(csv.DictReader(f))


def write_ledger(ctx: Ctx, results: list[Result]) -> None:
    """Append this pass's real runs (skips and plans are not runs)."""
    rows = [r for r in results if r.status in ("ran", "empty", "failed")]
    if not rows:
        return
    p = ctx.ledger_path
    p.parent.mkdir(parents=True, exist_ok=True)
    new = not p.exists()
    with p.open("a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(LEDGER_COLS)
        for r in rows:
            w.writerow([ts(ctx.now), r.key, {"ran": "ok", "empty": "empty"}.get(r.status, "fail"), round(r.seconds, 1), r.note[:200]])


def last_run(ctx: Ctx, key: str, ok_only: bool) -> dt.datetime | None:
    best = None
    for r in read_ledger(ctx):
        if r["feed"] != key or (ok_only and r["status"] != "ok"):
            continue
        try:
            t = parse_ts(r["run_utc"])
        except ValueError:
            continue
        best = t if best is None or t > best else best
    return best


def newest_parlay(ctx: Ctx) -> dt.datetime | None:
    """Time in the newest saved ParlayAPI snapshot name, e.g. 20261209T1814Z_w14.json.gz."""
    d = ctx.live / "parlay"
    best = None
    for p in d.glob("*_w*.json.gz") if d.exists() else []:
        m = re.match(r"(\d{8}T\d{4})Z", p.name)
        if m:
            t = dt.datetime.strptime(m.group(1), "%Y%m%dT%H%M").replace(tzinfo=dt.timezone.utc)
            best = t if best is None or t > best else best
    return best


def _csv_times(path: Path, col: str, today: dt.date) -> set[str]:
    if not path.exists() or not path.stat().st_size:
        return set()
    out = set()
    with path.open(newline="") as f:
        for r in csv.DictReader(f):
            v = (r.get(col) or "")[:10]
            if v == today.isoformat():
                out.add(r[col])
    return out


def pinn_calls_today(ctx: Ctx) -> int:
    """PinnRadar calls made today (UTC) by any job, from the saved files: outliers polls, the Pinnacle board runs and the
    close snapshots. One call per distinct timestamp."""
    today = ctx.now.date()
    n = len(_csv_times(ctx.live / "outliers" / "pinn_calls.csv", "utc", today))
    for name in ("pinnacle_runs_2026.csv", "pinnacle_2026.csv"):
        n += len(_csv_times(ctx.live / "close" / name, "snap_utc", today))
    return n


def skip_reason(feed: Feed, ctx: Ctx) -> str | None:
    """Why this feed should not run now, or None."""
    if feed.optional_flag and not getattr(ctx, feed.optional_flag, False):
        return f"not requested (tick '{feed.optional_flag}')"
    for need in feed.needs:
        r = ctx.results.get(need)
        if r is None or r.status not in ("ran", "empty", "planned"):
            return f"waiting on {need}, which did not run"
    for name in feed.secrets:
        if not ctx.env.get(name):
            return f"secret {name} is not set"
    if feed.pinn:
        n = pinn_calls_today(ctx)
        if n >= PINN_DAILY_SOFT:
            return f"PinnRadar daily budget used ({n} calls today)"
    if feed.gap and not ctx.force:
        last = last_run(ctx, feed.key, ok_only=not feed.quota)
        if feed.parlay:
            p = newest_parlay(ctx)
            last = max([t for t in (last, p) if t], default=None)
        if last and ctx.now - last < dt.timedelta(minutes=feed.gap_min):
            return f"ran {int((ctx.now - last).total_seconds() // 60)} min ago (guard {feed.gap_min} min; tick force to override)"
    return None


# ------------------------------------------------------------------------------------------ running

def run_feed(feed: Feed, ctx: Ctx, timeout: int | None = None) -> Result:
    timeout = feed.timeout if timeout is None else timeout
    reason = skip_reason(feed, ctx)
    if reason:
        return Result(feed.key, "skipped", reason)
    if ctx.plan:
        return Result(feed.key, "planned", "would run: " + " && ".join(" ".join(["python", *c[1:]]) for c in feed.cmds))
    started = dt.datetime.now(dt.timezone.utc)
    env = {**ctx.env, **feed.env}
    alert = ctx.root / feed.alert_file if feed.alert_file else None
    if alert and alert.exists():
        alert.unlink()
    note, own_skip, empty = "", False, None
    for cmd in feed.cmds:
        print(f"::group::{feed.key}: {' '.join(cmd)}", flush=True)
        try:
            p = subprocess.run(cmd, cwd=ctx.root, env=env, capture_output=True, text=True, timeout=timeout)
            out = (p.stdout or "") + (p.stderr or "")
            code = p.returncode
        except subprocess.TimeoutExpired:
            out, code = "", -1
            note = f"timed out after {timeout // 60} min"
        lines = [scrub(x) for x in out.splitlines()]
        print("\n".join(lines), flush=True)
        print("::endgroup::", flush=True)
        if feed.skip_marker and any(feed.skip_marker in x for x in lines):
            own_skip = True
        empty = empty or next((x for x in lines if any(m in x for m in feed.empty_on)), None)
        bad = next((x for x in lines if any(m in x for m in ("::error::", *feed.fail_on))), None)
        if bad and code == 0:
            return Result(feed.key, "failed", bad.strip()[:200], (dt.datetime.now(dt.timezone.utc) - started).total_seconds())
        if code != 0:
            tail = next((x for x in reversed(lines) if x.strip()), "")
            note = note or f"exit {code}: {tail[:160]}"
            return Result(feed.key, "failed", note, (dt.datetime.now(dt.timezone.utc) - started).total_seconds())
    secs = (dt.datetime.now(dt.timezone.utc) - started).total_seconds()
    if alert and alert.exists():
        msg = scrub(alert.read_text().strip().splitlines()[0] if alert.read_text().strip() else "alert file written")
        return Result(feed.key, "failed", msg[:200], secs)
    if own_skip:
        return Result(feed.key, "skipped", "the tracker's own cadence rule said wait", secs)
    if empty:
        return Result(feed.key, "empty", empty.replace("::warning::", "").strip()[:200], secs)
    return Result(feed.key, "ran", note, secs)


def run_group(feeds: list[Feed], ctx: Ctx) -> list[Result]:
    out = []
    for f in feeds:
        r = run_feed(f, ctx)
        ctx.results[f.key] = r
        out.append(r)
        print(f"[{r.status.upper():7s}] {f.key}: {r.note}".rstrip(), flush=True)
    if not ctx.plan:
        write_ledger(ctx, out)
    return out


def summary_md(group: str, feeds: list[Feed], results: list[Result], ctx: Ctx) -> str:
    by = {r.key: r for r in results}
    icon = {"ran": "ran", "empty": "EMPTY", "failed": "FAILED", "skipped": "skipped", "planned": "would run"}
    head = f"### Refresh all: {group} stage" + (" (plan only, nothing run)" if ctx.plan else "")
    rows = ["| Feed | Tab | Result | Note |", "|---|---|---|---|"]
    for f in feeds:
        r = by[f.key]
        rows.append(f"| {f.label} | {f.tabs} | {icon[r.status]} | {r.note[:140].replace('|', '/')} |")
    return head + "\n\n" + "\n".join(rows) + "\n"


# ------------------------------------------------------------------------------------------ the feeds

PY = sys.executable


def _py(*a: str) -> list[str]:
    return [PY, *a]


def main_feeds() -> list[Feed]:
    """Stage 1 (Python 3.11): lines, picks, grading, Pinnacle, outliers, weather trackers, dashboard file."""
    return [
        Feed("s1_run", "S1 + ATS + best prices (ParlayAPI DK/FD/PrizePicks/Underdog/Sleeper, exchanges)",
             "Player props, Spreads", [_py("scripts/live_s1.py", "run")], quota=True, parlay=True,
             alert_file="data/live/tmp/ALERT", fail_on=("ATS tracker unavailable", "S1 on ParlayAPI unavailable")),
        Feed("s1_grade", "S1 + ATS grading", "Player props, Spreads", [_py("scripts/live_s1.py", "grade")], gap=False),
        Feed("mix_run", "Props mix scoring (reads the snapshot S1 just saved)", "Props mix",
             [_py("scripts/mix_live.py", "run")], needs=("s1_run",)),
        Feed("mix_grade", "Props mix grading", "Props mix", [_py("scripts/mix_live.py", "grade")], gap=False),
        Feed("pinn_board", "Pinnacle prop board (1 PinnRadar call)", "Props mix, Player props",
             [_py("scripts/props_close.py", "board")], quota=True, pinn=True, secrets=("PINN_API",),
             fail_on=("board unavailable",), empty_on=("PINNACLE PROPS EMPTY",)),
        Feed("pinn_close", "Close snapshot, only for games within 60 min of kickoff (PinnRadar + ParlayAPI)",
             "Props mix (CLV)", [_py("scripts/props_close.py", "snapshot")], quota=True, pinn=True, gap_min=10,
             secrets=("PINN_API",), skip_marker="no game kicks off within", fail_on=("snapshot failed",),
             empty_on=("PINNACLE PROPS EMPTY",)),
        Feed("clv", "Props CLV per pick", "Props mix (CLV)", [_py("scripts/props_close.py", "clv")], gap=False),
        Feed("outliers", "Outliers poll and grading (PinnRadar, own 15-min / hourly rule, 55-call cap)", "Outliers",
             [_py("scripts/outliers_live.py", "run"), _py("scripts/outliers_live.py", "grade")], gap=False,
             secrets=("PINN_API",), skip_marker=": skip (", empty_on=("PINNACLE PROPS EMPTY",)),
        Feed("wind", "Wind-unders tracker: record and grade", "Weather totals",
             [_py("scripts/wind_live.py", "record"), _py("scripts/wind_live.py", "grade")]),
        Feed("wind_rain", "Wind/rain tracker C1: record and grade", "Weather totals",
             [_py("scripts/wind_rain_live.py", "record"), _py("scripts/wind_rain_live.py", "grade")]),
        Feed("mix_v2_run", "Props mix v2 scoring (the same snapshot, the newer simulator)", "Simulator",
             [_py("scripts/mix_v2.py", "run")], needs=("s1_run",)),
        Feed("mix_v2_grade", "Props mix v2 grading", "Simulator", [_py("scripts/mix_v2.py", "grade")], gap=False),
        Feed("sim_replays", "Simulator forecast and games to watch, if props mix v2 did not save them (kept if under 20 hours old)", "Simulator", [_py("scripts/sim_replays.py")], gap=False,
             skip_marker="; kept"),
        Feed("int_forward", "Interception paper record (two simulators' calls and the price each could be had at)", "none",
             [_py("scripts/int_forward.py", "run")], quota=True, secrets=("PARLAY_API_KEY",),
             empty_on=("interception prices not downloaded",)),
        Feed("recap", "Weekly recap (tick 'recap' on Tuesday after Monday night)", "Player props",
             [_py("scripts/recap.py")], gap=False, optional_flag="recap"),
    ]


# About 0.6 s a book and at most 5,000 books is about 50 minutes; the 25-minute limit every other step has cut a 120 h run off at
# 2,418 books (2026-12-12). Stays under both the engine job's 90 minutes and the 60-minute rule for how old a book may be.
NOVIG_TIMEOUT = 3300


def engine_feeds(hours: str) -> list[Feed]:
    """Stage 2 (Python 3.13, pinned packages): ESPN injuries, Novig books, DraftKings after Novig, anytime TD prices, engine paper preview."""
    return [
        Feed("injuries", "ESPN injury snapshot (free)", "Engine", [_py("scripts/fetch/injury_snapshot.py")]),
        Feed("novig", f"Novig books (full depth: the six engine markets within {hours} h, other types within 6 h)", "Engine, Props mix prices",
             [_py("scripts/fetch/novig_books.py", "--hours", hours, "--other-hours", "6")],
             timeout=NOVIG_TIMEOUT),
        Feed("dk_after_novig", "DraftKings once more, after Novig (ParlayAPI; read only by test N1)", "none",
             [_py("scripts/fetch/dk_after_novig.py")], quota=True, needs=("novig",), secrets=("PARLAY_API_KEY",),
             empty_on=("DraftKings not downloaded again",)),
        Feed("td_prices", "Anytime TD yes prices (ParlayAPI; read only by the anytime TD paper rule)", "none",
             [_py("scripts/fetch/td_prices.py")], quota=True, secrets=("PARLAY_API_KEY",),
             empty_on=("anytime TD prices not downloaded",)),
        Feed("engine_preview", "Engine paper pre-game view (reads the books just saved)", "Engine",
             [_py("scripts/engine_ingest.py", "2010-2025"), _py("scripts/engine_preview.py")], gap=False,
             needs=("novig",), env={"PYTHONPATH": "scripts"}),
    ]


def agreement_feeds() -> list[Feed]:
    """Stage 3 (Python 3.11): the Agreement ledger, the week's model pairs and the three paper records (F1/F2/F4, anytime touchdown, how many models agree).
    The ledger joins the records of the props mix, the engines, the outliers tracker
    and TabPFN, so it must run after stages 1 and 2 have committed theirs (it once ran before the engine preview and showed no
    Engine A or B sides for the new week)."""
    return [
        Feed("agreement", "Agreement ledger rebuild and grading (reads the records from stages 1 and 2)", "Agreement",
             [_py("scripts/agreement_live.py", "build")], gap=False),
        Feed("model_pairs", "This week's props that match a charted model pair (reads saved prices and forecasts)", "Agreement",
             [_py("scripts/pairs_week.py", "2026")], gap=False),
        Feed("edge_forward", "Paper record of prop rules F1, F2 and F4: new bets, closes, grades", "Backtests",
             [_py("scripts/edge_forward.py", "record", "2026")], gap=False),
        Feed("td_forward", "Paper record of the anytime touchdown rule: new bets, grades", "Backtests",
             [_py("scripts/td_forward.py", "record", "2026")], gap=False),
        Feed("crowd_forward", "Paper record of how many models agree: new sides, closes, grades", "Agreement",
             [_py("scripts/crowd_forward.py", "record", "2026")], gap=False),
    ]


GROUPS: dict[str, Callable] = {"main": lambda ctx: main_feeds(), "engine": lambda ctx: engine_feeds(ctx.hours),
                               "agreement": lambda ctx: agreement_feeds()}


def main(argv: list[str]) -> int:
    import argparse

    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("group", choices=sorted(GROUPS))
    ap.add_argument("--plan", action="store_true", help="show what would run or skip; run nothing, spend nothing")
    ap.add_argument("--force", action="store_true", help="ignore the minimum-gap guard (never the PinnRadar daily cap)")
    ap.add_argument("--recap", action="store_true")
    ap.add_argument("--hours", default="6")
    a = ap.parse_args(argv)
    ctx = Ctx(force=a.force, plan=a.plan, recap=a.recap, hours=a.hours)
    feeds = GROUPS[a.group](ctx)
    results = run_group(feeds, ctx)
    md = summary_md(a.group, feeds, results, ctx)
    print(md)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write(md + "\n")
    return 1 if any(r.status == "failed" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

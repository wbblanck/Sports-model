"""Gate for Refresh all runs started by a timer (docs/scheduler.md). Standard library only: the gate job installs nothing.

A run is "by hand" only when the `manual` (or `plan_only`) box is ticked; everything else is treated as a timer run, so a
request that leaves inputs out gets the limits. Timer runs, in this order:
  1. Cap: more than MAX_DAY timer runs in 24 hours, or MAX_WEEK in 7 days, on main -> disable the workflow and fail. A
     disabled workflow cannot be started, so later calls create no run until a person enables it again.
  2. Game: nothing unless a game of the current NFL week starts within GAME_WITHIN (ESPN; unreadable ESPN -> go on).
  3. Gap: nothing if another timer run refreshed less than COOLDOWN ago.
A timer run from a branch other than main is refused.
"""
from __future__ import annotations

import datetime as dt
import glob
import json
import os
import sys
import urllib.parse
import urllib.request

GAME_WITHIN = dt.timedelta(minutes=90)
COOLDOWN = dt.timedelta(hours=2)
MAX_DAY = 6                                  # the planned jobs peak at 4 a day and 10 a week; the rest is room for tests
MAX_WEEK = 18
TIMER_MARK = "(timer)"                       # in the run name, set by refresh-all.yml
WORKFLOW = "refresh-all.yml"
STARTER_WEEKS = (16, 17, 18)                 # docs/starter_probability_preregistration.md, prospective log
SCOREBOARD = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard"   # no week = the current week


def parse_ts(s: str) -> dt.datetime:
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def over_cap(created: list[dt.datetime], now: dt.datetime) -> str | None:
    """`created`: start times of the timer runs that count, the current one included."""
    day = sum(t > now - dt.timedelta(hours=24) for t in created)
    week = sum(t > now - dt.timedelta(days=7) for t in created)
    if day > MAX_DAY:
        return f"{day} timer runs in 24 hours (limit {MAX_DAY})"
    if week > MAX_WEEK:
        return f"{week} timer runs in 7 days (limit {MAX_WEEK})"
    return None


def game_soon(scoreboard: dict, now: dt.datetime) -> bool:
    return any(e["status"]["type"]["state"] == "pre" and now <= parse_ts(e["date"]) <= now + GAME_WITHIN
               for e in scoreboard.get("events", []))


def starter_week(scoreboard: dict | None, have: list[str], now: dt.datetime) -> str:
    """The week to log, or "" unless a game starts within GAME_WITHIN (so a run days earlier does not log it before the
    game statuses are out), it is one of STARTER_WEEKS and it has no log file yet."""
    if scoreboard is None or not game_soon(scoreboard, now):
        return ""
    week = (scoreboard.get("week") or {}).get("number")
    if week not in STARTER_WEEKS or any(f"2026_wk{week:02d}_" in name for name in have):
        return ""
    return str(week)


def decide(manual: bool, now: dt.datetime, scoreboard: dict | None, created: list[dt.datetime],
           last_refresh: dt.datetime | None) -> tuple[bool, bool, str]:
    """(go, disable, reason). scoreboard None = ESPN could not be read."""
    if manual:
        return True, False, "started by hand: no timer limits"
    cap = over_cap(created, now)
    if cap:
        return False, True, f"{cap}: switching this workflow off"
    if scoreboard is not None and not game_soon(scoreboard, now):
        return False, False, f"no game starts within {int(GAME_WITHIN.total_seconds() // 60)} minutes"
    if last_refresh is not None and now - last_refresh < COOLDOWN:
        return False, False, f"a timer run already refreshed {int((now - last_refresh).total_seconds() // 60)} minutes ago"
    return True, False, "go" if scoreboard is not None else "go (ESPN unreadable, game check skipped)"


# ------------------------------------------------------------------------------------------ GitHub and ESPN

def _get(url: str, token: str | None = None, method: str = "GET") -> dict:
    req = urllib.request.Request(url, method=method, headers={"Accept": "application/vnd.github+json"} if token else {})
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read()
    return json.loads(body) if body else {}


def timer_runs(api: str, token: str, now: dt.datetime) -> list[dict]:
    """Timer runs of this workflow on main in the last 7 days, not older than the last time the workflow was switched
    back on or edited (so re-enabling it starts the count again)."""
    floor = now - dt.timedelta(days=7)
    changed = _get(f"{api}/actions/workflows/{WORKFLOW}", token).get("updated_at")
    if changed:
        floor = max(floor, parse_ts(changed))
    q = urllib.parse.urlencode({"branch": "main", "per_page": 100, "created": f">={floor.astimezone(dt.timezone.utc):%Y-%m-%dT%H:%M:%SZ}"})
    runs = _get(f"{api}/actions/workflows/{WORKFLOW}/runs?{q}", token)["workflow_runs"]
    return [r for r in runs if TIMER_MARK in r["display_title"]]


def last_refresh(api: str, token: str, runs: list[dict], current: str, now: dt.datetime) -> dt.datetime | None:
    """Start time of the newest other timer run within COOLDOWN whose main job ran (green or red)."""
    for r in sorted(runs, key=lambda r: r["created_at"], reverse=True):
        t = parse_ts(r["created_at"])
        if str(r["id"]) == current or now - t >= COOLDOWN:
            continue
        jobs = _get(f"{api}/actions/runs/{r['id']}/jobs", token)["jobs"]
        if any(j["name"] == "main" and j["conclusion"] in ("success", "failure") for j in jobs):
            return t
    return None


def main() -> int:
    manual = os.environ.get("MANUAL") == "true"
    repo, token, current = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"], os.environ["GITHUB_RUN_ID"]
    api = f"https://api.github.com/repos/{repo}"
    now = dt.datetime.now(dt.timezone.utc)
    if not manual and os.environ.get("GITHUB_REF_NAME") != "main":
        print("go=False : a timer run must use main (only runs on main are counted)")
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write("go=false\nstarter_week=\n")
        return 1
    try:
        board = _get(SCOREBOARD)
        if not board.get("events"):
            raise ValueError("no events in the answer")
        game_soon(board, now)                                # a malformed event counts as unreadable too
    except Exception as e:  # noqa: BLE001
        print(f"::warning::ESPN unreadable ({type(e).__name__}: {e})")
        board = None
    created, last = [], None
    if not manual:
        try:
            runs = timer_runs(api, token, now)
            created = [parse_ts(r["created_at"]) for r in runs]
            last = last_refresh(api, token, runs, current, now)
        except Exception as e:  # noqa: BLE001  a window's prices cannot be fetched later, so go on
            print(f"::warning::run limits not checked: GitHub API unreadable ({type(e).__name__}: {e})")
    go, disable, reason = decide(manual, now, board, created, last)
    print(f"go={go} counted_timer_runs={len(created)} : {reason}")
    week = starter_week(board, glob.glob("data/starter_prob/*.csv"), now) if go else ""
    with open(os.environ["GITHUB_OUTPUT"], "a") as f:
        f.write(f"go={'true' if go else 'false'}\nstarter_week={week}\n")
    if disable:
        _get(f"{api}/actions/workflows/{WORKFLOW}/disable", token, method="PUT")
        print(f"::error::Refresh all is now switched off: {reason}. Find the timer that repeated, then use Actions > Refresh all > Enable workflow.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

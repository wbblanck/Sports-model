"""The jobs that used to be started by hand, run inside "Refresh all" (docs/refresh_all.md).

  python scripts/after_week.py check          writes `after_week=` (finished weeks with a job still to do) and `forecast_week=`
                                              (TabPFN forecasts to save now) to $GITHUB_OUTPUT; empty when there is nothing.
                                              Standard library only: the gate job installs nothing.
  python scripts/after_week.py run "15 16"    the after-week jobs for those weeks

A week is finished a day after its last kickoff (the rule of scripts/engine_test_m_weekly.py). Its jobs wait until nflverse has
player stats, snap counts and play-by-play for every game of the week (a missing game would be graded void), and the recap also
waits for every S1 pick of the week to be graded. Each job that succeeds is marked in data/live/after_week/done.json, so it runs
once per week; a failed or waiting one is tried again at the next run. On GitHub, what a job wrote is staged for the commit only
if it succeeded and is thrown away if it failed (a refused forecast must never be saved).
"""
import csv
import datetime as dt
import io
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
SEASON = 2026
SCHEDULE = "https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv"
FIRST_WEEK = 15                       # the first week this runs; earlier ones were done by hand
T2_WEEKS = range(14, 19)              # docs/engine/paper_rules_b12_t2.md
EDGE_WEEKS = range(16, 19)            # docs/edge_forward_rules.md, docs/td_forward_rules.md, docs/crowd_forward_rules.md
FORECAST_WEEKS = range(16, 19)        # Will restarted the TabPFN forecasts for weeks 16-18 (2026-12-22)
FORECAST_HOURS = 6                    # forecasts are saved for games kicking off within this many hours
DONE = ROOT / "data" / "live" / "after_week" / "done.json"

# job name -> the commands for week {w}
JOBS = {
    "engine_test_m": [["scripts/engine_test_m_weekly.py"]],
    "recap": [["scripts/recap.py", "{w}"]],
    "d1_d2": [["scripts/dkfd_rules.py", "interim"]],
    "e1_e2": [["scripts/sharp_soft.py", "interim"]],
    "b12_t2_fills": [["scripts/engine_paper_b12t2.py", "{w}"], ["scripts/engine_paper_b12t2_clv.py"]],
    "model_grid": [["scripts/grid_week.py", str(SEASON), "{w}"]],          # every model on every prop, for the dashboard's chart
    "pair_picks": [["scripts/pairs_graded.py", "week", str(SEASON), "{w}"]],      # the picks of the Agreement page's model pairs, with results
}
REPORTS = {"d1_d2": "docs/dkfd_rules_report.md", "e1_e2": "docs/sharp_soft_report.md"}
OUTPUTS = ["data/live", "docs"]        # where the jobs write


def kickoff_utc(day: str, time: str) -> dt.datetime:
    """nflverse gameday and gametime are Eastern."""
    return dt.datetime.fromisoformat(f"{day}T{time or '00:00'}").replace(tzinfo=ZoneInfo("America/New_York")).astimezone(dt.timezone.utc)


def games(text: str) -> list[tuple[str, int, dt.datetime]]:
    return [(r["game_id"], int(r["week"]), kickoff_utc(r["gameday"], r["gametime"])) for r in csv.DictReader(io.StringIO(text))
            if r["season"] == str(SEASON) and r["game_type"] == "REG"]


def done() -> dict:
    return json.loads(DONE.read_text()) if DONE.exists() else {}


def pending(week: int) -> list[str]:
    have = done().get(str(week), [])
    return [j for j in JOBS if j not in have and not (j == "b12_t2_fills" and week not in T2_WEEKS)
            and not (j in ("model_grid", "pair_picks") and week not in EDGE_WEEKS)]


def due_weeks(rows: list, now: dt.datetime) -> list[int]:
    """Finished weeks from FIRST_WEEK to 18 with a job still to do, oldest first."""
    out = []
    for w in range(FIRST_WEEK, 19):
        kicks = [ko for _, week, ko in rows if week == w]
        if kicks and now - max(kicks) > dt.timedelta(days=1) and pending(w):
            out.append(w)
    return out


def forecast_week(rows: list, now: dt.datetime, live: Path = ROOT / "data" / "live") -> int | None:
    """The week of the next game that kicks off within FORECAST_HOURS and has no saved TabPFN forecast."""
    for gid, w, ko in sorted(rows, key=lambda r: r[2]):
        if w in FORECAST_WEEKS and now < ko <= now + dt.timedelta(hours=FORECAST_HOURS):
            man = live / "tabpfn_forecasts" / f"{SEASON}_w{w:02d}" / "manifest.json"
            if not man.exists() or gid not in json.loads(man.read_text())["games"]:
                return w
    return None


def stats_missing(week: int) -> list[str]:
    """Games of the week with no nflverse player stats, snap counts or play-by-play yet."""
    import nflreadpy as nr

    want = set(nr.load_schedules([SEASON]).filter(game_type="REG", week=week)["game_id"].to_list())
    have = set(nr.load_player_stats([SEASON]).filter(week=week)["game_id"].to_list())
    have &= set(nr.load_snap_counts([SEASON]).filter(week=week)["game_id"].to_list())
    have &= set(nr.load_pbp([SEASON]).filter(week=week)["game_id"].to_list())
    return sorted(want - have)


def s1_picks(week: int, live: Path = ROOT / "data" / "live") -> list[str]:
    """The results of the week's S1 picks."""
    path = live / f"s1_record_{SEASON}.csv"
    if not path.exists():
        return []
    with path.open(newline="") as f:
        return [r["result"] for r in csv.DictReader(f) if r["week"] == str(week)]


def mark(week: int, job: str) -> None:
    state = done()
    state[str(week)] = sorted({*state.get(str(week), []), job})
    DONE.parent.mkdir(parents=True, exist_ok=True)
    DONE.write_text(json.dumps(state, indent=1, sort_keys=True) + "\n")


def built(week: int, live: Path = ROOT / "data" / "live") -> bool:
    """Test M forecasts and engine paper fills of the week exist (engine_test_m_weekly.py can exit 0 without making them)."""
    name = f"{SEASON}_w{week:02d}"
    return (live / "engine_forecasts" / name / "manifest.json").exists() and (live / "engine_paper" / name / "fills.csv").exists()


def graded(week: int, live: Path = ROOT / "data" / "live") -> bool:
    """Nothing left for the chart: it has the week, touchdowns included (grid_week.py exits 0 without them when a forecast file is not there yet), or no
    forecasts were saved before the week's games, so it can never have it."""
    if not list((live / "crowd_forward" / f"{SEASON}_w{week:02d}").glob("manifest_*.json")):
        return True
    f = live / "model_grid" / f"{SEASON}_w{week:02d}.json"
    return f.exists() and bool(json.loads(f.read_text()).get("td_from"))


def picked(week: int, live: Path = ROOT / "data" / "live") -> bool:
    """The same for the model pairs' picks: the week's list is there with its touchdowns, or it can never be."""
    if not list((live / "crowd_forward" / f"{SEASON}_w{week:02d}").glob("manifest_*.json")):
        return True
    f = live / "model_pairs" / f"graded_{SEASON}_w{week:02d}.json"
    return f.exists() and bool(json.loads(f.read_text())["td"])


def confirmed(report: Path) -> bool:
    """The one-time confirm report is written: an interim run must not overwrite it."""
    return report.exists() and ": confirm " in report.read_text().split("\n", 1)[0]


def settle(ok: bool) -> None:
    """On GitHub only (it would destroy local work): stage a successful job's files, or throw a failed one's away."""
    if not os.environ.get("GITHUB_ACTIONS"):
        return
    git = lambda *a: subprocess.run(["git", *a, "--", *OUTPUTS], cwd=ROOT, check=True)  # noqa: E731
    if ok:
        git("add", "-A")
    else:
        git("checkout", "-q")
        git("clean", "-fdq")


def run(weeks: list[int]) -> int:
    env = {**os.environ, "PYTHONPATH": str(ROOT / "scripts")}
    failed = []
    for week in weeks:
        if missing := stats_missing(week):
            print(f"::warning::week {week}: nflverse stats or snap counts are not in yet for {', '.join(missing)}; its jobs wait for the next run")
            continue
        for job in pending(week):
            if job in REPORTS and confirmed(ROOT / REPORTS[job]):
                mark(week, job)
                settle(True)
                continue
            if job == "recap":
                picks = s1_picks(week)
                if not picks:
                    mark(week, job)                              # no S1 pick that week, nothing to write
                    settle(True)
                    continue
                if "pending" in picks:
                    print(f"::warning::week {week} recap waits: an S1 pick is not graded yet")
                    continue
            ok = True
            for cmd in JOBS[job]:
                args = [sys.executable, *[a.format(w=week) for a in cmd]]
                print(f"::group::week {week} {job}: {' '.join(args[1:])}", flush=True)
                ok = subprocess.run(args, cwd=ROOT, env=env).returncode == 0
                print("::endgroup::", flush=True)
                if not ok:
                    break
            if ok:
                if (job != "engine_test_m" or built(week)) and (job != "model_grid" or graded(week)) and (job != "pair_picks" or picked(week)):
                    mark(week, job)
                settle(True)
            else:
                settle(False)
                failed.append(f"week {week} {job}")
                print(f"::error::{job} failed for week {week}; it is tried again at the next run")
    return 1 if failed else 0


def main(argv: list[str]) -> int:
    if argv[:1] == ["run"] and len(argv) == 2:
        return run([int(w) for w in argv[1].split()])
    if argv != ["check"]:
        print(__doc__)
        return 2
    now = dt.datetime.now(dt.timezone.utc)
    try:
        with urllib.request.urlopen(SCHEDULE, timeout=60) as r:
            rows = games(r.read().decode())
        assert rows, "no games in the schedule"
        out = f"after_week={' '.join(map(str, due_weeks(rows, now)))}\nforecast_week={forecast_week(rows, now) or ''}\n"
    except Exception as e:  # noqa: BLE001  the price feeds must still run
        print(f"::error::schedule unreadable, no TabPFN forecasts or after-week jobs this run ({type(e).__name__}: {e})")
        out = "after_week=\nforecast_week=\n"
    print(out, end="")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

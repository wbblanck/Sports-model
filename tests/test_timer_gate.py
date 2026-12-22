"""Hand cases for scripts/timer_gate.py (docs/scheduler.md)."""
import datetime as dt
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import timer_gate as G  # noqa: E402

NOW = G.parse_ts("2026-12-25T17:15:00Z")          # Fri 12:15 PM ET
H = dt.timedelta(hours=1)


def board(*kickoffs, state="pre", week=16):
    return {"week": {"number": week}, "events": [{"date": k, "status": {"type": {"state": state}}} for k in kickoffs]}


def test_game_window():
    assert G.game_soon(board("2026-12-25T18:00Z"), NOW)                       # 45 min ahead
    assert G.game_soon(board("2026-12-25T18:45Z"), NOW)                       # exactly 90
    assert not G.game_soon(board("2026-12-25T18:46Z"), NOW)                   # 91
    assert not G.game_soon(board("2026-12-25T17:00Z"), NOW)                   # already kicked off
    assert not G.game_soon(board("2026-12-25T18:00Z", state="in"), NOW)


def test_caps():
    assert G.over_cap([NOW - i * H for i in range(4)], NOW) is None           # 4 in a day is allowed
    assert "24 hours" in G.over_cap([NOW - i * H for i in range(5)], NOW)
    spread = [NOW - i * 13 * H for i in range(12)]                            # 12 in 7 days, at most 2 a day
    assert G.over_cap(spread, NOW) is None
    assert "7 days" in G.over_cap(spread + [NOW - 160 * H], NOW)
    assert G.over_cap(spread + [NOW - 200 * H], NOW) is None                  # older than a week


def test_planned_weeks_stay_inside_caps():
    """The six jobs of docs/scheduler.md, week 16 through week 17 (ET, Thu 12-24 to Mon 1-4)."""
    days = {"24": ["19:30"], "25": ["12:15", "15:45", "19:15"], "26": ["15:45", "19:15"],
            "27": ["12:15", "15:30", "19:30"], "28": ["19:30"], "31": ["19:30"]}
    times = [G.parse_ts(f"2026-12-{d}T{t}:00-05:00") for d, ts in days.items() for t in ts]
    times += [G.parse_ts(f"2027-01-03T{t}:00-05:00") for t in ("12:15", "15:30", "19:30")]
    times += [G.parse_ts("2027-01-04T19:30:00-05:00")]
    for t in times:
        assert G.over_cap([u for u in times if u <= t], t) is None


def test_decide_order():
    soon, later = board("2026-12-25T18:00Z"), board("2026-12-26T18:00Z")
    five = [NOW - i * H for i in range(5)]
    assert G.decide(True, NOW, later, five, NOW)[:2] == (True, False)         # by hand: no limits
    assert G.decide(False, NOW, soon, [NOW], None)[:2] == (True, False)
    assert G.decide(False, NOW, later, [NOW], None)[:2] == (False, False)     # no game
    assert G.decide(False, NOW, later, five, None)[:2] == (False, True)       # cap is checked even with no game
    assert G.decide(False, NOW, soon, [NOW], NOW - H)[:2] == (False, False)   # refreshed an hour ago
    assert G.decide(False, NOW, soon, [NOW], NOW - 2 * H)[:2] == (True, False)
    assert G.decide(False, NOW, None, [NOW], None)[:2] == (True, False)       # ESPN unreadable


def test_starter_week():
    assert G.starter_week(board(week=16), []) == "16"
    assert G.starter_week(board(week=16), ["data/starter_prob/2026_wk16_20261224T0000Z.csv"]) == ""
    assert G.starter_week(board(week=17), ["data/starter_prob/2026_wk16_x.csv"]) == "17"
    assert G.starter_week(board(week=15), []) == ""
    assert G.starter_week(None, []) == ""


def test_main_disables_and_fails_on_cap(monkeypatch, tmp_path):
    calls = []
    runs = [{"id": i, "display_title": "Refresh all (timer)", "created_at": dt.datetime.now(dt.timezone.utc).isoformat()} for i in range(5)]

    def fake(url, token=None, method="GET"):
        calls.append((method, url))
        if "scoreboard" in url:
            return board()
        if "/runs?" in url:
            return {"workflow_runs": runs + [{"id": 99, "display_title": "Refresh all (by hand)", "created_at": runs[0]["created_at"]}]}
        if url.endswith("/jobs"):
            return {"jobs": []}
        return {}

    out = tmp_path / "out"
    monkeypatch.setattr(G, "_get", fake)
    for k, v in {"MANUAL": "false", "GITHUB_REPOSITORY": "o/r", "GITHUB_TOKEN": "t", "GITHUB_RUN_ID": "0", "GITHUB_OUTPUT": str(out)}.items():
        monkeypatch.setenv(k, v)
    assert G.main() == 1
    assert "go=false" in out.read_text()
    assert ("PUT", "https://api.github.com/repos/o/r/actions/workflows/refresh-all.yml/disable") in calls


def test_nothing_starts_itself():
    """docs/scheduler.md: no schedule, no chained trigger, and only the tests run on a push (to main)."""
    import yaml

    flows = sorted((Path(__file__).resolve().parents[1] / ".github" / "workflows").glob("*.yml"))
    assert flows
    for f in flows:
        on = yaml.safe_load(f.read_text())[True]                        # YAML reads the key `on` as True
        assert not {"schedule", "workflow_run", "repository_dispatch"} & set(on), f.name
        if f.name == "ci.yml":
            assert on["push"] == {"branches": ["main"]}
        else:
            assert "push" not in on, f.name

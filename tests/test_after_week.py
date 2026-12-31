import datetime as dt
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("after_week", ROOT / "scripts" / "after_week.py")
A = importlib.util.module_from_spec(spec)
spec.loader.exec_module(A)

SCHEDULE = """game_id,season,game_type,week,gameday,gametime
2026_14_A_B,2026,REG,14,2026-12-14,20:15
2026_15_C_D,2026,REG,15,2026-12-21,20:15
2026_16_E_F,2026,REG,16,2026-12-24,20:15
2026_16_G_H,2026,REG,16,2026-12-27,13:00
2026_19_I_J,2026,WC,19,2027-01-16,16:30
2025_15_K_L,2025,REG,15,2025-12-14,13:00
"""


@pytest.fixture(autouse=True)
def off_github(monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)    # CI sets it; only the test that stages with git turns it on


def utc(s):
    return dt.datetime.fromisoformat(s).replace(tzinfo=dt.timezone.utc)


def rows():
    return A.games(SCHEDULE)


def test_games_are_this_regular_season_in_utc():
    assert [g for g, _, _ in rows()] == ["2026_14_A_B", "2026_15_C_D", "2026_16_E_F", "2026_16_G_H"]
    assert rows()[1][2] == utc("2026-12-22T01:15")


def test_due_weeks_start_at_15_a_day_after_the_last_kickoff(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "DONE", tmp_path / "done.json")
    assert A.due_weeks(rows(), utc("2026-12-23T01:00")) == []           # under a day after Monday's kickoff
    assert A.due_weeks(rows(), utc("2026-12-23T02:00")) == [15]         # week 14 was done by hand
    assert A.due_weeks(rows(), utc("2026-12-30T00:00")) == [15, 16]     # a week that failed is not lost when the next ends
    for job in A.JOBS:
        A.mark(15, job)
    assert A.due_weeks(rows(), utc("2026-12-30T00:00")) == [16]


def test_the_chart_job_is_for_weeks_16_to_18_and_waits_for_touchdowns(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "DONE", tmp_path / "done.json")
    assert "model_grid" not in A.pending(15) and "model_grid" in A.pending(16) and "model_grid" not in A.pending(19)
    assert A.graded(17, live=tmp_path)                                 # no forecasts saved before the games: never gradable, so not asked again
    (tmp_path / "crowd_forward" / "2026_w17").mkdir(parents=True)
    (tmp_path / "crowd_forward" / "2026_w17" / "manifest_x.json").write_text("{}")
    assert not A.graded(17, live=tmp_path)                             # forecasts there, chart not written yet
    f = tmp_path / "model_grid" / "2026_w17.json"
    f.parent.mkdir()
    f.write_text(json.dumps({"td_from": []}))
    assert not A.graded(17, live=tmp_path)                             # written without touchdowns: run again next time
    f.write_text(json.dumps({"td_from": ["by_model.parquet"]}))
    assert A.graded(17, live=tmp_path)


def test_the_pairs_picks_are_for_weeks_16_to_18_and_wait_for_touchdowns(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "DONE", tmp_path / "done.json")
    assert "pair_picks" not in A.pending(15) and "pair_picks" in A.pending(16) and "pair_picks" not in A.pending(19)
    assert A.picked(17, live=tmp_path)                                 # no forecasts saved before the games
    (tmp_path / "crowd_forward" / "2026_w17").mkdir(parents=True)
    (tmp_path / "crowd_forward" / "2026_w17" / "manifest_x.json").write_text("{}")
    assert not A.picked(17, live=tmp_path)
    f = tmp_path / "model_pairs" / "graded_2026_w17.json"
    f.parent.mkdir()
    for td in (False, True):
        f.write_text(json.dumps({"td": td}))
        assert A.picked(17, live=tmp_path) == td


def test_forecast_week(tmp_path):
    f = lambda now: A.forecast_week(rows(), utc(now), live=tmp_path)    # noqa: E731
    assert f("2026-12-24T18:00") is None                                # 7 h 15 min before kickoff
    assert f("2026-12-25T00:50") == 16                                  # 25 min before
    assert f("2026-12-25T01:20") is None                                # kicked off
    assert f("2026-12-21T20:00") is None                                # week 15: restarted for weeks 16-18 only
    man = tmp_path / "tabpfn_forecasts" / "2026_w16" / "manifest.json"
    man.parent.mkdir(parents=True)
    man.write_text(json.dumps({"games": {"2026_16_E_F": {}}}))
    assert f("2026-12-25T00:50") is None                                # already saved
    assert f("2026-12-27T17:30") == 16                                  # the other game of the week is not


def test_run_marks_only_what_succeeded(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "DONE", tmp_path / "done.json")
    monkeypatch.setattr(A, "ROOT", tmp_path)
    (tmp_path / "ok.py").write_text("")
    (tmp_path / "bad.py").write_text("raise SystemExit(1)")
    monkeypatch.setattr(A, "JOBS", {"good": [["ok.py"]], "bad": [["bad.py"], ["ok.py"]], "recap": [["ok.py"]]})
    monkeypatch.setattr(A, "stats_missing", lambda w: [])
    results = ["pending", "W"]
    monkeypatch.setattr(A, "s1_picks", lambda w: results)
    assert A.run([15]) == 1
    assert A.done() == {"15": ["good"]}                                 # the recap waits for the ungraded pick
    monkeypatch.setattr(A, "JOBS", {"good": [["bad.py"]], "recap": [["ok.py"]]})
    results[0] = "L"
    assert A.run([15]) == 0                                             # "good" is not run again
    assert A.done() == {"15": ["good", "recap"]}


def test_run_waits_for_stats(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "DONE", tmp_path / "done.json")
    monkeypatch.setattr(A, "stats_missing", lambda w: ["2026_15_C_D"])
    assert A.run([15]) == 0
    assert A.done() == {}


def test_s1_picks(tmp_path):
    (tmp_path / "s1_record_2026.csv").write_text("week,result\n15,W\n15,pending\n16,L\n")
    assert A.s1_picks(15, live=tmp_path) == ["W", "pending"]
    assert A.s1_picks(17, live=tmp_path) == []


def test_a_failed_job_leaves_nothing_behind_on_github(tmp_path, monkeypatch):
    import subprocess

    git = lambda *a: subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True, text=True).stdout  # noqa: E731
    git("init", "-q")
    for d in ("data/live", "docs"):
        (tmp_path / d).mkdir(parents=True)
        (tmp_path / d / "old.txt").write_text("old")
    git("add", "-A")
    git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "x")
    write = "import pathlib; pathlib.Path('data/live/{n}').write_text('new'); pathlib.Path('docs/old.txt').write_text('{n}')"
    (tmp_path / "good.py").write_text(write.format(n="good"))
    (tmp_path / "bad.py").write_text(write.format(n="refused") + "\nraise SystemExit(1)")
    monkeypatch.setattr(A, "ROOT", tmp_path)
    monkeypatch.setattr(A, "DONE", tmp_path / "data" / "live" / "after_week" / "done.json")
    monkeypatch.setattr(A, "JOBS", {"good": [["good.py"]], "bad": [["bad.py"]]})
    monkeypatch.setattr(A, "stats_missing", lambda w: [])
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert A.run([15]) == 1
    staged = git("diff", "--cached", "--name-only").split()
    assert staged == ["data/live/after_week/done.json", "data/live/good", "docs/old.txt"]
    assert not (tmp_path / "data" / "live" / "refused").exists()
    assert (tmp_path / "docs" / "old.txt").read_text() == "good"


def test_test_m_is_marked_only_when_the_week_was_built(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "DONE", tmp_path / "done.json")
    monkeypatch.setattr(A, "ROOT", tmp_path)
    (tmp_path / "ok.py").write_text("")
    monkeypatch.setattr(A, "JOBS", {"engine_test_m": [["ok.py"]]})
    monkeypatch.setattr(A, "stats_missing", lambda w: [])
    monkeypatch.setattr(A, "built", lambda w: False)
    assert A.run([15]) == 0 and A.done() == {}
    monkeypatch.setattr(A, "built", lambda w: True)
    assert A.run([15]) == 0 and A.done() == {"15": ["engine_test_m"]}


def test_built_and_confirmed(tmp_path):
    assert not A.built(15, live=tmp_path)
    for p in ("engine_forecasts/2026_w15/manifest.json", "engine_paper/2026_w15/fills.csv"):
        (tmp_path / p).parent.mkdir(parents=True)
        (tmp_path / p).write_text("x")
    assert A.built(15, live=tmp_path)
    r = tmp_path / "r.md"
    assert not A.confirmed(r)
    r.write_text("# Sharp vs soft: INTERIM (descriptive only) 2026 weeks 9-18\nconfirm later\n")
    assert not A.confirmed(r)
    r.write_text("# Sharp vs soft: confirm 2026 weeks 9-18\n")
    assert A.confirmed(r)

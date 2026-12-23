import datetime as dt
import importlib.util
import json
from pathlib import Path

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

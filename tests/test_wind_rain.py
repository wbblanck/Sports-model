"""Wind-and/or-rain tracker C1 (docs/wind_rain_rules.md): thresholds, window, start cut-off, grading reuse."""
import datetime as dt
import random
import sys
from pathlib import Path

from nflbet.execution import wind as W
from nflbet.execution import windrain as C

UTC = dt.timezone.utc
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


def test_thresholds_hand_cases():
    assert C.trigger(14.9, 0.0) == "" and C.trigger(15.0, 0.0) == "wind"
    assert C.trigger(0.0, 0.99) == "" and C.trigger(0.0, 1.0) == "rain"
    assert C.trigger(20.0, 3.0) == "both"
    assert C.trigger(None, 5.0) == "" and C.trigger(20.0, None) == ""


def _hourly(ko, winds, rains):
    start = ko.replace(minute=0)
    return {(start + dt.timedelta(hours=i)).strftime("%Y-%m-%dT%H:00"): (w, r) for i, (w, r) in enumerate(zip(winds, rains))}


def test_window_is_mean_wind_and_summed_rain_over_four_hours():
    ko = dt.datetime(2026, 12, 13, 18, 0, tzinfo=UTC)
    h = _hourly(ko, [10, 14, 16, 20, 99], [0, 0.5, 0.25, 0.25, 50])        # the fifth hour must not count
    w, r = C.window(h, ko)
    assert w == 15.0 and r == 1.0
    assert C.trigger(w, r) == "both"
    ko2 = dt.datetime(2026, 12, 13, 18, 20, tzinfo=UTC)                     # rounds down to the 18:00 hour
    assert C.window(h, ko2) == (15.0, 1.0)


def test_missing_hour_gives_no_forecast():
    ko = dt.datetime(2026, 12, 13, 18, 0, tzinfo=UTC)
    h = _hourly(ko, [10, 14, 16, 20], [0, 0, 0, 0])
    del h["2026-12-13T20:00"]
    assert C.window(h, ko) is None
    h2 = _hourly(ko, [10, None, 16, 20], [0, 0, 0, 0])
    assert C.window(h2, ko) is None


def test_start_cutoff():
    assert not C.counts("2026-12-07T01:20Z")            # tonight's SNF is before the start
    assert C.counts("2026-12-08T01:15Z") and C.counts("2026-12-11T01:15Z")


def test_official_uses_wind_mph_key():
    rows = [{"run_utc": "2026-12-10T10:00Z", "kickoff_utc": "2026-12-11T01:15Z", "game_id": "g", "wind_mph": "16.0"},
            {"run_utc": "2026-12-10T20:00Z", "kickoff_utc": "2026-12-11T01:15Z", "game_id": "g", "wind_mph": ""}]
    assert W.official(rows, key="wind_mph")[0]["run_utc"] == "2026-12-10T10:00Z"   # failed fetch does not replace it


def test_grading_reuses_wind_tracker():
    assert W.grade(40, 44.5, -110.0)[0] == "W" and W.grade(45, 44.5, -110.0)[0] == "L"
    assert W.grade(44, 44, None) == ("P", 0.0)


def test_planted_signal_found_and_noise_not():
    rng = random.Random(7)
    planted = sum(rng.random() < 0.70 for _ in range(300))
    noise = sum(rng.random() < 0.50 for _ in range(300))
    assert W.binom_p_greater(planted, 300) < 0.05
    assert W.binom_p_greater(noise, 300) > 0.05


def test_recorder_imports_and_grades_a_flagged_row():
    import wind_rain_live as R
    off = [{"game_id": "2026_14_X_Y", "week": "14", "kickoff_utc": "2026-12-11T01:15Z", "wind_mph": "16.0",
            "precip_mm": "0.0", "trigger": "wind", "pick": "under", "book": "DraftKings", "dk_total": "40.5",
            "over_price": "-110", "under_price": "-105", "nflverse_total": "40.5", "run_utc": "x"}]
    games = {"2026_14_X_Y": {"home_score": 17, "away_score": 20, "roof": "outdoors"}}
    g = R.grade_rows(off, games)[0]
    assert g["result"] == "W" and abs(g["units"] - 100 / 105) < 1e-9
    games["2026_14_X_Y"]["roof"] = "dome"
    assert R.grade_rows(off, games)[0]["result"] == "void (roof)"

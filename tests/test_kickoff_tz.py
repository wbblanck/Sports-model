"""Known-answer tests for docs/kickoff_timezone_preregistration.md (written before any real residual or spread was read)."""
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import kickoff_tz as K  # noqa: E402

CACHE = "/mnt/project-files/data_snapshots/nflverse_cache_2026-12-10/schedules.parquet"


def X(day, t, home, away, loc="Home", weekday="Sunday", season=2022):
    df = pd.DataFrame([dict(season=season, weekday=weekday, gameday=day, gametime=t, home_team=home, away_team=away, location=loc)])
    return float(K.add_x(df).X.iloc[0])


def test_hand_cases_x():
    assert X("2022-10-02", "13:00", "NE", "SF") == pytest.approx(3.0)        # PT visitor at ET home, 13:00 ET: D_v=4, D_h=1
    assert X("2022-10-03", "20:15", "NE", "SF", weekday="Monday") == pytest.approx(-3.0)   # D_v=3.25, D_h=6.25
    assert X("2022-10-02", "13:00", "NE", "NYJ") == 0.0 and X("2022-10-02", "20:20", "SF", "SEA") == 0.0
    assert X("2022-10-02", "13:00", "SF", "NE") == pytest.approx(-X("2022-10-02", "13:00", "NE", "SF"))   # swap flips sign
    assert X("2022-10-02", "13:00", "NE", "SF", loc="Neutral") == 0.0


def test_missing_clock_is_zero():
    df = pd.DataFrame([dict(season=2022, weekday="Sunday", gameday="2022-10-02", gametime=None, home_team="NE", away_team="SF", location="Home")])
    assert K.add_x(df).X.iloc[0] == 0.0


def test_arizona_dst():
    assert K.body_hour("2022-09-11", 13.0, "ARI") == pytest.approx(10.0)   # during daylight saving Phoenix is 3 h behind Eastern
    assert K.body_hour("2022-11-13", 13.0, "ARI") == pytest.approx(11.0)   # after the clocks change it is 2 h behind
    assert K.body_hour("2022-11-13", 13.0, "DEN") == pytest.approx(11.0)


def test_monday_2005_clock():
    assert K.clock_hours("09:00", "Monday", 2003) == 21.0 and K.clock_hours("09:00", "Monday", 2012) == 9.0
    assert K.clock_hours("09:30", "Sunday", 2022) == 9.5


def test_zone_table_covers_all_codes():
    if not os.path.exists(CACHE):
        pytest.skip("pinned cache not mounted")
    d = pd.read_parquet(CACHE, columns=["season", "home_team", "away_team"])
    d = d[d.season >= 2017]
    assert (set(d.home_team) | set(d.away_team)) <= set(K.ZONE)
    assert "STL" not in K.PACIFIC and "LV" in K.PACIFIC and "OAK" in K.PACIFIC and "IND" in K.EAST


def test_p1_groups_and_sign():
    assert K.p1_group("NE", "SF", "Home", 20.25) == "evening" and K.p1_group("SF", "NE", "Home", 13.0) == "day"
    assert K.p1_group("NE", "SF", "Home", 20.0) == "evening" and K.p1_group("NE", "SF", "Home", 18.0) is None
    assert K.p1_group("NE", "SF", "Neutral", 20.25) is None and K.p1_group("NE", "NYJ", "Home", 20.25) is None
    assert K.p1_group("STL", "NE", "Home", 21.0) is None and K.p1_group("DEN", "SF", "Home", 21.0) is None
    # home favoured by 3 (spread_line +3), home wins by 7 (result +7): home cover margin 4
    assert K.p1_x("SF", "NE", 7, 3.0) == 4.0          # Pacific team at home
    assert K.p1_x("NE", "SF", 7, 3.0) == -4.0         # Pacific team away: the same game seen from the Pacific side
    assert K.p1_x("NE", "SF", -10, 3.0) == 13.0       # Pacific visitor wins by 10 as a 3-point underdog: beats the spread by 13
    assert np.isnan(K.p1_x("SF", "NE", 3, 3.0))       # push removed


def test_leak_no_outcome_columns():
    d = pd.DataFrame([dict(season=2022, weekday="Sunday", gameday="2022-10-02", gametime="13:00", home_team="NE", away_team="SF", location="Home")])
    a = K.add_x(d).X.iloc[0]
    d2 = d.assign(result=40, home_score=50, away_score=10, spread_line=-14.0)
    assert K.add_x(d2).X.iloc[0] == a
    d3 = d.assign(gametime="16:25")
    assert K.add_x(d3).X.iloc[0] != a             # X moves only with the schedule fields


def _design(seed):
    rng = np.random.default_rng(seed)
    n = 1300
    X = rng.choice([0, 0, 0, 0, 1, -1, 2, 3, -3, 1.5], n)
    nn = np.ones(n)
    return rng, nn, X


def test_planted_noise_and_effect():
    covered = 0
    for s in range(100):
        rng, nn, X = _design(s)
        res = rng.normal(0, 13, 1300)
        c, t, se = K.fit_ct(res, nn, X)
        assert abs(t) < 4 * se and abs(c) < 4 * 13 / np.sqrt(1300) * 3
        rng2, nn2, X2 = _design(1000 + s)
        res2 = rng2.normal(0, 13, 1300)
        d = np.abs(res2 - (c * nn2 + t * X2)) - np.abs(res2 - c * nn2)
        cl = np.arange(1300) // 17
        m, lo, hi = K.cluster_boot(d, cl, reps=300)
        covered += lo <= 0 <= hi
    assert covered >= 93
    rng, nn, X = _design(7)
    res = rng.normal(0, 13, 1300) + 0.3 * X
    c, t, se = K.fit_ct(res, nn, X)
    assert abs(t - 0.3) < 2 * se
    res0 = rng.normal(0, 13, 1300)                    # planted effect only on neutral games: X is 0 there, nothing for t to find
    c, t, se = K.fit_ct(res0, nn, X)
    assert abs(t) < 3 * se


def test_zero_terms_identity():
    fair = np.array([3.0, -2.0, 7.5]); c = t = 0.0
    assert np.array_equal(fair + c * np.ones(3) + t * np.array([1.0, 2.0, 3.0]), fair)

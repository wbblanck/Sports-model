"""Known-answer checks for docs/pbp_columns_preregistration.md."""
import numpy as np
import polars as pl

from nflbet.props import pbp_columns as B


def pbp(rows):
    cols = {"season_type": "REG", "season": 2019, "week": 1, "posteam": "KC", "defteam": "DEN", "play_type": "pass", "down": 1, "qtr": 1,
            "score_differential": 0, "no_huddle": 0, "pass_length": None, "run_location": None, "qb_scramble": 0}
    return pl.DataFrame([{**cols, **r} for r in rows], schema_overrides={"pass_length": pl.Utf8, "run_location": pl.Utf8, "down": pl.Float64})


def test_tempo_hand_case_only_neutral_snaps_count():
    rows = [{"no_huddle": 1}] * 4 + [{"no_huddle": 0}] * 6                      # 4 of 10 neutral snaps no-huddle
    rows += [{"no_huddle": 1, "qtr": 4}, {"no_huddle": 1, "down": 4}, {"no_huddle": 1, "score_differential": 9},
             {"no_huddle": 1, "play_type": "punt"}, {"no_huddle": 1, "season_type": "POST"}]   # all excluded
    r = B.tempo_tg(pbp(rows))
    assert r.height == 1 and r["pressures"][0] == 4 and r["dropbacks"][0] == 10


def test_deep_hand_case_sacks_and_missing_length_excluded():
    rows = [{"pass_length": "deep"}] * 2 + [{"pass_length": "short"}] * 8 + [{"pass_length": None}] * 3     # sacks have no length
    r = B.deep_tg(pbp(rows))
    assert r["pressures"][0] == 2 and r["dropbacks"][0] == 10


def test_outside_hand_case_scrambles_and_missing_location_excluded():
    rows = [{"play_type": "run", "run_location": "left"}, {"play_type": "run", "run_location": "right"}, {"play_type": "run", "run_location": "right"}]
    rows += [{"play_type": "run", "run_location": "middle"}] * 7
    rows += [{"play_type": "run", "run_location": "left", "qb_scramble": 1}, {"play_type": "run", "run_location": None}]
    r = B.outside_tg(pbp(rows))
    assert r["pressures"][0] == 3 and r["dropbacks"][0] == 10


def test_factor_point_in_time_and_hand_value():
    def tg(last):       # KC plays DEN in 2019 weeks 1-2 (4 of 10 each) and 2020 week 1 (`last` of 10): the league rate for 2020 is 2019's
        rows = [(2019, 1, 4.0), (2019, 2, 4.0), (2020, 1, float(last))]
        return pl.concat([pl.DataFrame({"team": "KC", "opponent": "DEN", "season": s, "week": w, "t": s * 100 + w,
                                        "pressures": x, "dropbacks": 10.0}) for s, w, x in rows])
    a, b = B.rate_factors(tg(1), "k"), B.rate_factors(tg(9), "k")
    g = lambda f: f.filter(pl.col("season") == 2020)["Q_k"][0]  # noqa: E731
    assert g(a) == g(b)                                 # the game's own plays do not move its factor
    assert abs(g(a) - 1.0) < 1e-9                       # earlier rate 0.4 equals last season's league rate 0.4: ratio 1, factor 1


def test_turf_indicator():
    s = pl.DataFrame({"game_type": ["REG"] * 3, "season": [2019] * 3, "week": [1, 2, 3], "home_team": ["KC", "NYG", "OAK"],
                      "away_team": ["DEN", "DAL", "LV"], "surface": ["fieldturf", "grass", None]})
    t = B.turf(s).filter(pl.col("team") == "KC")
    assert t["X_turf"].to_list() == [1]
    assert B.turf(s).filter(pl.col("team") == "NYG")["X_turf"].to_list() == [0]
    n = B.turf(s).filter(pl.col("week") == 3)
    assert n["X_turf"].to_list() == [0, 0] and n["missing"].all()
    assert set(n["team"]) == {"LV"}                     # OAK is mapped to LV


def test_new_coach_eight_games():
    wk = list(range(1, 19))
    rows = [{"game_type": "REG", "season": 2019, "week": w, "gameday": f"2019-09-{w:02d}", "home_team": "KC", "away_team": "DEN",
             "home_coach": "A" if w <= 12 else "B", "away_coach": "C"} for w in wk]
    s = pl.DataFrame(rows)
    x = B.new_coach(s).filter(pl.col("team") == "KC").sort("week")["X_newcoach"].to_list()
    assert x[:8] == [1] * 8 and x[8:12] == [0] * 4          # coach A: 7 earlier games = new, 8 earlier = not new
    assert x[12:] == [1] * 6                                # coach B takes over mid-season: new again


def test_planted_signal_found_and_noise_not():
    rng = np.random.default_rng(3)
    n = 6000
    proj = rng.uniform(40, 120, n)
    D = np.exp(rng.normal(0, 0.15, n))
    X = rng.integers(0, 2, n).astype(float)
    mk = lambda y: pl.DataFrame({"proj": proj, "actual": y, "D_k": D, "Q_k": np.ones(n), "X_turf": X})  # noqa: E731
    c, d = B.fit(mk(proj * D ** -1.0 + rng.normal(0, 10, n)), "k")
    assert -1.25 <= c <= -0.75 and abs(d) <= 0.5
    e, _ = B.fit(mk(proj * np.exp(0.2 * X) + rng.normal(0, 10, n)), "turf")
    assert 0.15 <= e <= 0.25
    c0, d0 = B.fit(mk(proj + rng.normal(0, 10, n)), "k")
    e0, _ = B.fit(mk(proj + rng.normal(0, 10, n)), "turf")
    assert abs(c0) <= 0.5 and abs(d0) <= 0.5 and abs(e0) <= 0.1
    assert np.allclose(B.adjust(mk(proj), "turf", (0.0, 0.0)), proj)


def test_test_family_has_twelve_tests():
    assert len(B.TESTS) == 12

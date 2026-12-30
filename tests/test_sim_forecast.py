"""Known answers for docs/sim_record.md: one run gives the forecast record and the games to watch. Synthetic data, no network."""
import datetime as dt

import numpy as np
import polars as pl

from nflbet.gamesim import engine as E, fix as FX, forecast as F, package as PK, replays as RP, rules as RU, run as R
from test_gamesim_replays import ROWS, SPARE, SQUAD, _read


def _slate(sample=None):
    """Four games, one at a neutral site, two to a chunk."""
    games = pl.DataFrame({"season": [2026] * 4, "week": [17] * 4, "game_id": [f"g{i}" for i in range(4)], "home_team": ["A", "C", "E", "G"],
                          "away_team": ["B", "D", "F", "H"], "neutral": [False, True, False, False]})
    cols = [f"{s}{f}" for s in "od" for f in E.FACTORS]
    fac = pl.DataFrame([{"game_id": g, "team": t, **{c: 0.0 for c in cols}} for g, h, a in zip(games["game_id"], games["home_team"], games["away_team"]) for t in (h, a)])
    kicks = pl.DataFrame({"season": [2025] * 3, "week": [1] * 3, "y": [70, 75, 80]})
    xps = pl.DataFrame({"season": [2025], "week": [1], "good": [True]})
    ext = RU.Ext(PK._json("gamesim_rules_2025_26_fix.json"), fix=FX.Fix(PK._json("gamesim_fix_2025_26.json"), far=True, pshift=False, fumble=False))
    draws: dict = {}
    out = R.simulate_games(games, fac, E.Tables(PK._json("gamesim_league_2025_26_full.json")), kicks, xps, 0.02, sims=200, seed=202,
                           chunk=400, ext=ext, want_counts=True, draws=draws, sample=sample)
    return (*out, draws["totals"])


def test_keeping_games_from_a_whole_slate_moves_no_number_and_the_kept_games_are_the_runs_own():
    sample = {"keep": 20}
    plain, kept = _slate(), _slate(sample)
    assert plain[0].equals(kept[0]) and all(np.array_equal(a, b) for a, b in zip(plain[1:], kept[1:]))
    margins, totals = kept[1], kept[4]
    assert len(sample["plays"]) == 4
    for g, rows in enumerate(sample["plays"]):
        assert sorted(set(rows[:, 0].astype(int))) == list(range(20))
        for i in range(20):
            p = _read(RP.pack(rows[rows[:, 0] == i]))
            home, away = sum(x["home"] for x in p), sum(x["away"] for x in p)
            assert (home - away, home + away) == (margins[g, i], totals[g, i])


def test_names_go_on_throws_and_runs_by_share_and_change_no_play():
    side = RP.lineup(ROWS, SQUAD, "QB1", 0.05, SPARE)
    sample = {"keep": 200}
    _slate(sample)
    rows = sample["plays"][0]
    named = RP.names(rows, (side, side), 200, np.random.default_rng(1))
    assert np.array_equal(named[:, :-1], rows[:, :-1]) and not rows[:, -1].any()
    kind, who = named[:, 7], named[:, -1].astype(int)
    assert not who[~np.isin(kind, (3, 6, 7, 8))].any()                       # nobody is named on a sack, a kick or a penalty
    for kinds, key, share in (((6, 7, 8), "catch", side["roster"]["ts"]), ((3,), "run", side["roster"]["cs"])):
        got = np.bincount(who[np.isin(kind, kinds)], minlength=len(share))
        assert len(got) == len(side[key]) and np.abs(got / got.sum() - share).max() < 0.03


KICK = dt.datetime(2027, 1, 3, 18, 0, tzinfo=dt.timezone.utc)


def test_the_record_holds_the_runs_own_numbers_and_skips_started_games():
    games = pl.DataFrame({"game_id": ["g1", "g2"], "home_team": ["MIA", "NE"], "away_team": ["BUF", "DEN"], "home_qb_id": ["m", "n"], "away_qb_id": ["a", "d"]})
    sched = pl.DataFrame({"game_type": ["REG"] * 2, "season": [2026] * 2, "week": [17] * 2, "game_id": ["g1", "g2"], "gameday": ["2027-01-03", "2026-12-31"],
                          "gametime": ["13:00", "20:15"]})
    picks = pl.DataFrame({"game_id": ["g1", "g1"], "side": ["away", "home"], "qb_id": ["a", "m"], "phase": ["gameday", "projected"], "espn_taken": ["x", "x"]})
    m = np.array([[-7.0, -3.0, 0.0, 4.0, 10.0]] * 2)
    run = {"games": games, "sched": sched, "picks": picks, "margins": m, "totals": np.array([[30.0, 37.0, 40.0, 44.0, 54.0]] * 2), "sims": 5, "seed": 202}
    data = {"players": pl.DataFrame({"gsis_id": ["a", "m"], "display_name": ["Josh Allen", "Kyle McCord"]}), "pbp": pl.DataFrame({"season": [2026], "week": [16]}),
            "ftn": pl.DataFrame({"season": [2026], "week": [15]})}
    d = F.rows(run, 2026, 17, data, KICK - dt.timedelta(hours=5))
    assert d["game_id"].to_list() == ["g1"]                                                   # g2 has started
    r = d.row(0, named=True)
    assert (r["margin"], r["total"], r["home_win"], r["away_win"]) == (0.8, 41.0, 0.4, 0.4)
    assert (r["margin_lo"], r["margin_hi"], r["total_lo"], r["total_hi"]) == (-5.4, 7.6, 32.8, 50.0)
    assert (r["home_qb"], r["away_qb"], r["phase"], r["pbp_through_week"], r["ftn_through_week"]) == ("Kyle McCord", "Josh Allen", "projected", 16, 15)


def _saved(run_utc, margin):
    return {"run_utc": run_utc, "game_id": "g1", "start_time": "2027-01-03T18:00:00Z", "margin": margin, "total": 44.0, "home_win": 0.6, "away_win": 0.3,
            "margin_lo": -10.0, "margin_hi": 17.0, "total_lo": 30.0, "total_hi": 58.0}


def test_the_last_forecast_before_kickoff_is_graded_against_the_score_and_the_closing_line():
    saved = pl.DataFrame([_saved("2027-01-01T00:00:00Z", 9.0), _saved("2027-01-03T17:30:00Z", 3.0), _saved("2027-01-03T19:00:00Z", -20.0)]).cast(pl.Utf8)
    sched = pl.DataFrame({"game_id": ["g1"], "result": [-4], "total": [60], "spread_line": [2.5], "total_line": [41.5]})
    r = F.results(saved, sched).row(0, named=True)
    assert r["run_utc"] == "2027-01-03T17:30:00Z"
    assert (r["margin_miss"], r["total_miss"], r["close_margin_miss"], r["close_total_miss"]) == (7.0, 16.0, 6.5, 18.5)
    assert (r["margin_in_range"], r["total_in_range"], r["win_brier"]) == (True, False, round((0.6 / 0.9) ** 2, 4))
    tie = F.results(saved, sched.with_columns(result=pl.lit(0))).row(0, named=True)
    assert tie["win_brier"] is None


def test_the_page_shows_the_average_miss_only_once_a_recorded_game_is_final():
    from nflbet.site import more

    assert more.season_table(pl.DataFrame()) == ""
    graded = pl.DataFrame({"margin_miss": ["7.0", "3.0"], "total_miss": ["16.0", "4.0"], "close_margin_miss": ["6.5", "2.5"], "close_total_miss": ["18.5", "3.5"]})
    h = more.season_table(graded)
    assert "Average miss, 2 recorded games" in h and ">5.00<" in h and ">10.00<" in h and ">4.50<" in h and ">11.00<" in h


def test_grading_runs_from_start_to_end(tmp_path, monkeypatch):
    """`mix_v2.py grade` is a live step: every name it uses is there, and the simulator's record is graded after the props."""
    import importlib.util

    import nflreadpy

    from nflbet import config

    spec = importlib.util.spec_from_file_location("mix_v2_script", config.ROOT / "scripts" / "mix_v2.py")
    s = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(s)
    (tmp_path / "docs").mkdir()
    for name in ("PROPS", "RUNS", "RECORD", "GAMES", "RESULTS"):
        monkeypatch.setattr(s.M, name, tmp_path / f"{name}.csv")
    pl.DataFrame({"a": ["1"]}).write_csv(s.M.PROPS)
    pl.DataFrame({"a": ["1"]}).write_csv(s.M.RUNS)
    pl.DataFrame([_saved("2027-01-03T17:00:00Z", 3.0)]).write_csv(s.M.GAMES)
    sched = pl.DataFrame({"game_id": ["g1"], "result": [-4], "total": [60], "spread_line": [2.5], "total_line": [41.5]})
    graded = []
    monkeypatch.setattr(nflreadpy, "load_schedules", lambda **_: sched)
    monkeypatch.setattr(s.ML, "grade", lambda *_: pl.DataFrame({"result": []}))
    monkeypatch.setattr(s.Lv, "record", lambda _: {"W": 0, "L": 0, "P": 0, "units": 0.0, "pending": 0, "void": 0, "win_pct": None})
    monkeypatch.setattr(s.M, "judge", lambda *_: {"n": 0})
    monkeypatch.setattr(s.config, "ROOT", tmp_path)
    monkeypatch.setattr(s.F, "grade", lambda got: graded.append(got) or 1)
    s.do_grade()
    assert graded == [sched] and s.M.RESULTS.exists() and (tmp_path / "docs" / "mix_v2_live.md").exists()


def test_a_started_game_keeps_its_own_run_count():
    before = {"sims": 4000, "games": [{"id": "g1", "win": [0.5, 0.5]}]}
    run = {"games": pl.DataFrame({"game_id": ["g1"], "home_team": ["A"], "away_team": ["B"]}), "sims": 10000,
           "sched": pl.DataFrame({"game_type": ["REG"], "season": [2026], "week": [17], "game_id": ["g1"], "gameday": ["2026-12-31"], "gametime": ["20:15"]}),
           "picks": pl.DataFrame(schema={c: pl.Utf8 for c in ("game_id", "team", "side", "qb_id", "source")}), "report": None}
    old = RP.lineups
    try:
        RP.lineups = lambda *_a, **_k: {}
        d = RP.week(2026, 17, {}, run, KICK, before)
    finally:
        RP.lineups = old
    assert d["sims"] == 10000 and d["games"][0]["sims"] == 4000

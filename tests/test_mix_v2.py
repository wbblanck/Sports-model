"""Known answers for docs/mix_v2_rules.md. Synthetic data only."""
import datetime as dt

import polars as pl
import pytest

from nflbet.gamesim import mix_live as ML, mix_v2 as M

FLAT = {g: [0.0, 1.0, 0.0] for g in ("receiving", "rushing", "passing")}      # the blend is then DraftKings' own price


def props(p_sim, p_mix, p_dk=0.55):
    row = {c: "x" for c in ML.PROP_COLS}
    row.update(an_game_id="1", player_id="p1", market="rec", line=3.5, p_over_dk=p_dk, p_sim=p_sim, p_mix=p_mix, season=2026, week=17)
    return pl.DataFrame([row])


def test_v2_uses_its_own_weights_and_keeps_v1_beside_it():
    d = M.combine(props(0.70, 0.99), props(0.40, 0.61), FLAT)
    assert d.columns == M.PROP_COLS
    assert d["p_sim"][0] == 0.70 and d["p_sim_v1"][0] == 0.40 and d["p_mix_v1"][0] == 0.61
    assert d["p_mix"][0] == pytest.approx(0.55)


def test_the_first_mix_is_put_back_after_a_swap():
    frozen, kept = ML.game_volumes, {}
    fake = lambda season, week, data, sims, seed: (pl.DataFrame({"w": [week]}), "att", "car")  # noqa: E731
    with M._volumes_from(fake, kept, "v2"):
        assert ML.game_volumes(2026, 17, None, 5)[1:] == ("att", "car")
    assert ML.game_volumes is frozen and kept["v2"]["w"][0] == 17
    with pytest.raises(RuntimeError), M._volumes_from(fake, kept, "v2"):
        raise RuntimeError
    assert ML.game_volumes is frozen


def test_a_different_win_total_file_is_refused(tmp_path):
    f = tmp_path / "win_totals.csv"
    f.write_text("season,team,line\n2026,KC,11.5\n")
    with pytest.raises(ValueError, match="not the pinned one"):
        M.win_totals(f)
    assert not f.exists()


def test_game_rows_drop_started_games():
    sched = pl.DataFrame({"game_id": ["a", "b"], "gameday": ["2026-12-27", "2026-12-24"], "gametime": ["13:00", "20:15"]})
    v2 = pl.DataFrame({"season": [2026, 2026], "week": [16, 16], "game_id": ["a", "b"], "home_team": ["KC", "PHI"],
                       "away_team": ["DEN", "HOU"], "fair": [3.0, 1.0], "sim_total": [44.0, 41.0]})
    g = M.game_rows(v2, v2.with_columns(pl.col("fair") - 1), sched, dt.datetime(2026, 12, 26, tzinfo=dt.timezone.utc))
    assert g["game_id"].to_list() == ["a"] and g["start_time"][0] == "2026-12-27T18:00:00Z"
    assert (g["margin_v2"][0], g["margin_v1"][0]) == (3.0, 2.0)


def test_judge_scores_all_three_on_the_same_props():
    base = {c: "0" for c in M.PROP_COLS}
    rows = [dict(base, run_utc="2026-12-27T10:00:00Z", an_game_id="1", week="17", player_id=p, market="rec", line="3.5",
                 p_over_dk="0.5", p_mix=v2, p_mix_v1=v1) for p, v2, v1 in (("p1", "0.8", "0.6"), ("p2", "0.2", "0.4"))]
    pr = pl.DataFrame(rows)
    runs = pl.DataFrame({"run_utc": ["2026-12-27T10:00:00Z"], "an_game_id": ["1"], "start_time": ["2026-12-27T18:00:00Z"],
                         "props_scored": ["2"], "week": ["17"]})
    st = pl.DataFrame({"player_id": ["p1", "p2"], "week": [17, 17], **{m: [None, None] for m in ML.P.STAT}}) \
        .with_columns(pl.Series("rec", [6.0, 1.0]))
    j = M.judge(pr, runs, 2026, st)
    assert j["n"] == 2 and j["ll_v2"] < j["ll_v1"] < j["ll_dk"]


def test_results_take_the_last_forecast_before_kickoff():
    row = lambda run, m: {"run_utc": run, "game_id": "a", "start_time": "2026-12-27T18:00:00Z", "margin_v2": m}
    games = pl.DataFrame([row("2026-12-27T10:00:00Z", "1.0"), row("2026-12-27T17:00:00Z", "2.0"), row("2026-12-27T19:00:00Z", "9.0")])
    sched = pl.DataFrame({"game_id": ["a"], "result": [7], "total": [41], "spread_line": [3.5], "total_line": [44.5]})
    r = M.results(games, sched)
    assert r.height == 1 and r["margin_v2"][0] == "2.0" and (r["actual_margin"][0], r["close_total"][0]) == (7.0, 44.5)

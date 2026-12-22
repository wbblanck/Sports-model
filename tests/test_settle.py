"""Page-build grading and game status on the Pages dashboard (src/nflbet/ui/settle.py, dashboard.game_state).
Hand cases: the numbers below are worked out by hand, no network (nflverse tables are passed in)."""
import datetime as dt

import polars as pl
import pytest

from nflbet import dashboard as D
from nflbet.props import core as P
from nflbet.ui import settle as S

NOW = dt.datetime(2026, 12, 8, 0, 0, tzinfo=dt.timezone.utc)
RUN = "2026-12-03T23:00:00Z"
PAST, FUTURE = "2026-12-06T18:00:00.000Z", "2026-12-08T01:15:00.000Z"


def pick(gid, player, side, line, odds=-110, team="AAA", start=PAST, market="rec"):
    return dict(run_utc=RUN, season="2026", week="13", an_game_id=gid, start_time=start, home="AAA", away="BBB", player=player,
                player_id="id_" + player, team=team, market=market, side=side, line=line, odds=odds)


def runs_for(*games):
    teams = {"g1": ("AAA", "BBB"), "g2": ("CCC", "DDD")}
    return pl.DataFrame([dict(run_utc=RUN, season="2026", week="13", an_game_id=g, start_time=s, home=teams[g][0],
                              away=teams[g][1], props_scored="30") for g, s in games])


def tables(stats_rows, snap_players, final=(("AAA", "BBB"),), stat_teams=("AAA",)):
    sched = pl.DataFrame({"game_type": ["REG"] * 2, "week": [13, 13], "home_team": ["AAA", "CCC"], "away_team": ["BBB", "DDD"],
                          "result": [7 if ("AAA", "BBB") in final else None, None]}, schema_overrides={"result": pl.Int32})
    cols = {m: [] for m in P.STAT}
    for r in stats_rows:
        for m in P.STAT:
            cols[m].append(float(r.get(m, 0)))
    st = pl.DataFrame({"player_id": [r["pid"] for r in stats_rows], "week": [13] * len(stats_rows),
                       "team": [r["team"] for r in stats_rows], **cols}) if stats_rows else None
    if st is not None:
        st = st.with_columns(pl.col("week").cast(pl.Int32))
    sn = pl.DataFrame({"player": snap_players, "team": ["AAA"] * len(snap_players), "week": [13] * len(snap_players)})
    return {"sched": sched, "stats": st, "snaps": sn}


def data_for(picks, runs, rec=None):
    return {"live": D.Path("/nonexistent"), "picks": pl.DataFrame(picks), "runs": runs,
            "rec": rec if rec is not None else pl.DataFrame(), "mix_props": pl.DataFrame(), "mix_runs": pl.DataFrame()}


def test_finished_game_picks_are_graded_by_hand_cases():
    picks = [pick("g1", "Won Under", "under", 4.5), pick("g1", "Lost Over", "over", 6.5), pick("g1", "Pushed", "over", 5.0),
             pick("g1", "Zero Line", "under", 0.5), pick("g1", "Never Played", "over", 2.5), pick("g1", "Hidden", "under", 3.5)]
    # actual receptions: Won Under 3 (<4.5 W), Lost Over 5 (<6.5 L), Pushed 5 (== 5.0 P); Zero Line has no stat row but played
    # (snaps) -> 0 (<0.5, under W); Never Played has no row and no snaps -> void.  Hidden: no row, played -> 0 (<3.5 W).
    t = tables([dict(pid="id_Won Under", team="AAA", rec=3), dict(pid="id_Lost Over", team="AAA", rec=5),
                dict(pid="id_Pushed", team="AAA", rec=5)], ["Zero Line", "Hidden"])
    out = S.display_grades(data_for(picks, runs_for(("g1", PAST))), 2026, t)
    got = {r["player"]: r["result"] for r in out["rec"].iter_rows(named=True)}
    assert got == {"Won Under": "W", "Lost Over": "L", "Pushed": "P", "Zero Line": "W", "Never Played": "void", "Hidden": "W"}
    assert out["newly"]["s1"] == 6 and out["final_ids"] == {"g1"}


def test_unfinished_or_unpublished_games_stay_pending():
    picks = [pick("g1", "A", "under", 4.5), pick("g2", "B", "under", 4.5, start=FUTURE)]
    runs = runs_for(("g1", PAST), ("g2", FUTURE))
    # g1: final score in the schedule but no player stats published yet -> must NOT be graded (it would void every pick)
    t = tables([dict(pid="x", team="ZZZ", rec=1)], [])
    out = S.display_grades(data_for(picks, runs), 2026, t)
    assert out["newly"]["s1"] == 0 and out["final_ids"] == {"g1"}      # final (score in), but not graded: stats missing
    # g2 has not been played: never final, never graded
    assert "g2" not in out["final_ids"]


def test_overlay_never_changes_a_saved_grade_and_adds_new_ones():
    saved = pl.DataFrame({"an_game_id": ["g1", "g1", "g2"], "player_id": ["a", "b", "c"], "market": ["rec"] * 3,
                          "player": ["A", "B", "C"], "start_time": ["1", "1", "2"], "result": ["W", "pending", "pending"],
                          "units": [0.9, 0.0, 0.0]})
    fresh = pl.DataFrame({"an_game_id": ["g1", "g1", "g2", "g3"], "player_id": ["a", "b", "c", "d"], "market": ["rec"] * 4,
                          "player": ["A", "B", "C", "D"], "start_time": ["1", "1", "2", "3"],
                          "result": ["L", "L", "pending", "W"], "units": [-1.0, -1.0, 0.0, 0.9]})
    out, n = S.overlay(saved, fresh)
    r = {x["player"]: (x["result"], x["units"]) for x in out.iter_rows(named=True)}
    assert r["A"] == ("W", 0.9)                  # saved grade kept although a fresh grade says L
    assert r["B"] == ("L", -1.0)                 # pending -> graded
    assert r["C"] == ("pending", 0.0)            # still pending
    assert r["D"] == ("W", 0.9) and n == 2       # picks the saved record never had are added
    assert S.overlay(saved, pl.DataFrame())[1] == 0


def test_apply_failure_keeps_the_saved_record(monkeypatch):
    saved = pl.DataFrame({"an_game_id": ["g1"], "player_id": ["a"], "market": ["rec"], "result": ["pending"]})
    d = data_for([pick("g1", "A", "under", 4.5)], runs_for(("g1", PAST)), rec=saved)

    def boom(*a, **k):
        raise OSError("nflverse unreachable")
    monkeypatch.setattr(S.Lv, "settle_official", boom)
    res = S.apply(d, 2026)
    assert res["ok"] is False and "nflverse unreachable" in res["error"] and d["rec"] is saved
    note = D.settle_note(res)
    assert "Results not refreshed" in note and "saved record only" in note


def test_settle_note_wording():
    assert D.settle_note(None) == ""
    assert "no finished game" in D.settle_note({"ok": True, "newly": 0, "error": None})
    assert "3 picks in finished games graded" in D.settle_note({"ok": True, "newly": 3, "error": None})


def test_game_status_after_kickoff_and_final():
    g = {"an_game_id": "g1", "start_time": PAST, "home": "AAA", "away": "BBB"}
    pending = [dict(result="pending")]
    assert D.game_state(g, pending, NOW)[0] == "locked"                       # kicked off, nothing says it is over
    assert D.game_state(g, pending, NOW, {"g1"})[0] == "final"                # schedule shows a final score
    assert D.game_state(g, [dict(result="W"), dict(result="L")], NOW)[0] == "final"
    up = {"an_game_id": "g2", "start_time": FUTURE, "home": "AAA", "away": "BBB"}
    assert D.game_state(up, pending, NOW, {"g2"})[0] == "open"                # a game that has not started is never final


def test_result_marks():
    assert "✓ W" in D.result_chip(dict(result="W"), True) and "Correct pick" in D.result_chip(dict(result="W"), True)
    assert "✗ L" in D.result_chip(dict(result="L"), True) and "Incorrect pick" in D.result_chip(dict(result="L"), True)
    assert "Upcoming" in D.result_chip(dict(result="pending"), False)
    assert "Locked" in D.result_chip(dict(result="pending"), True)
    assert "Awaiting stats" in D.result_chip(dict(result="pending", _final=True), True)


def test_game_block_labels_and_up_attribute():
    row = dict(player="P", team="AAA", side="under", line=4.5, market="rec", odds=-110.0, be=0.5, p_mkt=0.5, p_model=0.6,
               result="pending", actual=None, inj_against="false", depth_against="false")
    g = {"an_game_id": "g1", "start_time": PAST, "home": "AAA", "away": "BBB"}
    final = D.game_block(g, [row], NOW, final={"g1"})
    assert 'class="game final" data-up="0"' in final and ">Final<" in final and "Awaiting stats" in final
    up = D.game_block(dict(g, start_time=FUTURE), [row], NOW)
    assert 'class="game open" data-up="1"' in up and ">Upcoming<" in up and 'data-up="1"' in up.split("<ul")[1]
    assert 'data-up="0"' in D.game_block(g, [dict(row, result="W")], NOW)
    assert "✓ W" in D.game_block(g, [dict(row, result="W")], NOW, final={"g1"})


def test_upcoming_only_controls_exist():
    assert 'data-uponly="week"' in D.up_button("week") and "Upcoming only" in D.up_button("week")
    assert "uponly" in D.UP_JS and ".upx .game[data-up=\"0\"]" in D.CSS
    assert "st.up==='all'||p.getAttribute('data-up')==='1'" in D.MIX_JS


# ---------------------------------------------------------------- Agreement tab

from nflbet.props import agreement as AG  # noqa: E402
from nflbet.ui import agree as Ag  # noqa: E402

LED_COLS = {"player_id": "x", "player": "x", "kickoff": "x", "week": 13, "game": "AAA|BBB", "market": "rec", "side": "Over", "line": 3.5, "srcs": "A+B", "n_src": 2,
            "phase": "sample", "opp": "", "cost_M": None, "cost_A": 0.5, "cost_B": 0.5, "cost_T": None, "cost_O": None,
            "venue_M": None, "venue_A": "Novig", "venue_B": "Novig", "venue_T": None, "venue_O": None,
            "profit_M": None, "profit_A": None, "profit_B": None, "profit_T": None, "profit_O": None, "y": None, "result": "pending"}


def ledger(*rows):
    base = [dict(LED_COLS, **r) for r in rows]
    return pl.DataFrame(base, schema={k: (pl.Utf8 if isinstance(v, str) or v is None else pl.Float64 if isinstance(v, float) else pl.Int64)
                                      for k, v in LED_COLS.items()} | {c: pl.Float64 for c in ("cost_M", "cost_T", "cost_O", "profit_M", "profit_A",
                                                                                               "profit_B", "profit_T", "profit_O", "y", "line")})


def pw_table():
    cols = {c: 0.0 for c in ("receptions", "receiving_yards", "rushing_yards", "carries", "attempts", "passing_yards", "completions",
                             "rushing_tds", "receiving_tds", "passing_interceptions", "passing_tds")}
    return pl.DataFrame([dict(player_id="won", week=13, team="AAA", **{**cols, "receptions": 5.0}),
                         dict(player_id="lost", week=13, team="AAA", **{**cols, "receptions": 2.0}),
                         dict(player_id="push", week=13, team="BBB", **{**cols, "receptions": 3.5})])


def test_agreement_grading_hand_cases():
    led = ledger(dict(player_id="won", player="W", kickoff="2026-12-06T18:00:00Z"),                 # 5 > 3.5 Over -> win
                 dict(player_id="lost", player="L", kickoff="2026-12-06T18:00:00Z"),               # 2 < 3.5 Over -> loss
                 dict(player_id="push", player="P", kickoff="2026-12-06T18:00:00Z"),               # 3.5 == 3.5 -> push
                 dict(player_id="none", player="V", kickoff="2026-12-06T18:00:00Z"),               # played game, no row -> void
                 dict(player_id="later", player="F", kickoff="2026-12-09T18:00:00Z"),              # not kicked off -> pending
                 dict(player_id="kept", player="K", kickoff="2026-12-06T18:00:00Z", result="loss", y=0.0))   # saved grade stays
    out, n = AG.grade_pending(led, pw_table(), NOW)
    r = dict(zip(out["player"].to_list(), out["result"].to_list()))
    assert r == {"W": "win", "L": "loss", "P": "push", "V": "void", "F": "pending", "K": "loss"} and n == 4
    assert out.filter(pl.col("player") == "W")["profit_A"][0] == 1.0       # (1 - 0.5) / 0.5
    assert out.filter(pl.col("player") == "L")["profit_A"][0] == -1.0
    assert out.filter(pl.col("player") == "K")["y"][0] == 0.0               # not regraded although pw says 0 receptions
    assert AG.grade_pending(led, None, NOW)[1] == 0                         # no nflverse table: nothing graded


def test_agreement_grades_rebuild_the_summary():
    led = ledger(dict(player_id="won", player="W", kickoff="2026-12-06T18:00:00Z"),
                 dict(player_id="lost", player="L", kickoff="2026-12-06T18:00:00Z"))
    old = AG.summarize(led, 2) | {"built_utc": "2026-12-05T12:00:00Z", "graded": False}
    res = S.agreement_grades({"agree_led": led, "agree_sum": old}, NOW, {"pw": pw_table()})
    lab = res["agree_sum"]["phases"]["sample"]["labels"][0]
    assert res["newly"] == 2 and (lab["win"], lab["loss"], lab["pending"]) == (1, 1, 0)
    assert res["agree_sum"]["unmatched_outliers"] == 2 and res["agree_sum"]["built_utc"] == "2026-12-05T12:00:00Z"
    assert S.agreement_grades({"agree_led": led, "agree_sum": old}, NOW, {"pw": pw_table().head(0)})["newly"] == 0


def test_agreement_tab_shows_finished_sides_with_marks_and_drops_kicked_off_from_upcoming():
    led = ledger(dict(player_id="won", player="Winner", kickoff="2026-12-06T18:00:00Z", result="win", y=5.0),
                 dict(player_id="lost", player="Loser", kickoff="2026-12-06T18:00:00Z", result="loss", y=2.0),
                 dict(player_id="wait", player="Waiter", kickoff="2026-12-06T18:00:00Z"),
                 dict(player_id="soon", player="Soonplayer", kickoff="2026-12-09T18:00:00Z"))
    summ = AG.summarize(led, 0) | {"built_utc": "2026-12-05T12:00:00Z", "graded": True}
    html = D.agreement_section({"agree_led": led, "agree_sum": summ, "agree_cur": led.filter(pl.col("kickoff") > "2026-12-05")}, NOW)
    card = lambda name: next(a for a in html.split("<article") if f"<h4>{name}</h4>" in a)  # noqa: E731
    assert "✓ win" in card("Winner") and "actual 5" in card("Winner") and 'data-up="0"' in card("Winner")
    assert "✗ loss" in card("Loser") and "Awaiting stats" in card("Waiter")
    assert "Upcoming" in card("Soonplayer") and 'data-up="1"' in card("Soonplayer")
    assert 'data-agup="up"' in html and 'data-agup="fin"' in html
    # a side listed as open by the job but kicked off since is no longer upcoming
    old = D.agreement_section({"agree_sum": summ, "agree_cur": led.filter(pl.col("player") == "Waiter")}, NOW)
    assert "None at the last build" in old


def test_agreement_settle_note_counts_both():
    assert "4 picks and 1,678 Agreement-tab sides" in D.settle_note({"ok": True, "newly": 4, "agree": 1678, "error": None})
    assert "1 Agreement-tab side in" in D.settle_note({"ok": True, "newly": 0, "agree": 1, "error": None})


def test_agreement_finished_list_keeps_the_newest_games_when_it_is_cut():
    # More finished sides than CAP: the page must keep the newest game's sides, not the oldest game's (a real case: week 13's
    # many 3-flag sides pushed Thursday's week-14 Engine A and B sides off the page when the order was most-flags-first).
    old = [dict(player_id=f"o{i}", player=f"Old{i}", kickoff="2026-12-06T18:00:00Z", n_src=3, srcs="M+A+B") for i in range(Ag.CAP)]
    new = [dict(player_id="n1", player="Newplayer", kickoff="2026-12-11T01:15:00Z", week=14, game="CCC|DDD", n_src=2, srcs="A+B")]
    led = ledger(*old, *new)
    html = Ag.overview(pl.DataFrame(), lambda s: s, led)
    assert "Newplayer" in html and "newest games first" in html
    assert html.count('class="ocard acard') == Ag.CAP


# ---- Spreads, Outliers and the Trends chart use the same page-build grades

SCHED = pl.DataFrame({"game_id": ["a", "b", "c"], "result": [7, 3, None], "spread_line": [3.0, 3.0, 1.0]})


def ats_runs():
    return pl.DataFrame([{"run_utc": "2026-10-10T16:00:00Z", "week": "5", "game_id": g, "start_time": "2026-10-11T17:00:00.000Z", "side": "HOM",
                          "side_is_home": "true", "best_line": "2.5", "best_odds": "-110", "label": "Bet Now"} for g in ("a", "b", "c")])


def test_ats_grades_adds_finished_games_and_keeps_saved_grades():
    d = {"ats_runs": ats_runs(), "ats_rec": pl.DataFrame({"game_id": ["a"], "result_ats": ["L"], "units": ["-1.0"], "clv": ["0.0"],
                                                         "start_time": ["2026-10-11T17:00:00.000Z"], "label": ["Bet Now"], "week": ["5"]})}
    out = S.ats_grades(d, 2026, SCHED)
    r = {x["game_id"]: x for x in out["ats_rec"].iter_rows(named=True)}
    assert out["newly"] == 1 and set(r) == {"a", "b"}                 # c has no final score
    assert r["a"]["result_ats"] == "L"                                # saved grade kept although the score says W
    assert r["b"]["result_ats"] == "W" and float(r["b"]["units"]) == pytest.approx(100 / 110) and float(r["b"]["clv"]) == 0.5
    assert S.ats_grades({"ats_runs": pl.DataFrame()}, 2026, SCHED) == {"newly": 0}


def test_outlier_grades_closes_started_rows_with_the_jobs_own_step():
    cols = S.script("outliers_live").REC_COLS
    row = lambda **k: {c: k.get(c) for c in cols}  # noqa: E731
    rec = pl.DataFrame([row(side_id="late", week="15", status="open", starts="2026-12-20T18:00:00Z", last_pin_utc="2026-12-20T15:00:00Z"),
                        row(side_id="ok", week="15", status="open", starts="2026-12-20T18:00:00Z", last_pin_utc="2026-12-20T17:45:00Z",
                            last_pin_price="2.0", last_pin_other="2.0", best_cost="0.4"),
                        row(side_id="up", week="15", status="open", starts="2026-12-22T01:15:00Z")], schema={c: pl.Utf8 for c in cols})
    out = S.outlier_grades({"out_rec": rec}, dt.datetime(2026, 12, 21, tzinfo=dt.timezone.utc))
    r = {x["side_id"]: x for x in out["out_rec"].iter_rows(named=True)}
    assert [r[k]["status"] for k in ("late", "ok", "up")] == ["no close", "graded", "open"] and out["newly"] == 2
    assert float(r["ok"]["clv_power"]) == pytest.approx(0.25) and out["out_sum"]["open"] == 1
    assert S.outlier_grades({"out_rec": pl.DataFrame()}, dt.datetime.now(dt.timezone.utc)) == {"newly": 0}


def test_all_trackers_chart_reads_the_graded_records(monkeypatch):
    from nflbet.ui import trends as Tr

    def boom(name):
        raise OSError("no nflverse")
    monkeypatch.setattr(Tr.Sl, "script", boom)
    row = {"week": 14, "start_time": "2026-12-13", "result": "W", "units": 0.9}
    units, _ = Tr.tracker_units({"mix_rec": pl.DataFrame([row, dict(row, result="L", units=-1.0, week=15), dict(row, result="pending", units=0.0)]),
                                 "ats_rec": pl.DataFrame({"week": ["15", "15"], "start_time": ["1", "2"], "result_ats": ["W", "W"], "units": ["0.9", "0.9"],
                                                          "label": ["Bet Now", "Monitor"]})})
    assert units["Props mix"] == {14: 0.9, 15: -0.1} and units["ATS Bet Now"] == {15: 0.9}


def test_weather_tab_lists_official_unders_and_survives_no_scores(monkeypatch):
    from nflbet.ui import weather as Wx
    now = dt.datetime(2026, 12, 21, tzinfo=dt.timezone.utc)
    real = S.script

    def fake(name):
        m = real(name)
        m.schedule = lambda: [{"game_id": "2026_14_CHI_MIA", "home_score": 28, "away_score": 24, "roof": "outdoors"}]
        return m
    monkeypatch.setattr(Wx.Sl, "script", fake)
    h = Wx.section(now)
    assert "Wind unders, 8 to 15 knots" in h and "Wind and/or rain unders (C1)" in h and h.count("✗ L") == 2 and "0-1" in h
    assert "Awaiting score" in h

    def broken(name):
        m = real(name)
        m.schedule = lambda: (_ for _ in ()).throw(OSError("down"))
        return m
    monkeypatch.setattr(Wx.Sl, "script", broken)
    assert "Results not shown" in Wx.section(now)

"""Known answers for docs/sim_starters.md. Synthetic data only, no network."""
import datetime as dt
import gzip
import json

import polars as pl

from nflbet.gamesim import replays as RP, starters as ST

SCHED = pl.DataFrame({"game_id": ["g1", "g2"], "season": [2026, 2026], "week": [17, 17], "game_type": ["REG", "REG"],
                      "gameday": ["2027-01-03", "2026-12-31"], "gametime": ["13:00", "20:15"], "home_team": ["MIA", "CIN"],
                      "away_team": ["BUF", "BAL"], "home_qb_id": ["mccord", "burrow"], "away_qb_id": ["allen", "lamar"]})
KICK = dt.datetime(2027, 1, 3, 18, tzinfo=dt.timezone.utc)
NOW = dt.datetime(2027, 1, 2, 12, tzinfo=dt.timezone.utc)          # g2 has been played, g1 has not
CHART = pl.DataFrame({"team": ["MIA", "MIA", "BUF", "CIN"], "pos": ["QB"] * 4, "rank": [2, 1, 1, 1], "espn_id": ["2", "1", "3", "4"]})
IDS = {"1": "willis", "2": "mccord", "3": "allen", "4": "burrow"}


def hurt(**status):
    return pl.DataFrame({"espn_id": [k[1:] for k in status], "status": list(status.values())}, schema={"espn_id": pl.Utf8, "status": pl.Utf8})


def qbs(picks):
    return {(r["team"]): (r["qb_id"], r["source"], r["phase"]) for r in picks.iter_rows(named=True)}


def test_the_chart_beats_the_schedule_and_a_started_game_is_left_alone():
    p = ST.pick(SCHED, 2026, 17, NOW, CHART, hurt(), IDS, NOW)
    assert qbs(p) == {"BUF": ("allen", "espn", "projected"), "MIA": ("willis", "espn", "projected")}
    s = ST.with_starters(SCHED, p)
    assert s["home_qb_id"].to_list() == ["willis", "burrow"] and s["away_qb_id"].to_list() == ["allen", "lamar"]
    assert s.columns == SCHED.columns


def test_an_absent_quarterback_is_passed_over_and_a_questionable_one_is_not():
    assert qbs(ST.pick(SCHED, 2026, 17, NOW, CHART, hurt(e1="Injured Reserve"), IDS, NOW))["MIA"][0] == "mccord"
    assert qbs(ST.pick(SCHED, 2026, 17, NOW, CHART, hurt(e1="Questionable"), IDS, NOW))["MIA"][0] == "willis"


def test_without_an_espn_answer_the_schedule_stands_and_says_so():
    assert qbs(ST.pick(SCHED, 2026, 17, NOW, CHART.filter(pl.col("team") != "MIA"), hurt(), IDS, NOW))["MIA"] == ("mccord", "schedule", "projected")


def test_gameday_needs_a_snapshot_from_inside_the_last_90_minutes():
    late = KICK - dt.timedelta(minutes=25)
    assert qbs(ST.pick(SCHED, 2026, 17, late, CHART, hurt(), IDS, late))["MIA"][2] == "gameday"
    assert qbs(ST.pick(SCHED, 2026, 17, late, CHART, hurt(), IDS, KICK - dt.timedelta(minutes=91)))["MIA"][2] == "projected"


def test_espn_status_replaces_the_report_for_unplayed_teams_only():
    report = pl.DataFrame({"season": [2026] * 3, "week": [17] * 3, "game_type": ["REG"] * 3, "team": ["MIA", "MIA", "CIN"],
                           "gsis_id": ["a", "b", "c"], "position": ["WR", "T", "WR"], "report_status": ["Out", "Out", "Out"]})
    players = pl.DataFrame({"gsis_id": ["a", "b", "c", "d", "e"], "latest_team": ["MIA", "MIA", "CIN", "BUF", "BUF"],
                            "position": ["WR", "T", "WR", "CB", "RB"]})
    said = hurt(e1="Active", e3="Active", e4="Doubtful", e5="Injured Reserve")
    ids = {"1": "a", "3": "c", "4": "d", "5": "e"}
    out = ST.with_injuries(report, 2026, 17, said, ids, players, {"MIA", "BUF"})
    got = {r["gsis_id"]: r["report_status"] for r in out.iter_rows(named=True)}
    assert got == {"b": "Out", "c": "Out", "d": "Doubtful"}          # a now Active, c's team has played, e is on reserve


def test_a_fresh_snapshot_is_reused_and_a_stale_one_fetched(tmp_path):
    d = tmp_path / "depth"
    d.mkdir()
    with gzip.open(d / "20270102T1150Z_w17.json.gz", "wt") as f:
        json.dump({"old": 1}, f)
    parse = lambda body: pl.DataFrame({"k": list(body)})          # noqa: E731 - as many rows as the body has keys
    assert ST._snapshot("depth", 17, NOW, lambda: 1 / 0, tmp_path, parse)[1] == {"old": 1}
    taken, body = ST._snapshot("depth", 17, NOW + dt.timedelta(hours=1), lambda: {"new": 2}, tmp_path, parse)
    assert body == {"new": 2} and (d / "20270102T1300Z_w17.json.gz").exists()
    assert ST._snapshot("depth", 17, NOW + dt.timedelta(hours=3), lambda: 1 / 0, tmp_path, parse)[1] == {"new": 2}
    assert ST._snapshot("depth", 17, NOW + dt.timedelta(hours=5), lambda: {}, tmp_path, parse)[1] == {"new": 2}
    assert not (d / "20270102T1700Z_w17.json.gz").exists()         # an empty answer is not saved


def test_replays_are_redone_for_a_new_quarterback_or_a_new_inactive_list():
    picks = ST.pick(SCHED, 2026, 17, NOW, CHART, hurt(), IDS, NOW)
    kick = ST.kickoffs(SCHED, 2026, 17)
    saved = {"made_utc": "2027-01-02T12:00:00Z", "games": [{"id": "g1", "qb": ["allen", "willis"]}]}
    assert RP.stale(saved, picks, kick, NOW) is None
    assert "quarterback" in RP.stale({**saved, "games": [{"id": "g1", "qb": ["allen", "mccord"]}]}, picks, kick, NOW)
    assert "inactive" in RP.stale(saved, picks, kick, KICK - dt.timedelta(minutes=30))
    assert RP.stale({**saved, "made_utc": "2027-01-03T17:00:00Z"}, picks, kick, KICK - dt.timedelta(minutes=30)) is None


def test_added_players_count_in_the_injury_layer_under_the_reports_position_names():
    from nflbet.gamesim import personnel as P

    report = pl.DataFrame({"season": [2026], "week": [16], "game_type": ["REG"], "team": ["MIA"], "gsis_id": ["old"],
                           "position": ["S"], "report_status": ["Out"]})
    players = pl.DataFrame({"gsis_id": ["old", "new", "res"], "latest_team": ["MIA"] * 3, "position": ["SAF", "SAF", "CB"]})
    out = ST.with_injuries(report, 2026, 17, hurt(e1="Out", e2="Doubtful", e3="Injured Reserve"), {"1": "old", "2": "new", "3": "res"},
                           players, {"MIA"})
    now = out.filter(pl.col("week") == 17)
    assert dict(now.select("gsis_id", "position").iter_rows()) == {"old": "S", "new": "S"}
    assert set(now["position"]) <= P.GROUPS["db"]


def test_a_healthy_scratch_is_no_injury_and_only_keeps_a_quarterback_out_on_gameday():
    body = {"injuries": [{"injuries": [{"status": "Out", "details": {"type": "Coach's Decision"},
                                        "athlete": {"links": [{"href": "https://x/player/_/id/1/name"}]}}]}]}
    assert ST.scratches(body) == {"1"}
    late = KICK - dt.timedelta(minutes=25)
    assert qbs(ST.pick(SCHED, 2026, 17, NOW, CHART, hurt(e1="Out"), IDS, NOW, {"1"}))["MIA"][0] == "willis"
    assert qbs(ST.pick(SCHED, 2026, 17, late, CHART, hurt(e1="Out"), IDS, late, {"1"}))["MIA"][0] == "mccord"
    players = pl.DataFrame({"gsis_id": ["willis"], "latest_team": ["MIA"], "position": ["QB"]})
    report = pl.DataFrame({"season": [2026], "week": [17], "game_type": ["REG"], "team": ["MIA"], "gsis_id": ["willis"],
                           "position": ["QB"], "report_status": ["Questionable"]})
    kept = ST.with_injuries(report, 2026, 17, hurt(e1="Out"), IDS, players, {"MIA"}, {"1"})
    assert kept["report_status"].to_list() == ["Questionable"]

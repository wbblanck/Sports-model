"""Paper record of the interception calls (docs/int_forward_rules.md), on hand cases."""
import datetime as dt

import numpy as np
import polars as pl

from nflbet.gamesim import int_forward as I

NOW = dt.datetime(2026, 12, 31, 20, tzinfo=dt.timezone.utc)
QBS = {"q1": ("g1", {"joe burrow"}, "BAL|CIN", "CIN"), "q2": ("g1", {"gardner minshew"}, "BAL|CIN", "BAL")}


def row(book, player, line, over, under, key="player_interceptions_thrown", **kw):
    return {"bookmaker": book, "market_key": key, "home_team": "Cincinnati Bengals", "away_team": "Baltimore Ravens", "player": player,
            "line": line, "over_price": over, "under_price": under, "period": "FULL", "last_update": "2026-12-31T20:00:00Z", **kw}


def test_book_quotes_match_full_names_only_and_screen():
    rows = [row("draftkings", "Joe Burrow", 0.5, 120, -150),
            row("fanduel", "J. Burrow", 0.5, 130, -160),            # not his full name: never guessed
            row("hardrock", "Gardner Minshew II", 0.5, -110, -110),
            row("betmgm", "Joe Burrow", 0.5, 300, -450),            # de-vigged over under 0.35: screened out
            row("betrivers", "Joe Burrow", 0.5, -130, -130),        # hold 13%: screened out
            row("sleeper", "Joe Burrow", 0.5, 120, -150),           # pick'em app: not a venue here
            row("draftkings", "Joe Burrow", 0.5, 110, -140, period="1H"),
            row("prophetx", "Joe Burrow", 0.5, 125, -145)]
    got = {(r["venue"], r["qb_id"]): r for r in I.book_quotes(rows, QBS, NOW)}
    assert set(got) == {("draftkings", "q1"), ("hardrock", "q2"), ("prophetx", "q1")}
    assert abs(got["draftkings", "q1"]["over_cost"] - 100 / 220) < 1e-4
    assert got["prophetx", "q1"]["under_cost"] > 145 / 245          # its commission is added


def chance(run, p1, version="old_named", game="g1", qb="q1", kickoff="2027-01-01T01:15:00Z"):
    return {"run_utc": run, "code": "x", "season": 2026, "week": 17, "version": version, "game_id": game, "kickoff_utc": kickoff,
            "team": "CIN", "qb_id": qb, "qb": "Joe Burrow", "p1": p1, "p2": 0.05, "p3": 0.0}


def quote(run, venue, over, under, line=0.5, qb="q1"):
    return {"run_utc": run, "game_id": "g1", "qb_id": qb, "venue": venue, "line": line, "over_cost": over, "under_cost": under,
            "over_american": None, "under_american": None}


def frames(ch, qu):
    return pl.DataFrame(ch, schema=I.CHANCE_COLS), pl.DataFrame(qu, schema=I.QUOTE_COLS)


def test_calls_take_the_last_priced_run_before_kickoff_and_the_cheapest_price():
    early, late, after = "2026-12-30T00:00:00Z", "2026-12-31T23:00:00Z", "2027-01-01T02:00:00Z"
    ch = [chance(early, 0.20), chance(late, 0.30), chance(after, 0.90)]
    qu = [quote(early, "draftkings", 0.45, 0.60), quote(late, "draftkings", 0.47, 0.58), quote(late, "novig", None, 0.55),
          quote(late, "hardrock", 0.46, 0.59), quote(after, "draftkings", 0.45, 0.60)]
    c = I.calls(*frames(ch, qu))
    assert c.height == 1
    r = c.row(0, named=True)
    assert (r["run_utc"], r["side"], r["chance"], r["venue"], r["cost"], r["dk_cost"], r["yours_cost"]) == \
        (late, "under", 0.7, "novig", 0.55, 0.58, 0.55)


def test_a_later_run_that_drops_below_the_bar_removes_the_call():
    a, b = "2026-12-30T00:00:00Z", "2026-12-31T23:00:00Z"
    ch = [chance(a, 0.30), chance(b, 0.45)]
    qu = [quote(a, "draftkings", 0.45, 0.60), quote(b, "draftkings", 0.45, 0.60)]
    assert I.calls(*frames(ch, qu)).height == 0


def test_only_a_sportsbook_price_for_that_quarterback_replaces_a_call():
    a, b = "2026-12-30T00:00:00Z", "2026-12-31T23:00:00Z"
    first = [quote(a, "draftkings", 0.45, 0.60)]
    for later in ([], [quote(b, "novig", 0.45, 0.55)], [quote(b, "draftkings", 0.45, 0.60, qb="q2")]):
        c = I.calls(*frames([chance(a, 0.30), chance(b, 0.45), chance(b, 0.30, qb="q2")], first + later))
        assert c.filter(pl.col("qb_id") == "q1").select("run_utc", "cost").rows() == [(a, 0.60)], later
    assert I.calls(*frames([chance(a, 0.30)], [quote(a, "novig", 0.45, 0.55)])).height == 0


def test_a_started_game_is_never_priced_or_saved():
    begun = row("draftkings", "Joe Burrow", 0.5, 120, -150, commence_time="2026-12-31T19:00:00Z")
    ahead = row("hardrock", "Joe Burrow", 0.5, 120, -150, commence_time="2027-01-01T01:16:00Z")
    got = I.book_quotes([begun, ahead], QBS, NOW)
    assert [r["venue"] for r in got] == ["hardrock"]
    # the schedule says Sunday, a book says the game starts today: the earlier time is the kickoff
    moved = {**got[0], "starts": NOW + dt.timedelta(hours=1)}
    sched = chance("unstamped", 0.3, kickoff="2027-01-03T18:00:00Z")
    ch, qu = I.stamped([sched], [moved], NOW, "abc")
    assert (ch[0]["kickoff_utc"], ch[0]["run_utc"], qu[0]["run_utc"]) == ("2026-12-31T21:00:00Z", I.stamp(NOW), I.stamp(NOW)) and "starts" not in qu[0]
    assert I.stamped([sched], [moved], NOW + dt.timedelta(hours=2), "abc") == ([], [])


def test_the_line_is_draftkings_and_its_chance():
    a = "2026-12-30T00:00:00Z"
    ch = [{**chance(a, 0.80), "p2": 0.30}]
    qu = [quote(a, "draftkings", 0.45, 0.60, line=1.5), quote(a, "betmgm", 0.55, 0.50, line=0.5)]
    r = I.calls(*frames(ch, qu)).row(0, named=True)
    assert (r["line"], r["side"], r["chance"], r["venue"]) == (1.5, "under", 0.7, "draftkings")


def results(calls_and_stats):
    a = "2026-12-30T00:00:00Z"
    ch = [chance(a, p, qb=q) | {"qb": n} for q, n, p, _ in calls_and_stats]
    qu = [quote(a, "draftkings", 0.50, 0.625, qb=q) for q, *_ in calls_and_stats]
    c = I.calls(*frames(ch, qu))
    stats = [{"season": 2026, "week": 17, "team": "CIN", "player_id": q, "attempts": 30, "passing_interceptions": y}
             for q, _, _, y in calls_and_stats if y is not None]
    stats.append({"season": 2026, "week": 17, "team": "CIN", "player_id": "other", "attempts": 0, "passing_interceptions": 0})
    snaps = [{"season": 2026, "week": 17, "team": "CIN", "player": n, "offense_snaps": 60} for _, n, _, y in calls_and_stats if y is not None]
    snaps.append({"season": 2026, "week": 17, "team": "CIN", "player": "A Lineman", "offense_snaps": 60})
    return I.graded(c, pl.DataFrame(stats), pl.DataFrame(snaps))


def test_grading_wins_losses_voids_and_returns():
    d = results([("q1", "Joe Burrow", 0.70, 2), ("q2", "Jake Browning", 0.30, 1), ("q3", "Did Not Play", 0.30, None)])
    got = {r["qb_id"]: r for r in d.iter_rows(named=True)}
    assert (got["q1"]["result"], round(got["q1"]["ret"], 3)) == ("win", 1.0)        # over 0.5 at 0.50 a dollar
    assert (got["q2"]["result"], got["q2"]["ret"]) == ("loss", -1.0)
    assert (got["q3"]["result"], got["q3"]["ret"], got["q3"]["actual"]) == ("void", 0.0, None)


def test_nothing_is_graded_before_nflverse_has_the_week():
    c = I.calls(*frames([chance("2026-12-30T00:00:00Z", 0.30)], [quote("2026-12-30T00:00:00Z", "draftkings", 0.45, 0.6)]))
    empty = pl.DataFrame(schema={"season": pl.Int64, "week": pl.Int64, "team": pl.Utf8, "player_id": pl.Utf8, "attempts": pl.Int64,
                                 "passing_interceptions": pl.Int64, "player": pl.Utf8, "offense_snaps": pl.Int64})
    d = I.graded(c, empty, empty)
    assert d["result"].to_list() == [None] and d["ret"].to_list() == [None]


def season(hit: float, seed: int) -> pl.DataFrame:
    rng = np.random.default_rng(seed)
    out = []
    for v in I.VERSIONS:
        for i in range(300):
            win = bool(rng.random() < hit)
            out.append({"version": v, "season": 2027, "week": i % 18 + 1, "result": "win" if win else "loss",
                        "cost": 0.575, "ret": 1 / 0.575 - 1 if win else -1.0})
    return pl.DataFrame(out)


def test_judge_finds_a_planted_edge_and_not_a_coin_flip():
    assert all(r["passed"] for r in I.judge(season(0.70, 1)).values())
    assert not any(r["passed"] for r in I.judge(season(0.575, 2)).values())       # right only as often as the price needs
    few = season(0.70, 1).head(50)
    assert not I.judge(few)["old_named"]["passed"]                                # fewer than the minimum number of calls


def test_record_window():
    assert I.FIRST == (2026, 17) and I.LAST == (2028, 18)
    assert I.parse_stamp(I.stamp(dt.datetime(2026, 12, 31, 1, tzinfo=dt.timezone.utc))).hour == 1


def test_novig_prices_a_side_from_the_other_sides_resting_orders():
    market = {"marketId": "m", "marketType": "INTERCEPTIONS_THROWN", "eventId": "e", "description": "Joe Burrow 0.5 INTERCEPTIONS_THROWN",
              "strike": "0.5", "status": "OPEN", "voids": "FMV", "startsTs": 1798766100000, "fee": {"preGame": {"coefficient": "0.03", "makerCredit": "0"}, "charged": "WHEN_LIVE", "coefficient": "0.06"},
              "outcomes": [{"outcomeId": "o", "name": "Over 0.5"}, {"outcomeId": "u", "name": "Under 0.5"}]}
    other = {**market, "marketId": "n", "description": "J. Burrow 0.5 INTERCEPTIONS_THROWN"}
    book = {"fetched_utc": "2026-12-31T23:00:00+00:00", "seq": 1, "orders": {"o": [{"price": "0.45", "qty": 5000}]}}
    snap = {"events": [{"eventId": "e", "description": "Baltimore Ravens @ Cincinnati Bengals"}], "markets": [market, other],
            "books": {"m": book, "n": book}, "summary": {"catalog_fetched_utc": "2026-12-31T23:00:00+00:00"}}
    r, = I.novig_quotes(snap, QBS)
    assert (r["venue"], r["qb_id"], r["line"], r["over_cost"]) == ("novig", "q1", 0.5, None) and abs(r["under_cost"] - (0.55 + 0.03 * 0.55 * 0.45)) < 2e-5        # with Novig's pregame fee

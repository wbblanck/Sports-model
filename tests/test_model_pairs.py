"""The best model pairs by prop type (scripts/model_pairs.py): hand cases, a planted pair, and the page against its file."""
import datetime as dt
import re
import sys
from pathlib import Path

import numpy as np
import polars as pl

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts")]
import model_pairs as M  # noqa: E402
import pairs_graded as G  # noqa: E402
import pairs_week as W  # noqa: E402

from nflbet.audit import board as Bd  # noqa: E402
from nflbet.site import more  # noqa: E402


def bets(profit: list[float]) -> pl.DataFrame:
    return pl.DataFrame({"season": [2026] * len(profit), "week": [5 + i % 10 for i in range(len(profit))], "game_id": [f"g{i}" for i in range(len(profit))], "profit": profit,
                         "result": ["win" if p > 0 else "loss" for p in profit]})


def test_a_model_likes_a_side_only_when_its_chance_beats_the_price():
    b = pl.DataFrame({"game_id": ["a", "b"], "side": ["over", "under"], "be": [0.52, 0.52], "profit": [1.0, 1.0]})
    ch = pl.DataFrame({"model": ["x", "x", "y", "y"], "game_id": ["a", "b", "a", "b"], "chance": [0.53, 0.53, 0.52, 0.47]})
    assert M.liked(b, ch, ["game_id"], ["x", "y", "z"]).tolist() == [[True, False, False], [False, True, False]]


def test_a_planted_pair_is_found_and_the_limits_are_strict():
    win = [1.0] * 20 + [-1.0] * 6                                    # 26 bets
    d = bets(win + [-1.0] * 30)
    L = np.zeros((56, 3), bool)
    L[:26, 0] = L[:26, 1] = L[26:, 2] = L[26:, 0] = True             # a and b share the winners, a and c the losers
    x = M.best({"2026": (d, L), "2024_25": (d.head(25), L[:25])}, ["a", "b", "c"])
    assert [p["models"] for p in x["pairs"]] == [["a", "b"]] and x["passed"] == {"2026": 1, "2024_25": 0} and x["passed_both"] == 0
    assert x["pairs"][0]["2026"]["n"] == 26 and x["pairs"][0]["2026"]["W"] == 20 and abs(x["pairs"][0]["2026"]["roi"] - 14 / 26) < 1e-4
    assert x["pairs"][0]["2024_25"]["n"] == 25                       # 25 is not more than 25
    assert x["every"]["2026"]["n"] == 56


def test_a_pair_that_passed_both_periods_comes_first():
    d, L = bets([1.0] * 18 + [-1.0] * 12 + [1.0] * 25 + [-1.0] * 5), np.zeros((60, 4), bool)
    L[:30, 0] = L[:30, 1] = L[30:, 2] = L[30:, 3] = True
    old = np.zeros((60, 4), bool)
    old[:30, 0] = old[:30, 1] = True
    x = M.best({"2026": (d, L), "2024_25": (d, old)}, ["a", "b", "c", "d"])
    assert [p["models"] for p in x["pairs"]] == [["a", "b"], ["c", "d"]] and x["passed_both"] == 1 and x["pairs"][1]["2024_25"] is None


def test_the_chart_shows_the_file_one_prop_type_at_a_time():
    d = Bd.model_pairs()
    h = more.pairs(d)
    shown = [m for m in more.PAIR_ORDER if d["props"][m]["pairs"]]
    assert set(more.PAIR_ORDER) == set(d["props"]) and h.count("<h3>") == h.count('class="hm tiles"') == len(shown)
    assert "All props" not in h and "Other props" not in h and "Ringed" not in h
    for m, block in zip(shown, h.split("<h3>")[1:]):
        rows = [*d["props"][m]["pairs"], d["props"][m]["every"]]
        counts = [int(n.replace(",", "")) for n in re.findall(r"<span>([\d,]+)</span></td>", block)]
        assert counts == [r[k]["n"] for r in rows for k in ("2026", "2024_25") if r[k]], m
        assert all(" + ".join(p["models"]) in block for p in d["props"][m]["pairs"])
        by = d["props"][m]["by"]
        assert all(p[by]["n"] > d["enough"] and p[by]["roi"] > d["return"] for p in d["props"][m]["pairs"])


T0 = dt.datetime(2026, 12, 31, 4, tzinfo=dt.timezone.utc)
PAIRS = {"rec": [{"models": ["a", "b"]}, {"models": ["b", "c"]}], "tds": [{"models": ["a", "c"]}]}


def quotes(rows: list[tuple]) -> pl.DataFrame:
    """player, venue, line, over, under, minutes after T0."""
    return pl.DataFrame([{"season": 2026, "week": 17, "game_id": "2026_17_A_B", "player_id": p, "market": "rec", "venue": v, "line": ln, "over": o, "under": u, "t": T0 + dt.timedelta(minutes=m)} for p, v, ln, o, u, m in rows],
                        schema_overrides={"t": pl.Datetime("us", "UTC")})


def test_only_the_newest_prices_of_a_game_count():
    even = [("p", "DraftKings", 3.5, 1.9, 1.9, 0), ("p", "Kalshi", 3.5, 1.9, 1.9, 0)]
    good = W.prop_prices(quotes([*even, ("p", "FanDuel", 3.5, 2.2, 1.7, 0)]))
    assert good.select("venue", "side", "line", "n_ind").rows() == [("FanDuel", "over", 3.5, 2)]
    late = quotes([("p", "FanDuel", 3.5, 2.2, 1.7, -300), ("q", "FanDuel", 1.5, 1.9, 1.9, 0), *even])                  # five hours older than the rest: gone
    assert W.prop_prices(late).height == 0
    pin = W.prop_prices(quotes([*even, ("p", "Pinnacle", 3.5, 2.2, 1.7, 0)]))                                           # Pinnacle counts toward the fair price, but nobody can bet there
    assert pin.select("venue", "side").rows() == [("DraftKings", "under")]


def test_a_newer_download_that_reaches_few_books_does_not_hide_a_price_that_still_stands():
    first = [("p", "DraftKings", 3.5, 1.9, 1.9, 0), ("p", "Kalshi", 3.5, 1.9, 1.9, 0), ("p", "FanDuel", 3.5, 2.2, 1.7, 0)]
    got = lambda *more: [(r["venue"], r["side"]) for r in W.prop_prices(quotes([*first, *more])).iter_rows(named=True)]  # noqa: E731
    assert got(("p", "FanDuel", 3.5, 2.2, 1.7, 40)) == [("FanDuel", "over")]                                          # the same price again, nobody else read
    assert got(("p", "FanDuel", 3.5, 2.0, 1.8, 40)) == []                                                             # it has changed: the others were not read again, so nobody can tell
    assert got(("p", "DraftKings", 3.5, 2.2, 1.7, 40), ("p", "Kalshi", 3.5, 2.2, 1.7, 40), ("p", "FanDuel", 3.5, 2.2, 1.7, 40)) == []      # every book moved to it: no longer better


def test_a_prop_matches_only_when_both_models_of_a_pair_like_it():
    b = pl.DataFrame({"market": ["rec", "rec", "pass_att"], "game_id": ["g"] * 3, "player_id": ["p", "q", "p"], "line": [3.5] * 3, "side": ["over", "under", "over"], "venue": ["FanDuel"] * 3, "be": [0.5] * 3,
                      "n_ind": [2] * 3, "moment": [T0] * 3})
    ch = pl.DataFrame([{"model": m, "market": k, "game_id": "g", "player_id": p, "line": 3.5, "chance": x} for m, k, p, x in
                       (("a", "rec", "p", .6), ("b", "rec", "p", .6), ("c", "rec", "p", .4), ("a", "rec", "q", .6), ("b", "rec", "q", .4), ("c", "rec", "q", .3), ("a", "pass_att", "p", .9))])
    got = {s["player_id"]: s["pairs"] for s in W.matches(b, ch, M.ON, PAIRS)}
    assert got == {"p": [1], "q": [2]}


def test_the_saved_list_agrees_with_the_chart():
    now, d = Bd.pairs_now(), Bd.model_pairs()
    assert all(1 <= k <= len(d["props"][s["prop"]]["pairs"]) for s in now["sides"] for k in s["pairs"])
    assert len({(s["prop"], s["game_id"], s["player_id"]) for s in now["sides"]}) == len(now["sides"]) and not {s["status"] for s in now["sides"]} & set(W.GONE)


def test_the_page_names_the_oldest_price_shown_and_drops_started_games(monkeypatch):
    from nflbet import dashboard as D
    from nflbet.site import page
    def side(n, game, priced, kick):
        return {"prop": "rec", "game_id": game, "player_id": f"x{n}", "side": "over", "line": 2.5, "venue": "DraftKings", "be": .5, "others": 3, "prices_utc": priced, "pairs": [1, n], "player": f"Player {n}",
                "status": None, "kickoff": kick}
    now = {"season": 2026, "week": 17, "made_utc": "", "forecasts": True, "no_forecasts": ["tds"], "priced": {"rec": "2027-01-02T12:00:00+00:00", "tds": "2027-01-02T12:00:00+00:00", "rec_yds": "2027-01-02T12:00:00+00:00"},
           "sides": [side(2, "2026_17_LA_TB", "2026-12-31T12:00:00+00:00", "2027-01-03T18:00:00+00:00"), side(3, "2026_17_KC_LAC", "2027-01-02T12:00:00+00:00", "2027-01-04T01:00:00+00:00")]}
    monkeypatch.setattr(Bd, "pairs_now", lambda: now)
    def shown(day, hour):
        h = page.html(D.load(), dt.datetime(2027, 1, day, hour, tzinfo=dt.timezone.utc))
        h = h[h.index("Best model pairs by prop type"):h.index("Every model by name is on")]
        return {b.split("</h3>")[0]: b for b in h.split("<h3>")[1:]}
    a, b, z = shown(2, 13), shown(3, 19), shown(5, 0)
    assert "2 props match at prices from Thu Dec 31, 7:00 AM ET or later, over a day old. Check them again." in a["Receptions"] and "Player 2" in a["Receptions"]
    assert "1 prop matches at prices from Sat Jan 2, 7:00 AM ET, over a day old" in b["Receptions"] and "Player 2" not in b["Receptions"]
    assert "no prop matches" in z["Receptions"] and "Player" not in z["Receptions"]
    assert "no prop matches at prices from Sat Jan 2, 7:00 AM ET." in a["Receiving yds"] and "no prices saved" in a["Rush attempts"] and "no forecasts saved yet" in a["Anytime TD"]


def test_picks_are_the_settled_bets_both_models_like():
    b = pl.DataFrame({"week": [16] * 4, "market": ["rec"] * 4, "game_id": ["2026_16_A_B"] * 4, "player_id": ["p", "q", "r", "s"], "player": ["P", "Q", "R", "S"], "line": [3.5] * 4, "side": ["over", "under", "over", "over"],
                      "venue": ["FanDuel"] * 4, "be": [.5] * 4, "y": [5.0, 5.0, 1.0, None], "result": ["win", "loss", "loss", "void"], "profit": [1.0, -1.0, -1.0, 0.0]})
    ch = pl.DataFrame([{"model": m, "market": "rec", "game_id": "2026_16_A_B", "player_id": p, "line": 3.5, "chance": x} for m, p, x in
                       (("a", "p", .6), ("b", "p", .6), ("c", "p", .6), ("a", "q", .6), ("b", "q", .4), ("c", "q", .3), ("a", "r", .6), ("a", "s", .9), ("b", "s", .9))])
    rows = G.picks(b, ch, M.ON, {"rec": PAIRS["rec"]})
    assert [(r["player_id"], r["pairs"]) for r in rows] == [("p", [1, 2]), ("q", [2])]               # r: only one model has a forecast; s did not play
    assert G.tally(rows, "rec", 2) == {"n": 2, "W": 1, "L": 1, "roi": 0.0} and G.tally(rows, "rec", 1)["roi"] == 1.0


def test_the_props_mix_never_reads_a_price_later_than_the_pick():
    b = pl.DataFrame({"market": ["rec"], "game_id": ["2026_17_A_B"], "player_id": ["p"], "line": [3.5], "moment": [T0]}, schema_overrides={"moment": pl.Datetime("us", "UTC")})
    ch = pl.DataFrame({"model": ["game_sim_props"], "market": ["rec"], "game_id": ["2026_17_A_B"], "player_id": ["p"], "line": [3.5], "chance": [.5]})
    mix = lambda *q: G.with_mix(b, ch, quotes([("p", "DraftKings", 3.5, *x) for x in q])).filter(pl.col("model") == "props mix")["chance"].to_list()  # noqa: E731
    assert mix((1.5, 2.5, -10)) == mix((1.5, 2.5, -10), (2.5, 1.5, 5)) != mix((2.5, 1.5, -10)) and mix((1.5, 2.5, 5)) == [] == mix((1.5, 2.5, -121))


def test_the_chart_weeks_picks_add_up_to_the_chart():
    past, d = Bd.pair_picks()[0], Bd.model_pairs()
    assert past["weeks"] == [5, 15] and {r["week"] for r in past["picks"]} == set(range(5, 16))
    for m, x in d["props"].items():
        for k, p in enumerate(x["pairs"], 1):
            t, c = G.tally(past["picks"], m, k), p["2026"] or {"n": 0, "W": 0, "L": 0, "roi": 0}
            assert (t["n"], t["W"], t["L"]) == (c["n"], c["W"], c["L"]) and abs(t["roi"] - c["roi"]) < 1e-4, (m, p["models"])


def test_the_2024_and_2025_picks_add_up_to_the_chart():
    [old], d = Bd.pair_picks_before(), Bd.model_pairs()
    assert old["seasons"] == [2024, 2025] and {int(r["game_id"][:4]) for r in old["picks"]} == {2024, 2025}
    for m, x in d["props"].items():
        for k, p in enumerate(x["pairs"], 1):
            t, c = G.tally(old["picks"], m, k), p["2024_25"] or {"n": 0, "W": 0, "L": 0, "roi": 0}
            assert (t["n"], t["W"], t["L"]) == (c["n"], c["W"], c["L"]) and abs(t["roi"] - c["roi"]) < 1e-4, (m, p["models"])


def test_every_saved_result_and_payout_is_right():
    for f in Bd.pair_picks() + Bd.pair_picks_before():
        for r in f["picks"]:
            up = r["y"] - r["line"] if r["side"] == "over" else r["line"] - r["y"]
            assert r["result"] == ("win" if up > 0 else "loss" if up < 0 else "push"), r
            assert abs(r["profit"] - (1 / r["be"] - 1 if up > 0 else -1 if up < 0 else 0)) < 1e-3, r


def test_the_lists_keep_the_weeks_since_apart(monkeypatch):
    from nflbet import dashboard as D
    pick = lambda w, y, k: dict(zip(G.COLS, [w, f"2026_{w:02d}_ARI_NO", "x", "Player X", "rec", "over", 2.5, "DraftKings", .5, y, "win" if y > 2.5 else "loss", 1.0 if y > 2.5 else -1.0, k]))  # noqa: E731
    base = {"chart": {"rec": [["a", "b"], ["b", "c"], ["a", "c"]]}, "cols": G.COLS}
    files = [{**base, "weeks": [5, 15], "picks": [pick(5, 3.0, [1, 2]), pick(15, 1.0, [1])]},
             {**base, "weeks": [16, 16], "td": True, "rebuilt": ["a"], "absent": {"rec": ["c"]}, "picks": [pick(16, 4.0, [1])]}, {**base, "weeks": [17, 17], "td": True, "rebuilt": [], "absent": {}, "picks": [pick(17, 1.0, [1])]}]
    got = more.pair_lists(more.Ctx(D.load(), dt.datetime(2027, 1, 7, tzinfo=dt.timezone.utc)), files)
    [one], [two] = got["p"]["rec|1"]["y"], got["p"]["rec|2"]["y"]
    assert one["t"] == [["On the chart, weeks 5 to 15", "1–1", "+0.0u", 0], ["Since, weeks 16 and 17", "1–1", "+0.0u", 0]]
    assert one["n"] == ["Week 16 forecasts from a were rebuilt after the games."] and [w[0] for w in one["k"]] == ["Week 17", "Week 16", "Week 15", "Week 5"]
    assert two["t"] == [["On the chart, weeks 5 to 15", "1–0", "+1.0u", 1], ["Since, week 17", "No picks", "", 0]] and two["n"] == ["c has no week 16 forecasts."]
    assert "rec|3" not in got["p"] and "had 4" in got["h"][one["k"][1][4][0]]
    assert one["yr"] == "2026" and got["p"]["rec|1"]["w"] == "Receptions"


def test_a_past_picks_team_is_the_one_he_had_then():
    games = [("2024_05_NE_NYJ", "NYJ"), ("2025_01_ARI_NO", "ARI"), ("2025_09_HOU_JAX", "HOU")]
    assert G.then(games, "2025_09_HOU_JAX") == "HOU" and G.then(games, "2025_03_ARI_SF") == "ARI"        # no stat line that week: his last game before
    assert G.then(games, "2025_09_BUF_MIA") == "" and G.then(games, "2024_01_NE_NYJ") == ""             # never a team that is not in the game, or from later


def test_each_chart_column_opens_its_own_picks():
    from nflbet import dashboard as D
    pick = lambda season, w, y, k: dict(zip(G.COLS + ["team"], [w, f"{season}_{w:02d}_ARI_NO", "x", "Player X", "rec", "over", 2.5, "DraftKings", .5, y, "win" if y > 2.5 else "loss", 1.0 if y > 2.5 else -1.0, k, "NO"]))  # noqa: E731
    base = {"chart": {"rec": [["a", "b"], ["b", "c"]]}, "cols": G.COLS}
    now = [{**base, "weeks": [5, 15], "picks": [pick(2026, 5, 3.0, [1])]}]
    before = [{**base, "picks": [pick(2024, 18, 3.0, [1, 2]), pick(2025, 1, 1.0, [1]), pick(2025, 3, 4.0, [1])]}]
    c = more.Ctx(D.load(), dt.datetime(2027, 1, 7, tzinfo=dt.timezone.utc))
    got = more.pair_lists(c, now, before)["p"]
    assert [y["id"] for y in got["rec|1"]["y"]] == ["2026", "2024_25"] and [y["id"] for y in got["rec|2"]["y"]] == ["2024_25"]
    old = got["rec|1"]["y"][1]
    assert old["yr"] == "2024 and 2025" and old["t"] == [["On the chart", "2–1", "+1.0u", 1]]
    assert [w[0] for w in old["k"]] == ["2025 week 3", "2025 week 1", "2024 week 18"]                     # a later season's week 1 is after an earlier one's week 18
    sq = lambda n: {"n": n, "W": n, "L": 0, "games": n, "roi": .5, "lo": None, "hi": None}  # noqa: E731
    d = {"enough": 25, "props": {m: {"pairs": []} for m in more.PAIR_ORDER}}
    d["props"]["rec"] = {"every": {"2026": sq(9), "2024_25": sq(9)}, "pairs": [{"models": ["a", "b"], "2026": sq(1), "2024_25": sq(3)}, {"models": ["b", "c"], "2026": None, "2024_25": sq(1)}]}
    h = more.pairs(d, lists=got)
    assert h.count('data-pair="rec|1"') == 3 and h.count('data-pair="rec|2"') == 2                       # the name and each square with picks, never "Every good price"
    assert 'data-pair="rec|2" data-yr="2026"' not in h and 'data-pair="rec|1" data-yr="2024_25"' in h


def test_a_list_made_for_other_pairs_is_not_shown(tmp_path):
    for f in ("model_pairs.json", "model_pairs_picks.json", "model_pairs_picks_2024_25.json"):
        (tmp_path / "data/backtests").mkdir(parents=True, exist_ok=True)
        (tmp_path / "data/backtests" / f).write_text((ROOT / "data/backtests" / f).read_text())
    assert len(Bd.pair_picks(tmp_path)) == 1 == len(Bd.pair_picks_before(tmp_path))
    f = tmp_path / "data/backtests/model_pairs_picks.json"
    f.write_text(f.read_text().replace('"elo_v1"', '"other"'))
    assert Bd.pair_picks(tmp_path) == []
    f = tmp_path / "data/backtests/model_pairs_picks_2024_25.json"
    f.write_text(f.read_text().replace('"elo_v1"', '"other"'))
    assert Bd.pair_picks_before(tmp_path) == []


def test_a_forecast_saved_after_the_pick_does_not_count():
    b = pl.DataFrame({"market": ["rec"], "game_id": ["g"], "player_id": ["p"], "line": [3.5], "moment": [T0]}, schema_overrides={"moment": pl.Datetime("us", "UTC")})
    ch = pl.DataFrame({"model": ["early", "late", "rebuilt"], "market": ["rec"] * 3, "game_id": ["g"] * 3, "player_id": ["p"] * 3, "line": [3.5] * 3, "chance": [.6] * 3})
    hour = dt.timedelta(hours=1)
    assert sorted(G.in_time(ch, b, {"early": T0 - hour, "late": T0 + hour})["model"]) == ["early", "rebuilt"]

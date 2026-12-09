"""Prop types tab (src/nflbet/ui/proptypes.py): known-answer checks. Display only: no test touches a rule or a record."""
import numpy as np
import polars as pl

from nflbet import dashboard as D
from nflbet.ui import proptypes as P


def bet(game, market, result, profit, stake=1.0, clv=None):
    return {"game": game, "market": market, "result": result, "profit": profit, "stake": stake, "clv": clv, "week": 1}


def test_cell_hand_case():
    rows = [bet("g1", "rec", "W", 0.9), bet("g2", "rec", "L", -1.0), bet("g3", "rec", "W", 0.9),
            bet("g4", "rec", "P", 0.0), bet("g5", "rec", "void", 0.0), bet("g6", "rec", "pending", 0.0)]
    c = P.cell(rows)
    assert (c["n"], c["W"], c["L"], c["P"], c["void"], c["open"]) == (3, 2, 1, 1, 1, 1)
    assert abs(c["profit"] - 0.8) < 1e-9 and abs(c["roi"] - 0.8 / 3) < 1e-9
    assert c["lo"] is None                              # 3 games: no range from under MIN_GAMES games
    assert P.verdict(c) == "thin"


def test_roi_is_profit_over_stake_not_per_bet():
    # engine fills: cost differs per fill, so ROI = profit / total cost, not mean of per-bet returns
    rows = [bet("g1", "rec", "W", 5.0, stake=5.0), bet("g2", "rec", "L", -9.0, stake=9.0)]
    assert abs(P.cell(rows)["roi"] - (-4.0 / 14.0)) < 1e-9


def test_matches_dashboard_summary():
    rec = pl.DataFrame({"result": ["W", "L", "W", "P", "void", "pending", "L"], "units": [0.8, -1.0, 0.7, 0.0, 0.0, 0.0, -1.0],
                        "be": [0.5] * 7})
    s = D.summarize(rec)
    c = P.cell([bet(f"g{i}", "rec", r, u) for i, (r, u) in enumerate(zip(rec["result"], rec["units"]))])
    assert (c["W"], c["L"], c["P"], c["void"], c["open"]) == (s["W"], s["L"], s["P"], s["void"], s["pending"])
    assert abs(c["profit"] - s["units"]) < 1e-9 and abs(c["roi"] - s["roi"]) < 1e-9


def test_planted_signal_is_found_and_noise_is_not():
    rng = np.random.default_rng(5)
    games = np.repeat(np.arange(60), 7)
    # planted: 65% winners at even money, far above zero ROI
    win = rng.random(len(games)) < 0.65
    rows = [bet(f"g{g}", "rec", "W" if w else "L", 1.0 if w else -1.0) for g, w in zip(games, win)]
    assert P.verdict(P.cell(rows)) == "pos"
    # planted: 35% winners
    rows = [bet(f"g{g}", "rec", "W" if w else "L", 1.0 if w else -1.0) for g, w in zip(games, ~win)]
    assert P.verdict(P.cell(rows)) == "neg"
    # noise: fair coins; across many draws the range excludes zero about 5% of the time, not often
    hits = 0
    for t in range(100):
        r = np.random.default_rng(100 + t)
        w = r.random(len(games)) < 0.5
        out = P.bootstrap(games, np.where(w, 1.0, -1.0), np.ones(len(games)), reps=1000, seed=t)
        hits += out[0] > 0 or out[1] < 0
    assert hits <= 15


def test_range_is_wider_when_bets_cluster_in_games():
    rng = np.random.default_rng(9)
    n_games = 30
    outcome = np.where(rng.random(n_games) < 0.5, 1.0, -1.0)            # every bet in a game shares its game's outcome
    games = np.repeat(np.arange(n_games), 10)
    clustered = P.bootstrap(games, np.repeat(outcome, 10), np.ones(300))
    independent = P.bootstrap(np.arange(300), np.repeat(outcome, 10), np.ones(300))
    assert clustered[1] - clustered[0] > 1.8 * (independent[1] - independent[0])


def test_bootstrap_is_deterministic_and_needs_five_games():
    g, p, s = np.repeat(np.arange(10), 3), np.tile([1.0, -1.0, 1.0], 10), np.ones(30)
    assert P.bootstrap(g, p, s) == P.bootstrap(g, p, s)
    assert P.bootstrap(g[:12], p[:12], s[:12]) is None                  # 4 games


def test_breakdown_groups_receiving_and_rushing():
    rows = ([bet(f"g{i}", "rec", "W", 1.0) for i in range(6)] + [bet(f"h{i}", "rec_yds", "L", -1.0) for i in range(6)]
            + [bet(f"k{i}", "rush_att", "L", -1.0) for i in range(6)])
    b = P.breakdown(rows)
    assert b["by_group"]["Receiving"]["n"] == 12 and b["by_group"]["Receiving"]["roi"] == 0.0
    assert b["by_group"]["Rushing"]["n"] == 6 and b["by_group"]["Rushing"]["roi"] == -1.0
    assert "Passing" not in b["by_group"] and b["all"]["n"] == 18


def test_mix_rows_use_pinnacle_clv_only():
    rec = pl.DataFrame({"an_game_id": ["a", "a"], "player_id": ["p1", "p2"], "market": ["rec", "rec"], "side": ["over", "over"],
                        "result": ["W", "L"], "units": ["0.9", "-1.0"], "week": ["9", "9"]})
    clv = pl.DataFrame({"an_game_id": ["a", "a"], "player_id": ["p1", "p1"], "market": ["rec", "rec"], "side": ["over", "over"],
                        "source": ["dk", "pinnacle"], "clv_ev": ["0.5", "0.02"]})
    rows = P.mix_rows(rec, clv)
    assert [r["clv"] for r in rows] == [0.02, None]


def test_section_builds_from_empty_and_from_records():
    assert "No graded bets yet" in P.section({})
    rec = pl.DataFrame({"an_game_id": [f"g{i}" for i in range(8)], "player_id": ["p"] * 8, "market": ["rec"] * 8, "side": ["over"] * 8,
                        "result": ["W"] * 5 + ["L"] * 3, "units": ["0.9"] * 5 + ["-1.0"] * 3, "week": ["9"] * 8})
    html = P.section({"mix_rec": rec})
    assert "Props mix" in html and "Receptions" in html and "5-3" in html and "too few" in html
    assert "<script" not in html

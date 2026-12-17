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


def _fills(rows):
    cols = ["engine", "week", "game_id", "player_id", "player", "market", "line", "side", "p", "all_in", "edge", "cost", "market_id",
            "book_stamp", "result", "profit", "main"]
    return pl.DataFrame(rows, schema=cols, orient="row")


def test_main_line_rows_are_a_subset_of_the_engine_rows():
    rows = [["A", "11", "g1", "p1", "P One", "rec", "5.5", "Over", "0.6", "0.5", "0.1", "5.0", "m1", "s", "win", "5.0", True],
            ["A", "11", "g1", "p1", "P One", "rec", "6.5", "Over", "0.5", "0.4", "0.1", "4.0", "m2", "s", "loss", "-4.0", False],
            ["B", "11", "g2", "p2", "P Two", "rush_yds", "40.5", "Under", "0.6", "0.5", "0.1", "5.0", "m3", "s", "loss", "-5.0", True]]
    out = P.tracker_rows({"engine_fills": _fills(rows)})
    assert [r["market"] for r in out["A"]] == ["rec", "rec"] and [r["market"] for r in out["A_main"]] == ["rec"]
    assert out["A_main"][0]["profit"] == 5.0 and out["A_main"][0]["stake"] == 5.0
    assert len(out["B"]) == 1 and len(out["B_main"]) == 1
    assert P.cell(out["A"])["n"] == 2 and P.cell(out["A_main"])["n"] == 1


def test_no_main_column_means_no_main_rows():
    rows = [["A", "11", "g1", "p1", "P One", "rec", "5.5", "Over", "0.6", "0.5", "0.1", "5.0", "m1", "s", "win", "5.0", True]]
    out = P.tracker_rows({"engine_fills": _fills(rows).drop("main")})
    assert out["A"] and out["A_main"] == []


def test_engine_fills_main_marks_by_market_id(monkeypatch, tmp_path):
    fills = pl.DataFrame({"week": ["11", "11"], "book_stamp": ["s1", "s1"], "market_id": ["m1", "m2"]})
    monkeypatch.setattr(D.ML, "main_ids_for_snapshots", lambda folders: {"m1"})
    out = D.engine_fills_main(fills, tmp_path)
    assert out["main"].to_list() == [True, False]
    assert D.engine_fills_main(fills, None).columns == fills.columns         # no books folder: unchanged


def test_b12_and_t2_fills_sit_in_their_own_rows_and_never_in_engine_rows():
    rows = [["B12", "14", "g1", "p1", "P One", "pass_att", "30.5", "Over", "0.6", "0.5", "0.1", "5.0", "m1", "s", "win", "5.0", True],
            ["T2", "14", "g1", "p1", "P One", "pass_att", "30.5", "Under", "0.6", "0.5", "0.1", "5.0", "m1", "s", "loss", "-5.0", True],
            ["T2", "14", "g1", "p2", "P Two", "rec", "4.5", "Over", "0.6", "0.5", "0.1", "5.0", "m2", "s", "loss", "-5.0", False]]
    out = P.tracker_rows({"engine_fills_b12t2": _fills(rows)})
    assert len(out["B12"]) == 1 and len(out["T2"]) == 2 and len(out["T2_main"]) == 1 and out["B12"][0]["clv"] is None
    assert out["A"] == [] and out["B"] == []                       # the existing portfolios are untouched
    assert all(k in P.TRACKERS for k in ("B12", "B12_main", "T2", "T2_main"))
    assert P.section({"engine_fills_b12t2": _fills(rows)})         # builds from only the new rows


def test_b12_t2_clv_is_read_from_its_own_file_and_matched_on_the_contract():
    rows = [["B12", "14", "g1", "p1", "P One", "pass_att", "30.5", "Over", "0.6", "0.5", "0.1", "5.0", "m1", "s", "win", "5.0", True],
            ["T2", "14", "g1", "p1", "P One", "pass_att", "30.5", "Under", "0.6", "0.5", "0.1", "5.0", "m1", "s", "loss", "-5.0", True]]
    clv = pl.DataFrame({"engine": ["B12", "T2"], "week": ["14", "14"], "player_id": ["p1", "p1"], "market": ["pass_att", "pass_att"],
                        "line": ["30.5", "30.5"], "side": ["Over", "Under"], "close_utc": ["x", None], "clv": [0.04, None]},
                       schema={"engine": pl.Utf8, "week": pl.Utf8, "player_id": pl.Utf8, "market": pl.Utf8, "line": pl.Utf8,
                               "side": pl.Utf8, "close_utc": pl.Utf8, "clv": pl.Float64})
    out = P.tracker_rows({"engine_fills_b12t2": _fills(rows), "engine_clv_b12t2": clv})
    assert out["B12"][0]["clv"] == 0.04 and out["T2"][0]["clv"] is None      # no close, no CLV


# ---------------------------------------------------------------------------------------------- heat map and agreement rows

def _led(rows):
    base = {"week": 14, "game": "g", "market": "rec", "result": "win", "cost_M": None, "cost_A": None, "cost_B": None, "cost_T": None, "cost_O": None}
    return pl.DataFrame([{**base, **r} for r in rows], schema_overrides={f"cost_{f}": pl.Float64 for f in "MABTO"})


def test_heat_strength_follows_roi_and_fades_when_thin():
    big = {"roi": 0.60, "n": 80, "lo": 0.1, "hi": 1.0}
    small = {"roi": 0.15, "n": 80, "lo": -0.2, "hi": 0.5}
    thin = {"roi": 0.60, "n": 5, "lo": None, "hi": None}
    assert P.heat_style(big) == "--h:1.000"                        # capped at +/-30% ROI
    assert P.heat_style(small) == "--h:0.500"
    assert P.heat_style(thin) == "--h:0.350"                       # 35% of full: too few bets to glow
    assert P.heat_style({**small, "roi": -0.15}) == "--h:0.500"    # direction is the class, strength is |ROI|


def test_agreement_prices_cheapest_and_dearest_flag():
    led = _led([{"srcs": "A+B", "cost_A": 0.40, "cost_B": 0.50, "result": "win"},
                {"srcs": "A+B", "cost_A": 0.40, "cost_B": 0.50, "result": "loss"}])
    cheap = P.agree_pick_rows(led, "cheap")
    dear = P.agree_pick_rows(led, "dear")
    assert abs(cheap[0]["profit"] - 1.5) < 1e-9 and abs(dear[0]["profit"] - 1.0) < 1e-9     # (1-c)/c at 0.40 and 0.50
    assert cheap[1]["profit"] == dear[1]["profit"] == -1.0


def test_agreement_rollups_and_exact_combos_do_not_overlap_wrongly():
    rows = [{"srcs": s, "n_src": len(s.split("+")), "result": "W", "market": "rec", "game": f"g{i}", "profit": 1.0, "stake": 1.0, "clv": None, "week": 14}
            for i, s in enumerate(["A", "A+B", "A+B", "A+B+O", "M+A+B+O"])]
    g = {k: rs for k, _, rs in P.agree_groups(rows)}
    assert len(g["1"]) == 1 and len(g["2+"]) == 4 and len(g["3+"]) == 2          # roll-ups: alone / 2 or more / 3 or more
    assert len(g["A+B"]) == 2 and len(g["A+B+O"]) == 1                            # exact: A+B+O does not include M+A+B+O


def test_agreement_heat_builds_and_reads_hand_numbers():
    led = _led([{"srcs": "A+B", "cost_A": 0.50, "cost_B": 0.50, "result": "win", "game": f"g{i}"} for i in range(6)]
               + [{"srcs": "A+B", "cost_A": 0.50, "cost_B": 0.50, "result": "loss", "game": f"g{i}"} for i in range(6)]
               + [{"srcs": "A", "cost_A": 0.50, "result": "loss", "game": "g1"}])
    html = P.agreement_heat(led, lambda f: f'<b>{f}</b>')
    assert "Does agreement pay" in html and "ag-dear" in html
    assert html.count("<tr class=") >= 2 * 4                                       # 3 roll-ups + A+B + A alone, in both price views
    assert P.agreement_heat(pl.DataFrame(), lambda f: f) == ""

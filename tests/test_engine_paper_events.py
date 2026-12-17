"""Tenth exception (docs/engine/paper_rules_events.md): paper-only markets, outcomes, and Engine B's run-by-run combos."""
import numpy as np
import polars as pl
import pytest

from nflbet.engine import forecast as FO, outcomes as OC, paper as PP, registry


def test_paper_markets_are_the_six_shadow_markets_with_novig_types():
    pm = registry.paper_markets()
    assert set(pm) == {"tds", "pass_td", "pass_int", "long_rec", "long_rush", "long_cmp"}
    assert all(m.shadow and m.novig_type for m in pm.values())
    assert set(FO.EVENT_MARKETS) == set(pm) | {"pass_rush_yds", "rush_rec_yds"}
    assert not set(FO.EVENT_MARKETS) & set(FO.MARKETS)


def test_paper_flag_needs_shadow_and_a_novig_type():
    doc = {"markets": {"x": {"positions": ["QB"], "family": "rare_event", "distribution": "d", "stat": ["passing_tds"], "shadow": True, "paper": True}}}
    with pytest.raises(ValueError, match="paper-only"):
        registry.parse(doc)
    doc["markets"]["x"]["novig_type"] = "PASSING_TOUCHDOWNS"
    assert registry.parse(doc)["x"].paper


def _pbp():
    rows = [  # game, passer, receiver, rusher, complete, rush, yards
        ("g1", "QB1", "WR1", None, 1, 0, 12), ("g1", "QB1", "WR2", None, 1, 0, 47), ("g1", "QB1", "WR1", None, 0, 0, 0),
        ("g1", None, None, "RB1", 0, 1, 9), ("g1", None, None, "RB1", 0, 1, 31), ("g1", "QB1", "WR1", None, 1, 0, 20)]
    return pl.DataFrame({"game_id": [r[0] for r in rows], "season_type": ["REG"] * 6, "two_point_attempt": [0] * 6,
                         "passer_player_id": [r[1] for r in rows], "receiver_player_id": [r[2] for r in rows],
                         "rusher_player_id": [r[3] for r in rows], "complete_pass": [r[4] for r in rows],
                         "rush_attempt": [r[5] for r in rows],
                         "receiving_yards": [r[6] if r[4] else None for r in rows], "rushing_yards": [r[6] if r[5] else None for r in rows]})


def test_longest_known_answers():
    d = {r["player_id"]: r for r in OC.longest(_pbp()).iter_rows(named=True)}
    assert d["QB1"]["long_cmp"] == 47 and d["WR1"]["long_rec"] == 20 and d["WR2"]["long_rec"] == 47
    assert d["RB1"]["long_rush"] == 31 and d["RB1"]["long_rec"] is None


def test_outcomes_sum_markets_and_flag_longest_with_no_play():
    st = {"rushing_tds": 1, "receiving_tds": 1, "special_teams_tds": 1, "fumble_recovery_tds": 0, "passing_tds": 2,
          "passing_interceptions": 1, "passing_yards": 250, "rushing_yards": 20, "receiving_yards": 0}
    assert OC.outcome("tds", st, None) == (3, False)
    assert OC.outcome("pass_td", st, None) == (2, False) and OC.outcome("pass_int", st, None) == (1, False)
    assert OC.outcome("pass_rush_yds", st, None) == (270, False) and OC.outcome("rush_rec_yds", st, None) == (20, False)
    assert OC.outcome("long_rec", st, {"long_rec": 22}) == (22, False)
    assert OC.outcome("long_rec", st, {"long_rec": None}) == (0, True) and OC.outcome("long_rush", st, None) == (0, True)


def test_combine_sums_run_by_run_only_where_both_parts_were_forecast():
    game = pl.DataFrame({"player_id": ["a", "b", "c"], "position": ["QB", "QB", "RB"]})
    masks = {"pass_yds": np.array([True, True, False]), "rush_yds": np.array([True, False, True])}
    runs = {"pass_yds": np.array([[200, 300], [100, 150]]), "rush_yds": np.array([[10, 20], [5, 6]])}
    sub, arr = FO.combine(game, masks, runs, "pass_rush_yds")
    assert sub["player_id"].to_list() == ["a"] and arr.tolist() == [[210, 320]]
    sub, arr = FO.combine(game, masks, {"pass_yds": runs["pass_yds"]}, "pass_rush_yds")      # a part missing: nothing
    assert sub.height == 0


def test_settle_voids_a_player_who_did_not_play_and_prices_a_tds_line():
    assert PP.settle("Over", 0.5, None, 4.0) == ("void", 0.0)
    assert PP.settle("Over", 0.5, 1, 4.0)[0] == "win" and PP.settle("Under", 1.5, 2, 4.0)[0] == "loss"

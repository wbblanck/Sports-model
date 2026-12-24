"""Hand cases for the target depth and red-zone inputs (scripts/newinputs.py)."""
import datetime as dt
import sys
from pathlib import Path

import polars as pl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
NI = pytest.importorskip("newinputs")


def play(game, yl, air=None, rec=None, qb=None, run=None, two=0, kneel=0):
    return {"game_id": game, "posteam": "A", "yardline_100": float(yl), "air_yards": None if air is None else float(air),
            "receiver_player_id": rec, "passer_player_id": qb, "rusher_player_id": run, "pass_attempt": int(qb is not None),
            "rush_attempt": int(run is not None), "sack": 0, "two_point_attempt": two, "qb_kneel": kneel, "qb_spike": 0}


PLAYS = [play("g1", 50, air=30, rec="wr", qb="qb"), play("g1", 15, air=10, rec="wr", qb="qb"), play("g1", 3, run="rb"),
         play("g1", 18, run="rb"), play("g1", 30, run="rb"), play("g1", 2, air=2, rec="wr", qb="qb", two=1),
         play("g2", 4, air=4, rec="wr", qb="qb")]


def rows():
    ko = {"g1": dt.datetime(2024, 9, 8), "g2": dt.datetime(2024, 9, 15)}
    return pl.DataFrame([{"player_id": p, "game_id": g, "team": "A", "season": 2024, "kickoff": ko[g], "played": True}
                         for p in ("wr", "rb", "qb") for g in ("g1", "g2")])


def value(t, player, game, name):
    return t.filter(pl.col("player_id") == player, pl.col("game_id") == game)[name][0]


def test_counts_and_ratios_use_earlier_games_only():
    t = NI.table(rows(), *NI.per_game(pl.DataFrame(PLAYS, infer_schema_length=None)))
    assert value(t, "wr", "g1", "nx_no_games_w8") == 1 and value(t, "wr", "g1", "nx_adot_w8_missing") == 1
    assert value(t, "wr", "g2", "nx_adot_w8") == pytest.approx(20.0)          # 30 and 10; the two-point try is left out
    assert value(t, "wr", "g2", "nx_deep_share_w8") == pytest.approx(0.5)
    assert value(t, "wr", "g2", "nx_rz_tgt_pg_w8") == pytest.approx(1.0)
    assert value(t, "rb", "g2", "nx_rz_car_pg_w8") == pytest.approx(2.0) and value(t, "rb", "g2", "nx_goal_pg_w8") == pytest.approx(1.0)
    assert value(t, "rb", "g2", "nx_rz_share_w8") == pytest.approx(2 / 3)     # team: 2 rushes and 1 target inside the 20
    assert value(t, "qb", "g2", "nx_qb_adot_w8") == pytest.approx(20.0) and value(t, "qb", "g2", "nx_rz_att_pg_w8") == pytest.approx(1.0)


def test_a_games_own_plays_never_enter_its_row():
    changed = PLAYS[:-1] + [play("g2", 1, air=60, rec="wr", qb="qb")] * 5
    a = NI.table(rows(), *NI.per_game(pl.DataFrame(PLAYS, infer_schema_length=None)))
    b = NI.table(rows(), *NI.per_game(pl.DataFrame(changed, infer_schema_length=None)))
    assert a.sort("player_id", "game_id").equals(b.sort("player_id", "game_id"))


def test_patch_appends_the_columns_and_unpatch_restores(monkeypatch):
    monkeypatch.setattr(NI, "_original", lambda df, vol, route_share=True, use_list_share=False: (NI.np.zeros((df.height, 2)), ["a", "b"]))
    t = NI.table(rows(), *NI.per_game(pl.DataFrame(PLAYS, infer_schema_length=None)))
    NI.patch(t)
    X, names = NI.D.matrix(pl.DataFrame({"player_id": ["rb"], "game_id": ["g2"]}), "carries")
    NI.unpatch()
    assert names[:2] == ["a", "b"] and X.shape == (1, 2 + len(NI.NAMES))
    assert X[0, names.index("nx_rz_car_pg_w8")] == pytest.approx(2.0)

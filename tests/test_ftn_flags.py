"""Known answers for nflbet.props.ftn_flags and the row builder (docs/ftn_flags_preregistration.md).
All data here is synthetic: no FTN value of any real season is read."""
import importlib.util
from pathlib import Path

import numpy as np
import polars as pl

from nflbet.props import ftn_flags as F


def _g(rows):
    """rows: (unit, season, week, num, den)."""
    d = pl.DataFrame(rows, schema=["unit", "season", "week", "num", "den"], orient="row")
    return d.with_columns(pl.col("num").cast(pl.Float64), pl.col("den").cast(pl.Float64),
                          (pl.col("season") * 100 + pl.col("week")).alias("t")).sort("t")


def _league(rows, rate):
    # filler season 2021 whose pooled rate is `rate`, so 2022 factors use it
    return rows + [("ZZZ", 2021, 1, rate * 100, 100), ("YYY", 2021, 1, rate * 100, 100)]


def test_hand_case():
    # QB X: 2 on 40 (0.05) = league 0.05 -> ratio 1.0, factor 1.0. QB Y: 4 on 40 (0.10) -> ratio 2.0, n = 1,
    # factor (1 x 2.0 + 4) / (1 + 4) = 1.2. Week 1 itself has no earlier game: factor 1, n = 0.
    g = _g(_league([("X", 2022, 1, 2, 40), ("Y", 2022, 1, 4, 40), ("X", 2022, 2, 9, 40), ("Y", 2022, 2, 9, 40)], 0.05))
    f = F.factors(g).filter(pl.col("season") == 2022)
    wk1, wk2 = f.filter(pl.col("week") == 1), f.filter(pl.col("week") == 2)
    assert wk1["F"].to_list() == [1.0, 1.0] and wk1["n"].to_list() == [0, 0]
    x, y = wk2.filter(pl.col("unit") == "X"), wk2.filter(pl.col("unit") == "Y")
    assert abs(x["F"][0] - 1.0) < 1e-9 and x["n"][0] == 1
    assert abs(y["F"][0] - 1.2) < 1e-9


def test_clip():
    # ratio 100 clips to 2
    g = _g(_league([("X", 2022, 1, 40, 40), ("X", 2022, 2, 0, 40)], 0.01))
    f = F.factors(g).filter(pl.col("season") == 2022, pl.col("week") == 2)
    assert f["F"][0] == 2.0


def test_point_in_time():
    base = [("X", 2022, 1, 4, 40), ("X", 2022, 2, 4, 40)]
    hot = [("X", 2022, 1, 4, 40), ("X", 2022, 2, 40, 40)]
    a = F.factors(_g(_league(base, 0.05))).filter(pl.col("season") == 2022).sort("week")
    b = F.factors(_g(_league(hot, 0.05))).filter(pl.col("season") == 2022).sort("week")
    assert a["F"].to_list() == b["F"].to_list() and a["n"].to_list() == b["n"].to_list()


def test_league_rate_uses_previous_season():
    g = _g([("X", 2021, 1, 5, 100), ("X", 2022, 1, 50, 100), ("X", 2023, 1, 1, 100)])
    assert F.league_rates(g) == {2021: 0.05, 2022: 0.05, 2023: 0.5}


def test_attach_missing_is_one():
    fac = pl.DataFrame({"unit": ["A"], "season": [2022], "week": [2], "F": [1.3], "n": [1]})
    rows = pl.DataFrame({"player_id": ["A", "B"], "season": pl.Series([2022, 2022], dtype=pl.Int32),
                         "week": pl.Series([2, 2], dtype=pl.Int32)})
    out = F.attach(rows, fac, "player_id", "F1")
    assert out["F1"].to_list() == [1.3, 1.0]


def _pbp_ftn():
    pbp = pl.DataFrame({
        "game_id": ["g"] * 6, "play_id": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0],
        "season": [2022] * 6, "week": [1] * 6,   # play_id is a float, as in the nflverse pbp file
        "season_type": ["REG", "REG", "REG", "REG", "POST", "REG"], "posteam": ["AAA"] * 6,
        "pass": [1, 1, 1, 1, 1, 0], "pass_attempt": [1, 1, 1, 1, 1, 0], "qb_spike": [0, 0, 1, 0, 0, 0],
        "qb_kneel": [0, 0, 0, 0, 0, 0], "passer_id": ["Q"] * 6, "receiver_id": ["R", "R", "R", None, "R", "R"],
        "complete_pass": [1, 0, 0, 0, 1, 0]})
    ftn = pl.DataFrame({
        "nflverse_game_id": ["g"] * 5, "nflverse_play_id": pl.Series([1, 2, 3, 4, 5], dtype=pl.Int32),     # play 6 has no FTN row
        "is_interception_worthy": [False, True, False, False, False], "is_catchable_ball": [True, False, True, True, True],
        "is_drop": [False, False, False, False, False], "is_created_reception": [True, False, False, False, False]})
    return pbp, ftn


def test_plays_filters():
    pbp, ftn = _pbp_ftn()
    p = F.plays(ftn, pbp).sort("cb", "iw")
    # kept: plays 1, 2, 4 (3 is a spike, 5 is POST, 6 is not a pass and has no FTN row)
    assert p.height == 3 and p["iw"].sum() == 1.0 and p["cb"].sum() == 2.0
    q = F.qb_games(p)
    assert q["unit"].to_list() == ["Q"] and q["num"][0] == 1.0 and q["den"][0] == 3.0
    r = F.receiver_games(p, "dr")                       # receiver R: targets 2 (play 4 has no receiver)
    assert r["unit"].to_list() == ["R"] and r["den"][0] == 2.0
    c = F.receiver_games(p, "cr")                       # one reception (play 1), created
    assert c["den"][0] == 1.0 and c["num"][0] == 1.0


def test_null_flag_play_dropped():
    pbp, ftn = _pbp_ftn()
    ftn = ftn.with_columns(pl.Series("is_drop", [None, False, False, False, False], dtype=pl.Boolean))
    assert F.plays(ftn, pbp).height == 2


def _synthetic(c_true, n=8000, seed=5):
    rng = np.random.default_rng(seed)
    proj = rng.uniform(0.5, 3.0, n)
    f1 = np.exp(rng.normal(0, 0.2, n)).clip(0.5, 2)
    f2 = np.exp(rng.normal(0, 0.2, n)).clip(0.5, 2)
    actual = proj * f1 ** c_true + rng.normal(0, 0.8, n)
    return pl.DataFrame({"market": ["pass_int"] * n, "proj": proj, "F1": f1, "F2": f2, "actual": actual})


def test_planted_signal_found():
    c, d = F.fit_cd(_synthetic(1.0))["pass_int"]
    assert 0.75 <= c <= 1.25 and abs(d) <= 0.5


def test_noise_not_found():
    c, d = F.fit_cd(_synthetic(0.0, seed=11))["pass_int"]
    assert abs(c) <= 0.5 and abs(d) <= 0.5


def test_adjusted_expression():
    x = pl.DataFrame({"market": ["rec"], "proj": [4.0], "F1": [1.2], "F2": [0.8]})
    out = x.pipe(F.to_pressure_cols).with_columns(F.adjusted({"rec": (1.0, -1.0)}).alias("adj"))["adj"][0]
    assert abs(out - 4.0 * 1.2 / 0.8) < 1e-9


def test_holm_and_boot_p():
    assert F.holm({"a": 0.01, "b": 0.03, "c": 0.04}) == {"a": True, "b": False, "c": False}
    assert F.boot_p(np.array([-1.0] * 4000)) == 1 / 4000


def _load_script():
    spec = importlib.util.spec_from_file_location("ftn_flags_eval", Path(__file__).resolve().parents[1] / "scripts" / "ftn_flags_eval.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_build_rows_smoke():
    """Wiring check on a tiny synthetic league: the four tests get rows with factors, none before 2022."""
    rng = np.random.default_rng(3)
    weeks = [(s, w) for s in (2021, 2022) for w in range(1, 9)]
    players = [("Q1", "AAA", "BBB", "QB"), ("W1", "AAA", "BBB", "WR"), ("Q2", "BBB", "AAA", "QB"), ("W2", "BBB", "AAA", "WR")]
    st, pbp_rows, ftn_rows = [], [], []
    for s, w in weeks:
        for pid, team, opp, pos in players:
            qb = pos == "QB"
            st.append({"player_id": pid, "season": s, "week": w, "team": team, "opponent_team": opp, "pos": pos,
                       "pass_int": float(rng.integers(0, 2)) if qb else 0.0, "pass_cmp": 20.0 if qb else 0.0,
                       "pass_att": 30.0 if qb else 0.0, "rec": 0.0 if qb else 5.0, "rec_yds": 0.0 if qb else 60.0,
                       "t": s * 100 + w})
        for team, qb, rcv in (("AAA", "Q1", "W1"), ("BBB", "Q2", "W2")):
            for k in range(30 if s >= 2022 else 0):          # FTN flags exist from 2022 only
                pid = (s * 100 + w) * 1000 + (1 if team == "AAA" else 500) + k
                gid = f"{s}_{w:02d}_AAA_BBB"
                pbp_rows.append({"game_id": gid, "play_id": pid, "season": s, "week": w, "season_type": "REG",
                                 "posteam": team, "pass": 1, "pass_attempt": 1, "qb_spike": 0, "qb_kneel": 0,
                                 "passer_id": qb, "receiver_id": rcv, "complete_pass": int(rng.integers(0, 2))})
                ftn_rows.append({"nflverse_game_id": gid, "nflverse_play_id": pid,
                                 "is_interception_worthy": bool(rng.random() < 0.05), "is_catchable_ball": bool(rng.random() < 0.7),
                                 "is_drop": bool(rng.random() < 0.05), "is_created_reception": bool(rng.random() < 0.05)})
    st = pl.DataFrame(st).with_columns(pl.col("season").cast(pl.Int32), pl.col("week").cast(pl.Int32))
    imp = pl.DataFrame([{"season": s, "week": w, "team": t, "team_factor": 1.0} for s, w in weeks for t in ("AAA", "BBB")]) \
        .with_columns(pl.col("season").cast(pl.Int32), pl.col("week").cast(pl.Int32))
    mod = _load_script()
    out = mod.build_rows(st, imp, pl.DataFrame(ftn_rows), pl.DataFrame(pbp_rows))
    assert set(out) == {"T1", "T2", "T3", "T4"}
    for name, x in out.items():
        assert x.height > 0 and x["season"].min() >= 2022
        assert x["F1"].null_count() == 0 and x["F2"].null_count() == 0 and x["CR"].null_count() == 0
        assert x["market"].n_unique() == 1
    assert set(out["T1"]["player_id"].unique()) == {"Q1", "Q2"} and set(out["T3"]["player_id"].unique()) == {"W1", "W2"}
    assert (out["T1"]["F2"] == 1.0).all()                                     # no second factor for QB tests
    # flag history starts in 2022 week 1: that game has no earlier flagged game, so its factor is 1
    w1 = out["T1"].filter(pl.col("season") == 2022, pl.col("week") == 1)
    assert (w1["F1"] == 1.0).all()

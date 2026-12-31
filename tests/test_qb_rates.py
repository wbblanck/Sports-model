"""Known answers for docs/qb_rates_preregistration.md (made-up data only)."""
import math

import numpy as np
import polars as pl
import pytest

from nflbet.gamesim import qb_rates as Q, teams as TM

LG = {"int": 0.025, "comp": 0.65, "ypc": 11.0, "sack": 0.07, "scr": 0.04}
LG.update({f + "_n": 30.0 for f in list(LG)})


def pg_rows(games):
    """games: (season, week, team, qb, att, int)."""
    rows = []
    for s, w, t, q, att, it in games:
        rows.append({"season": s, "week": w, "game_id": f"{s}_{w}_{t}", "team": t, "qb": q, "db": att + 3.0, "sack": 2.0, "scr": 1.0,
                     "int": float(it), "comp": 0.6 * att, "att": float(att), "natt": float(att - it), "nsdb": att + 1.0,
                     "comp_y": 6.6 * att, "comp_y2": 100.0 * att})
    return pl.DataFrame(rows)


def gs_of(pg):
    g = pg.group_by("season", "week", "game_id", "team").agg([pl.col(c).sum() for c in Q.COUNTS])
    return g.with_columns(pl.col("team").alias("opp"), pl.lit(20.0).alias("run"), pl.lit(80.0).alias("run_y"),
                          pl.lit(10).alias("p_n"), pl.lit(6).alias("p_obs"), pl.lit(5.5).alias("p_exp")).sort("season", "week", "game_id")


def test_passer_rate_uses_only_earlier_games():
    pg = pg_rows([(2022, 1, "A", "x", 200, 10), (2022, 2, "A", "x", 100, 0)])
    ps = Q.Passers(pg, None, LG)
    assert ps.rate("x", 202202, "int", 100) == pytest.approx((10 + 100 * 0.025) / 300)
    assert ps.rate("x", 202203, "int", 100) == pytest.approx((10 + 100 * 0.025) / 400)
    assert ps.rate("x", 202203, "int", math.inf) == LG["int"]


def test_low_history_prior():
    pg = pg_rows([(2018, 1, "A", "rook", 50, 5), (2022, 1, "A", "x", 200, 4)])
    ps = Q.Passers(pg, None, LG)
    assert ps.low["int"] == pytest.approx(0.1)
    assert ps.rate("nobody", 202201, "int", 400) == pytest.approx(0.1)


def test_team_number_matches_factors_and_sole_passer_is_the_composition():
    pg = pg_rows([(s, w, "A", "x", 30 + w, w % 2) for s in (2019, 2020, 2021, 2022) for w in range(1, 6)])
    gs = gs_of(pg)
    comp = Q.compose(gs, pg, LG, 8.0, 8.0, 0.7)
    full = {**LG, "ypr": 4.0, "ypr_n": 25.0}
    fac = TM.factors(gs, full, 8.0, 8.0, 0.7)
    for row in fac.iter_rows(named=True):
        cell = comp[(row["game_id"], row["team"])]
        for f in Q.QB_RATES:
            assert Q.link(f, cell[f][0]) - Q.link(f, LG[f]) == pytest.approx(row["o" + f], abs=1e-9), f
    ps = Q.Passers(pg, None, LG)
    cell = comp[("2022_5_A", "A")]["int"]
    assert set(cell[2]) == {"x"}
    assert Q.delta({"form": "corr", "m": 400}, "int", ps, 202205, "x", cell) == pytest.approx(0.0, abs=1e-12)


def test_new_starter_and_a_changed_record_moves_only_the_fixed_shift():
    pg = pg_rows([(2022, w, "A", "old", 35, 1) for w in range(1, 5)] + [(2021, 1, "B", "new", 300, 3)])
    gs = gs_of(pg)
    worse = pg.with_columns(pl.when(pl.col("qb") == "new").then(30.0).otherwise(pl.col("int")).alias("int"))
    c = {"form": "corr", "m": 200}
    cell = Q.compose(gs, pg, LG, 8.0, 8.0, 0.7)[("2022_4_A", "A")]["int"]
    good, bad = (Q.delta(c, "int", Q.Passers(p, None, LG), 202204, "new", cell) for p in (pg, worse))
    assert good < 0 < bad
    base = {("g", "A"): {"int": 0.2, "comp": 0.1}}
    today = Q.shift_for(base, {("g", "A"): 0.5}, {"int": {"qb_delta": -0.4}}, {}, set())
    fixed = Q.shift_for(base, {("g", "A"): 0.5}, {"int": {"qb_delta": -0.4}}, {("g", "A"): {"int": bad}}, {"int"})
    assert today == base
    assert fixed[("g", "A")]["int"] == pytest.approx(0.2 + 0.2 + bad)
    assert fixed[("g", "A")]["comp"] == 0.1


def test_scores_by_hand():
    assert Q.crps(np.array([0.0, 2.0]), 1.0) == pytest.approx(0.5)
    assert Q.crps(np.array([3.0, 3.0]), 1.0) == pytest.approx(2.0)
    assert Q.int_log_loss(np.array([0, 1, 1, 1]), 1) == pytest.approx(-math.log(0.75))
    assert Q.int_log_loss(np.array([0, 0]), 1) == pytest.approx(-math.log(0.25))


def test_pulled_control():
    cell = (0.05, 300.0, {})
    assert Q.pulled_delta(0, "int", LG, cell) == 0.0
    assert Q.pulled_delta(300.0, "int", LG, cell) == pytest.approx(Q.lo(0.0375) - Q.lo(0.05))
    assert Q.pulled_delta(math.inf, "int", LG, cell) == pytest.approx(Q.lo(0.025) - Q.lo(0.05))


def test_fast_crps_and_holm():
    import sys
    from nflbet import config
    sys.path.insert(0, str(config.ROOT / "scripts"))
    import qb_rates_score as S

    rng = np.random.default_rng(3)
    s = rng.integers(0, 400, 1001)
    y = np.array([0.0, 57.0, 200.0, 399.0, 500.0])
    assert S.Dist(s).crps(y) == pytest.approx([Q.crps(s, v) for v in y])
    assert S.holm({"a": 0.001, "b": 0.02, "c": 0.03}) == {"a": True, "b": True, "c": True}
    assert S.holm({"a": 0.001, "b": 0.04, "c": 0.03}) == {"a": True, "c": False, "b": False}
    d = np.full(40, -1.0)
    assert S.compare(d, [i % 8 for i in range(40)], np.random.default_rng(0))["chance_helps"] == 1.0

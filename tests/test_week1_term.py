"""Known answers for the week-1 term (docs/week1_term_preregistration.md, known-answer tests 1-5)."""
import math

import numpy as np
import polars as pl

from nflbet.gamesim import teams as TM
from nflbet.gamesim import week1 as W

LG = {"sack": 0.07, "sack_n": 36.0, "scr": 0.03, "scr_n": 33.0, "int": 0.025, "int_n": 33.0, "comp": 0.65, "comp_n": 30.0,
      "ypc": 11.0, "ypc_n": 20.0, "ypr": 4.3, "ypr_n": 26.0}


def toy(s2_scale=1.0):
    rows = []
    for season, scale in ((2001, 1.0), (2002, s2_scale)):
        for team, opp, sk in (("AAA", "BBB", 4), ("BBB", "AAA", 1)):
            rows.append({"season": season, "week": 1, "game_id": f"{season}_01_AAA_BBB", "team": team, "opp": opp,
                         "sack": int(sk * scale), "db": 36, "scr": 1, "nsdb": 33, "int": 1, "att": 30, "comp": 20, "natt": 29,
                         "comp_y": 220, "run": 26, "run_y": 110, "p_obs": 20, "p_exp": 20.0, "p_n": 40})
    return pl.DataFrame(rows)


def test_terms_off_equals_fair():
    fair = np.array([3.0, -2.5, 7.0])
    assert np.array_equal(W.adjust(fair, np.array([False, True, False]), {"a": 0.0, "b": 0.0}), fair)


def test_noise_gives_zero_and_interval_includes_zero():
    rng = np.random.default_rng(1)
    covered = 0
    for i in range(100):
        fair = rng.normal(0, 4, 80)
        res = fair + rng.normal(0, 13, 80)
        neutral = rng.random(80) < 0.05
        f = W.fit(fair, neutral, res)
        te_fair = rng.normal(0, 4, 65)
        te_res = te_fair + rng.normal(0, 13, 65)
        te_neu = np.zeros(65, bool)
        st = W.paired(te_res, te_fair, W.adjust(te_fair, te_neu, f["coef"]), boot=500, seed=i)
        covered += st["mae"]["lo"] <= 0 <= st["mae"]["hi"]
    assert covered >= 93


def test_planted_effects_recovered():
    rng = np.random.default_rng(2)
    n = 4000
    fair = rng.normal(0, 4, n)
    neutral = rng.random(n) < 0.1
    res = fair + 2.0 * (~neutral) - 0.2 * fair + rng.normal(0, 13, n)
    f = W.fit(fair, neutral, res)
    assert abs(f["coef"]["a"] - 2.0) < 3 * f["se"]["a"] and abs(f["coef"]["b"] + 0.2) < 3 * f["se"]["b"]
    fair2 = fair.copy()
    adj = W.adjust(fair2, neutral, {"a": 2.0, "b": 0.0})
    assert np.all((adj - fair2)[neutral] == 0.0)          # neutral games untouched by the shift


def test_week1_factor_hand_case_and_first_season_zero():
    fac = TM.factors(toy(), LG, 8, 8, 0.7).filter(pl.col("team") == "AAA").sort("season")
    assert abs(fac.filter(pl.col("season") == 2001)["osack"][0]) < 1e-12             # first ever season: no prior
    kn = 8 * LG["sack_n"]
    p0 = LG["sack"]
    p = (4 + kn * p0) / (36 + kn)                                                   # one game, weight 1, prior = league
    lo = lambda x: math.log(x / (1 - x))                                            # noqa: E731
    want = 0.7 * (lo(p) - lo(LG["sack"]))
    s2 = fac.filter(pl.col("season") == 2002)["osack"][0]
    p2 = 1 / (1 + math.exp(-(lo(LG["sack"]) + want)))
    got = lo((0 + kn * p2) / (0 + kn)) - lo(LG["sack"])                             # week 1 of season 2: no history, carried prior only
    assert abs(s2 - got) < 1e-9 and abs(s2 - want) < 1e-9


def test_week1_factors_do_not_use_the_same_season():
    a = TM.factors(toy(1.0), LG, 8, 8, 0.7).filter(pl.col("season") == 2002).sort("team")
    b = TM.factors(toy(0.25), LG, 8, 8, 0.7).filter(pl.col("season") == 2002).sort("team")
    for c in ("osack", "dsack", "ocomp", "oypc", "oypr", "oproe"):
        assert np.allclose(a[c].to_numpy(), b[c].to_numpy())

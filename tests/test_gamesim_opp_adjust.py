"""Known answers for docs/gamesim_opp_adjust_preregistration.md (synthetic team-games only; no real data)."""
import math

import numpy as np
import polars as pl
import pytest

from nflbet.gamesim import opp_adjust as OA, teams as TM

LG = {"sack": 0.06, "sack_n": 38.0, "scr": 0.04, "scr_n": 36.0, "int": 0.023, "int_n": 34.0, "comp": 0.65, "comp_n": 34.0,
      "ypc": 11.0, "ypc_n": 22.0, "ypr": 4.4, "ypr_n": 25.0}
C = math.log(LG["sack"] / (1 - LG["sack"]))


def synth(seed=0, teams=16, seasons=4, weeks=14, strong_def=0.0, tier_sched=0.0, off_sd=0.2, db=100):
    """Sack rates: logit p = C + offense(t) + defense(opponent). Defense effect is +/-strong_def by tier (first half of the teams = tier A, harder to sack).
    tier_sched = share of weeks in which tiers play within themselves (unbalanced schedule). Other counts are constants."""
    rng = np.random.default_rng(seed)
    off = rng.normal(0, off_sd, teams)
    dfn = np.array([-strong_def] * (teams // 2) + [strong_def] * (teams - teams // 2))
    rows, gid = [], 0
    for s in range(2016, 2016 + seasons):
        for w in range(1, weeks + 1):
            if rng.random() < tier_sched:
                a, b = rng.permutation(teams // 2), teams // 2 + rng.permutation(teams // 2)
                pairs = list(zip(a[0::2], a[1::2])) + list(zip(a[1::2][:0], [])) 
                half = teams // 2
                pairs = [(a[i], a[i + 1]) for i in range(0, half, 2)] + [(b[i], b[i + 1]) for i in range(0, half, 2)]
            else:
                perm = rng.permutation(teams)
                pairs = [(perm[i], perm[i + 1]) for i in range(0, teams, 2)]
            for x, y in pairs:
                gid += 1
                for t, o in ((x, y), (y, x)):
                    p = 1 / (1 + np.exp(-(C + off[t] + dfn[o])))
                    sk = int(rng.binomial(db, p))
                    rows.append(dict(season=s, week=w, game_id=f"g{gid}", team=f"T{t}", opp=f"T{o}", db=db, sack=sk, nsdb=db - sk, scr=1, att=db - sk,
                                     int=1, natt=db - sk - 1, comp=int(0.65 * (db - sk)), comp_y=int(0.65 * (db - sk)) * 11, run=25, run_y=110,
                                     p_obs=20, p_exp=20.0, p_n=30, true_o=float(off[t]), true_d=float(dfn[t])))
    return pl.DataFrame(rows).sort(["season", "week", "game_id"])


def err(gs, fac, col, truth):
    x = fac.join(gs.select("game_id", "team", truth), on=["game_id", "team"]).filter((pl.col("season") >= 2017) & (pl.col("week") >= 4))
    return float(((x[col] - x[truth]) ** 2).mean())


def test_lambda_zero_equals_existing_factors():
    gs = synth(seed=1, tier_sched=0.3)
    base = TM.factors(gs, LG, 8.0, 8.0, 0.7)
    for mode in ("seq", "joint"):
        adj = OA.factors_adj(gs, LG, 8.0, 8.0, 0.7, 0.0, mode)
        assert adj.shape == base.shape
        for c in base.columns:
            if c in ("season", "week", "game_id", "team"):
                assert adj[c].to_list() == base[c].to_list()
            else:
                np.testing.assert_allclose(adj[c].to_numpy(), base[c].to_numpy(), atol=1e-6, err_msg=f"{mode} {c}")


def test_zero_opponent_factors_equal_existing_closed_form():
    # one game of history, the opponent's factors are exactly 0 (first season, week 1 opponent has no history): same as baseline at week 2
    gs = synth(seed=2, seasons=1, weeks=2)
    base = TM.factors(gs, LG, 8.0, 8.0, 0.7)
    adj = OA.factors_adj(gs, LG, 8.0, 8.0, 0.7, 1.0, "seq")
    w2 = adj.filter(pl.col("week") == 2).sort("game_id", "team")
    b2 = base.filter(pl.col("week") == 2).sort("game_id", "team")
    # opponents' pre-game factors in week 1 are exactly the zero prior, so nothing is removed
    np.testing.assert_allclose(w2["osack"].to_numpy(), b2["osack"].to_numpy(), atol=1e-9)


def test_hand_case_rates_and_yards():
    tm = OA._Team()
    row = dict(week=1, opp="B", p_obs=10, p_n=20, p_exp=10.0)
    for a, b in OA.RATE_A + OA.YARD_A:
        row[a] = row.get(a, 0)
    # one game: 100 dropbacks, 10 sacks (offense); opponent defense factor +0.5 on every target
    row.update(sack=10, db=100, scr=0, nsdb=90, int=0, att=90, comp=0, natt=90, comp_y=0, run=20, run_y=100)
    for a in ("sack", "db", "scr", "nsdb", "int", "att", "comp", "natt", "comp_y", "run", "run_y"):
        row["d_" + a] = row[a]
    tm.add(row)
    h, k = 8.0, 8.0
    cs = OA._consts(LG, k)
    adj_r, adj_y = np.full((1, 8), 0.5), np.full((1, 4), 0.5)
    lam = np.ones(8), np.ones(4)
    x, y, _ = OA._est(tm, LG, h, k, (np.zeros(8), np.zeros(4), 0.0), lam[0], lam[1], adj_r, adj_y, cs)
    # rates, hand: solve 10 + kn*p0 = 100*sig(C+o+0.5) + kn*sig(C+o), kn = 8*38, p0 = LG[sack]
    kn = 8 * 38.0
    o = x[0]
    resid = 1.0 * (10 - 100 / (1 + math.exp(-(C + o + 0.5)))) + kn * (LG["sack"] - 1 / (1 + math.exp(-(C + o))))
    assert abs(resid) < 1e-6
    # yards, hand: ypc has 0 completions in this game (n = 0), so the factor is the prior's: 0
    assert abs(y[0]) < 1e-12
    # ypr: 100 yards on 20 runs, opponent factor 0.5: o = log((100 + kn*4.4)/(4.4*(20*e^0.5 + kn)))
    kn_r = 8 * 25.0
    want = math.log((100 + kn_r * 4.4) / (4.4 * (20 * math.exp(0.5) + kn_r)))
    assert abs(y[1] - want) < 1e-12


def test_planted_schedule_adjustment_recovers_true_offense():
    # tier A defenses are hard to sack, tier A offenses mostly play tier A defenses (unbalanced schedule); raw offense factors are biased
    errs = {"raw": [], "seq": [], "joint": []}
    for seed in range(4):
        gs = synth(seed=10 + seed, strong_def=0.6, tier_sched=0.6, off_sd=0.15, seasons=3, weeks=17)
        errs["raw"].append(err(gs, TM.factors(gs, LG, 16.0, 4.0, 1.0), "osack", "true_o"))
        errs["seq"].append(err(gs, OA.factors_adj(gs, LG, 16.0, 4.0, 1.0, 1.0, "seq"), "osack", "true_o"))
        errs["joint"].append(err(gs, OA.factors_adj(gs, LG, 16.0, 4.0, 1.0, 1.0, "joint"), "osack", "true_o"))
    assert np.mean(errs["seq"]) < np.mean(errs["raw"])
    assert np.mean(errs["joint"]) <= np.mean(errs["seq"]) * 1.05      # the joint solve recovers the planted strengths about as well as seq or better


def test_placebo_does_not_recover_planted_strengths():
    gs = synth(seed=30, strong_def=0.6, tier_sched=0.6, off_sd=0.15, seasons=3, weeks=17)
    raw = err(gs, TM.factors(gs, LG, 16.0, 4.0, 1.0), "osack", "true_o")
    real = err(gs, OA.factors_adj(gs, LG, 16.0, 4.0, 1.0, 1.0, "seq"), "osack", "true_o")
    plc = err(gs, OA.factors_adj(gs, LG, 16.0, 4.0, 1.0, 1.0, "seq", placebo=True), "osack", "true_o")
    assert real < raw
    assert plc > real


def test_no_effect_world_adjusted_close_to_raw():
    gs = synth(seed=40, strong_def=0.0, tier_sched=0.0, off_sd=0.0, seasons=4, weeks=17)
    raw = err(gs, TM.factors(gs, LG, 8.0, 8.0, 0.7), "osack", "true_o")
    for mode in ("seq", "joint"):
        adj = err(gs, OA.factors_adj(gs, LG, 8.0, 8.0, 0.7, 1.0, mode), "osack", "true_o")
        assert abs(adj / raw - 1) < 0.25


def test_no_leak_and_order_invariance():
    gs = synth(seed=50, strong_def=0.4, tier_sched=0.4, seasons=2, weeks=10)
    W = 6
    gs2 = gs.with_columns(pl.when((pl.col("season") == 2017) & (pl.col("week") >= W)).then(pl.col("sack") + 7).otherwise(pl.col("sack")).alias("sack"))
    for mode in ("seq", "joint"):
        a = OA.factors_adj(gs, LG, 8.0, 8.0, 0.7, 1.0, mode)
        b = OA.factors_adj(gs2, LG, 8.0, 8.0, 0.7, 1.0, mode)
        ka = a.filter((pl.col("season") == 2017) & (pl.col("week") <= W)).sort("game_id", "team")
        kb = b.filter((pl.col("season") == 2017) & (pl.col("week") <= W)).sort("game_id", "team")
        for c in a.columns:
            if c not in ("season", "week", "game_id", "team"):
                np.testing.assert_allclose(ka[c].to_numpy(), kb[c].to_numpy(), atol=1e-12, err_msg=f"{mode} {c}")
        assert not np.allclose(a.filter((pl.col("season") == 2017) & (pl.col("week") == W + 2))["osack"].to_numpy(),
                               b.filter((pl.col("season") == 2017) & (pl.col("week") == W + 2))["osack"].to_numpy())
        sh = gs.sample(fraction=1.0, shuffle=True, seed=3).sort("season", "week")      # row order within a week changes, weeks stay in order
        c_ = OA.factors_adj(sh, LG, 8.0, 8.0, 0.7, 1.0, mode).sort("season", "week", "game_id", "team")
        np.testing.assert_allclose(c_["osack"].to_numpy(), a.sort("season", "week", "game_id", "team")["osack"].to_numpy(), atol=1e-9)


def test_joint_converges():
    gs = synth(seed=60, strong_def=0.5, tier_sched=0.5, seasons=2, weeks=14)
    st = {}
    OA.factors_adj(gs, LG, 8.0, 8.0, 0.7, 1.0, "joint", stats=st)
    assert max(p for p, _ in st["joint_passes"]) < OA.JOINT_MAX
    assert max(d for _, d in st["joint_passes"]) < OA.JOINT_TOL

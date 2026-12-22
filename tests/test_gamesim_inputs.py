"""Known answers for docs/gamesim_inputs_preregistration.md Part A (synthetic team-games only; no real data)."""
import numpy as np
import polars as pl

from nflbet.gamesim import inputs_test as IT, teams as TM

LG = {"sack": 0.06, "sack_n": 38.0, "scr": 0.04, "scr_n": 36.0, "int": 0.023, "int_n": 34.0, "comp": 0.65, "comp_n": 34.0,
      "ypc": 11.0, "ypc_n": 22.0, "ypr": 4.4, "ypr_n": 25.0}


def synth(drift: float, seed=0, teams=32, seasons=6, weeks=17):
    """Sack rates only vary by team (offense effect only, defenses are league average); other counts are league-constant. The effect follows a random walk with step sd `drift`; `true_o` is its value in the game."""
    rng = np.random.default_rng(seed)
    base = rng.normal(0, 0.25, teams)
    rows = []
    state = base.copy()
    gid = 0
    for s in range(2016, 2016 + seasons):
        for w in range(1, weeks + 1):
            perm = rng.permutation(teams)
            for i in range(0, teams, 2):
                a, b = perm[i], perm[i + 1]
                gid += 1
                for t, o in ((a, b), (b, a)):
                    state[t] += rng.normal(0, drift)
                    p = 1 / (1 + np.exp(-(np.log(LG["sack"] / (1 - LG["sack"])) + state[t])))
                    db = 100
                    sk = rng.binomial(db, p)
                    rows.append(dict(season=s, week=w, game_id=f"g{gid}", team=f"T{t}", opp=f"T{o}", db=db, sack=sk, nsdb=db - sk, scr=1, att=db - sk,
                                     int=1, natt=db - sk - 1, comp=int(0.65 * (db - sk)), comp_y=int(0.65 * (db - sk)) * 11, run=25, run_y=110,
                                     p_obs=20, p_exp=20.0, p_n=30, true_o=float(state[t])))
    return pl.DataFrame(rows).sort(["season", "week", "game_id"])


def est_error(gs, h, k=1.0, r=1.0):
    """Mean squared error of the pre-game offense sack factor against the true effect, seasons 2017+, weeks 2+."""
    f = TM.factors(gs, LG, float(h), k, r)
    x = f.join(gs.select("game_id", "team", "true_o"), on=["game_id", "team"]).filter((pl.col("season") >= 2017) & (pl.col("week") >= 2))
    return float(((x["osack"] - x["true_o"]) ** 2).mean())


def best_h(gs):
    e = {h: est_error(gs, h) for h in IT.H_GRID}
    return min(e, key=e.get), e


def test_static_world_prefers_long_memory_drifting_world_prefers_short():
    h_static, _ = best_h(synth(drift=0.0, seed=1))
    h_drift, _ = best_h(synth(drift=0.15, seed=2))
    assert h_static >= 16
    assert h_drift <= 4


def test_selection_helpers_follow_the_losses():
    by = {2: {t: 5.0 for t in IT.TARGETS}, 8: {t: 4.0 for t in IT.TARGETS}, 32: {t: 4.5 for t in IT.TARGETS}}
    by[32]["sack"] = 3.0
    pick = IT.select_h(by)
    assert pick["sack"] == 32 and pick["ypc"] == 8
    pc = IT.pct_change({t: 90.0 for t in IT.TARGETS}, {t: 100.0 for t in IT.TARGETS})
    assert all(abs(v + 10.0) < 1e-9 for v in pc.values())


def test_loss_is_zero_difference_when_configs_identical():
    gs = synth(0.05, seed=3)
    f1 = TM.factors(gs, LG, 8.0, 8.0, 0.7)
    f2 = TM.factors(gs, LG, 8.0, 8.0, 0.7)
    a, b = IT.losses(gs, f1, LG), IT.losses(gs, f2, LG)
    ci = IT.cluster_pct_interval(a, b, [2017, 2018, 2019, 2020, 2021], 0.0125, reps=200)
    assert abs(ci["mean"]) < 1e-12 and ci["interval"] == [0.0, 0.0]


def test_combine_windows_of_identical_runs_is_that_run():
    gs = synth(0.05, seed=4)
    f = TM.factors(gs, LG, 8.0, 8.0, 0.7)
    c = IT.combine_windows([f, f, f])
    assert np.allclose(c["osack"].to_numpy(), f["osack"].to_numpy())


def test_factors_by_target_matches_single_runs():
    gs = synth(0.05, seed=6)
    cfg_same = {t: (8, 8, 0.7) for t in TM.TARGET_COLS}
    a = TM.factors_by_target(gs, LG, cfg_same)
    b = TM.factors(gs, LG, 8.0, 8.0, 0.7)
    assert all(np.allclose(a[c].to_numpy(), b[c].to_numpy()) for c in b.columns if c[0] in "od" and c not in ("opp",))
    cfg = dict(cfg_same)
    cfg["sack"] = (2, 16, 0.5)
    m = TM.factors_by_target(gs, LG, cfg)
    s = TM.factors(gs, LG, 2.0, 16.0, 0.5)
    assert np.allclose(m["osack"].to_numpy(), s["osack"].to_numpy()) and np.allclose(m["dsack"].to_numpy(), s["dsack"].to_numpy())
    assert np.allclose(m["ocomp"].to_numpy(), b["ocomp"].to_numpy())

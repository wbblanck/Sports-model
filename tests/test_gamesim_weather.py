"""Known answers for docs/gamesim_weather_preregistration.md (written before any real weather or outcome row is used)."""
import math

import numpy as np
import polars as pl
import pytest

from nflbet.gamesim import inputs_test as IT, teams as TM, weather_test as WT


def synth(n_games=3000, seed=0, effect=None, level=0.0):
    """Synthetic team-games (two per game) with trials, a baseline, weather and outcomes drawn with a planted effect per 10 kn of wind (log/logit scale)."""
    rng = np.random.default_rng(seed)
    g = np.repeat(np.arange(n_games), 2)
    ind = (rng.random(n_games) < 0.3).astype(int)
    wind = np.where(ind == 1, 0.0, rng.uniform(0, 25, n_games))
    temp = np.where(ind == 1, 0.0, rng.uniform(15, 90, n_games))
    cols = {"season": np.full(2 * n_games, 2019), "week": (g % 17) + 2, "game_id": [f"g{i}" for i in g],
            "team": ["A", "B"] * n_games, "indoor": np.repeat(ind, 2), "wind_kn": np.repeat(wind, 2), "temp_f": np.repeat(temp, 2)}
    eff = effect or {}
    for t in WT.MOD:
        n = rng.integers(10, 40, 2 * n_games).astype(float)
        b = rng.normal(0.0, 0.2, 2 * n_games) + (-1.0 if t == "int" else 0.0)
        shift = level + eff.get(t, 0.0) * cols["wind_kn"] / 10.0
        if WT.is_rate(t):
            y = rng.binomial(n.astype(int), 1 / (1 + np.exp(-(b + shift)))).astype(float)
        else:
            y = b + shift + rng.normal(0, 0.3, 2 * n_games) / np.sqrt(n)
        cols.update({"n_" + t: n, "y_" + t: y, "b_" + t: b})
    return pl.DataFrame(cols)


def test_feature_hand_cases():
    # wind_mph = 23 -> x = 18 -> s_w = 0.5; T = 32 -> s_c = 0.5; indoor rows are zeros
    X = WT.features([0, 1], [23 / WT.KN_TO_MPH, 9.0], [32.0, 70.0], "F2")
    assert X[0].tolist() == pytest.approx([1.0, 0.5, 0.5, 0.0])
    assert X[1].tolist() == pytest.approx([1.0, 0.0, 0.0, 1.0])
    X1 = WT.features([0, 1], [20.0, 9.0], [50.0, 70.0], "F1")
    assert X1[0].tolist() == pytest.approx([1.0, 2.0, -1.0, 0.0])
    assert X1[1].tolist() == pytest.approx([1.0, 0.0, 0.0, 1.0])


def test_loss_hand_cases():
    T = pl.DataFrame({"season": [2019] * 2, "week": [2] * 2, "game_id": ["a", "b"], "team": ["x", "y"],
                      "n_comp": [10.0, 0.0], "y_comp": [6.0, 0.0], "b_comp": [0.0, 0.0],
                      "n_ypr": [4.0, 4.0], "y_ypr": [0.5, 0.5], "b_ypr": [0.2, 0.2]})
    L = WT.loss_rows(T, "comp", np.array([0.0, 0.0]))
    assert L[0] == pytest.approx(-(6 * math.log(0.5) + 4 * math.log(0.5)))
    assert math.isnan(L[1])
    assert WT.loss_rows(T, "ypr", np.array([0.1, 0.0]))[0] == pytest.approx(4 * (0.5 - 0.2 - 0.1) ** 2)


def test_zero_coefficients_equal_baseline_and_other_targets_untouched():
    T = synth(200)
    zero = {t: [0.0, 0.0, 0.0, 0.0] for t in WT.MOD}
    for form in ("F1", "F2"):
        a = WT.arm_losses(T, form, zero)
        b = WT.arm_losses(T, None, None)
        for t in WT.MOD:
            assert np.allclose(a[t].to_numpy(), b[t].to_numpy(), equal_nan=True)


def test_planted_wind_effect_recovered():
    eff = {"comp": -0.10, "int": 0.15, "ypc": -0.04, "ypr": -0.02}
    T = synth(6000, seed=1, effect=eff)
    c = WT.fit_arm(T, "F1")
    for t, v in eff.items():
        assert c[t][1] == pytest.approx(v, abs=0.03), t           # x1 = wind / 10 kn
        assert abs(c[t][2]) < 0.03 and abs(c[t][3]) < 0.1


def test_no_effect_never_passes():
    inc = 0
    reps = 40
    for s in range(reps):
        T = synth(1200, seed=100 + s)
        half = T["game_id"].str.slice(1).cast(pl.Int64).to_numpy() < 600
        c = WT.fit_arm(T, "F1", mask=half)
        c1 = WT.fit_arm(T, "none", mask=half)
        te = T.filter(~pl.Series(half))
        new = WT.arm_losses(te, "F1", c)
        base = WT.arm_losses(te, "none", c1)
        r = WT.cluster_boot(new, base, [2019], 0.0125, reps=300)
        inc += r["interval"][1] < 0          # entirely below 0 = a false pass
    assert inc <= int(0.05 * reps)


def test_level_shift_absorbed_by_b1():
    T = synth(4000, seed=3, level=0.08)
    c0 = WT.fit_arm(T, "none")
    c1 = WT.fit_arm(T, "F1")
    for t in WT.MOD:
        assert c0[t][0] == pytest.approx(0.08, abs=0.03)
        assert c1[t][1] == pytest.approx(0.0, abs=0.03)
    L1 = WT.arm_losses(T, "none", c0)
    LW = WT.arm_losses(T, "F1", c1)
    r = WT.cluster_boot(LW, L1, [2019], 0.0125, reps=300)
    assert abs(r["mean"]) < 0.2


def test_weather_table_rules():
    sched = pl.DataFrame({"game_id": list("abcdef"), "roof": ["dome", "closed", "outdoors", "open", "outdoors", None],
                          "location": ["Home", "Neutral", "Home", "Home", "Neutral", "Home"]})
    obs = pl.DataFrame({"game_id": ["c", "d", "e"], "temp_f": [40.0, None, 50.0], "wind_kn": [5.0, 6.0, 7.0]})
    W = WT.weather_table(sched, obs)
    assert W["game_id"].to_list() == ["a", "b", "c"]      # d missing temp, e neutral outdoor, f null roof
    assert W.filter(pl.col("game_id") == "a")["wind_kn"][0] == 0.0 and W.filter(pl.col("game_id") == "a")["indoor"][0] == 1


def test_holm():
    r = {"P1": {"mean": -0.4, "p": 0.01}, "P2": {"mean": -0.1, "p": 0.04}}
    assert WT.holm_verdicts(r) == {"P1": "pass", "P2": "pass"}
    r = {"P1": {"mean": -0.4, "p": 0.02}, "P2": {"mean": -0.1, "p": 0.07}}
    assert WT.holm_verdicts(r) == {"P1": "pass", "P2": "inconclusive"}
    r = {"P1": {"mean": 0.4, "p": 0.001}, "P2": {"mean": -0.1, "p": 0.2}}
    assert WT.holm_verdicts(r) == {"P1": "worse", "P2": "inconclusive"}


def test_base_table_matches_part_a_loss_and_history_adjust_identity():
    lg = {"sack": .06, "scr": .06, "int": .025, "comp": .66, "ypc": 11.0, "ypr": 4.3,
          "sack_n": 30, "scr_n": 30, "int_n": 30, "comp_n": 30, "ypc_n": 20, "ypr_n": 25}
    rows = []
    for gid, (a, b) in {"g1": ("A", "B"), "g2": ("B", "A")}.items():
        for team, opp, k in ((a, b, 1), (b, a, 2)):
            rows.append({"season": 2019, "week": 2 if gid == "g1" else 3, "game_id": gid, "team": team, "opp": opp, "db": 35, "sack": 2, "scr": 2,
                         "nsdb": 33, "int": k, "att": 31, "comp": 18 + k, "natt": 30, "comp_y": 200 + 10 * k, "run": 25, "run_y": 100 + k,
                         "p_n": 40, "p_obs": 22, "p_exp": 21.0})
    gs = pl.DataFrame(rows)
    fac = TM.factors(gs, lg, 8.0, 8.0, 0.7)
    T = WT.base_table(gs, fac, lg)
    L = IT.losses(gs, fac, lg)
    B = WT.arm_losses(T, None, None)
    for t in WT.MOD:
        assert np.allclose(B[t].to_numpy(), L[t].to_numpy(), equal_nan=True), t
    # zero weather part: history adjustment returns the same counts
    W = pl.DataFrame({"game_id": ["g1", "g2"], "indoor": [0, 0], "wind_kn": [0.0, 0.0], "temp_f": [60.0, 60.0]})
    zero = {t: [0.1, 0.0, 0.0, 0.0] for t in WT.MOD}
    g2 = WT.adjust_history(gs, W, zero)
    assert np.allclose(g2["int"].to_numpy(), gs["int"].to_numpy()) and np.allclose(g2["comp_y"].to_numpy(), gs["comp_y"].to_numpy())

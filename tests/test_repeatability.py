"""Known answers for nflbet.props.repeatability (docs/props_repeatability_preregistration.md). Synthetic data only."""
import numpy as np
import polars as pl

from nflbet.props import repeatability as Rp


def _att(rows):
    return pl.DataFrame(rows, schema=["season", "week", "passer_id", "play_id", "iw", "int"], orient="row").with_columns(
        pl.col("iw").cast(pl.Float64), pl.col("int").cast(pl.Float64))


def test_priors_are_strictly_earlier(monkeypatch):
    monkeypatch.setattr(Rp, "MIN_LEAGUE_PRIOR", 0)
    # QB A plays weeks 1-3 (10 attempts each); week 1 has 1 int, week 2 has 2, week 3 has 9 (its own, must not count)
    rows = []
    for wk, ints in ((1, 1), (2, 2), (3, 9)):
        for k in range(10):
            rows.append((2022, wk, "A", wk * 100 + k, 0, 1 if k < ints else 0))
    d = Rp.with_priors(_att(rows)).sort("week", "play_id")
    w3 = d.filter(pl.col("week") == 3)
    assert w3["n"][0] == 20.0 and w3["xi"][0] == 3.0                 # weeks 1-2 only
    assert abs(w3["lam"][0] - 3 / 20) < 1e-12                        # league: weeks 1-2 only
    assert d.filter(pl.col("week") == 1)["n"][0] == 0.0


def test_changing_own_game_changes_nothing_before_it(monkeypatch):
    monkeypatch.setattr(Rp, "MIN_LEAGUE_PRIOR", 0)
    base = [(2022, w, "A", w * 100 + k, 0, int(k == 0)) for w in (1, 2, 3) for k in range(10)]
    hot = [(s, w, q, p, i, 1 if w == 3 else x) for (s, w, q, p, i, x) in base]
    a, b = (Rp.with_priors(_att(r)).filter(pl.col("week") == 3) for r in (base, hot))
    assert a["xi"].to_list() == b["xi"].to_list() and a["lam"].to_list() == b["lam"].to_list()


def test_burn_in_rows_dropped():
    rows = [(2022, w, "A", w * 100 + k, 0, 0) for w in (1, 2) for k in range(10)]
    assert Rp.with_priors(_att(rows)).height == 0                    # fewer than MIN_LEAGUE_PRIOR earlier league attempts


def test_predict_hand_case():
    d = pl.DataFrame({"n": [100.0], "xi": [5.0], "xw": [10.0], "lam": [0.02], "lamw": [0.04]})
    p = Rp.predict(d, 100.0, 100.0, 0.5)
    assert abs(p["M1"][0] - (5 + 2) / 200) < 1e-12                   # (xi + m lam) / (n + m)
    assert abs(p["M2"][0] - 0.02 * ((10 + 4) / 200) / 0.04) < 1e-12
    assert abs(p["M3"][0] - 0.5 * (p["M1"][0] + p["M2"][0])) < 1e-12
    assert abs(Rp.predict(d, 1e12, 1e12, 0.0)["M1"][0] - 0.02) < 1e-9   # infinite shrink = league rate


def _sim(true_rate_sd, n_qb=60, att=400, seed=1):
    """QB-games with a true per-QB interception rate; the interception-worthy count is a noisy proxy."""
    rng = np.random.default_rng(seed)
    rows, pid = [], 0
    for q in range(n_qb):
        r = float(np.clip(0.02 * np.exp(rng.normal(0, true_rate_sd)), 0.002, 0.1))
        for w in range(1, 17):
            for k in range(att // 16):
                pid += 1
                iw = rng.random() < min(2.2 * r, 0.5)
                it = rng.random() < r
                rows.append((2022, w, f"Q{q}", pid, int(iw or it), int(it)))
    return _att(rows)


def test_planted_skill_gets_finite_shrink_noise_gets_infinite(monkeypatch):
    monkeypatch.setattr(Rp, "MIN_LEAGUE_PRIOR", 500)
    skilled = Rp.fit(Rp.with_priors(_sim(0.5)))
    flat = Rp.fit(Rp.with_priors(_sim(0.0, seed=2)))
    assert skilled["m"] <= 3200.0 and flat["m"] >= 1600.0
    assert skilled["m"] < flat["m"]


def test_loss_hand_case():
    assert abs(Rp.loss(np.array([0.25]), np.array([1.0]))[0] - np.log(4)) < 1e-12
    assert abs(Rp.loss(np.array([0.25]), np.array([0.0]))[0] - (-np.log(0.75))) < 1e-12


def _seasons(skill_sd, n_qb=40, att_per_week=26, seed=3):
    """Four seasons (2022-2025), the same QBs with persistent true rates, interception-worthy count a noisy proxy."""
    rng = np.random.default_rng(seed)
    rates = np.clip(0.02 * np.exp(rng.normal(0, skill_sd, n_qb)), 0.002, 0.1)
    rows, pid = [], 0
    for s in (2022, 2023, 2024, 2025):
        for w in range(1, 17):
            for q in range(n_qb):
                for _ in range(att_per_week):
                    pid += 1
                    it = rng.random() < rates[q]
                    iw = it or rng.random() < min(1.2 * rates[q], 0.5)
                    rows.append((s, w, f"Q{q}", pid, int(iw), int(it)))
    return _att(rows)


def test_evaluate_finds_planted_repeatable_skill(monkeypatch):
    monkeypatch.setattr(Rp, "MIN_LEAGUE_PRIOR", 2000)
    r = Rp.evaluate(_seasons(0.6))
    assert r["fit"]["m"] < 1e11 and r["tests"]["A"]["passes"] and r["tests"]["A"]["diff"] < 0
    assert r["n_confirm"] > 0 and r["n_clusters_confirm"] == 80


def test_evaluate_no_skill_means_no_pass(monkeypatch):
    monkeypatch.setattr(Rp, "MIN_LEAGUE_PRIOR", 2000)
    r = Rp.evaluate(_seasons(0.0, seed=9))
    assert not r["tests"]["A"]["passes"]                           # no repeatable skill: history does not help
    assert r["fit"]["m"] >= 800.0


def test_script_power_runs_on_synthetic(monkeypatch):
    import importlib.util
    from pathlib import Path

    spec = importlib.util.spec_from_file_location("int_repeatability_eval",
                                                  Path(__file__).resolve().parents[1] / "scripts" / "int_repeatability_eval.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(Rp, "MIN_LEAGUE_PRIOR", 2000)
    assert mod.FIT == (2022, 2023) and mod.CONFIRM == (2024, 2025) and 2026 not in mod.FIT + mod.CONFIRM
    out = mod.power(_seasons(0.6))
    assert set(out["tests"]) == {"A", "B", "C"} and all(0.0 <= v <= 1.0 for t in out["tests"].values() for v in t.values())

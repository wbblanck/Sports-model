"""Known answers for nflbet.props.recalibrate and scripts/props_recalibration_eval.py
(docs/props_recalibration_preregistration.md). Synthetic data only: no real outcome is read."""
import importlib.util
from pathlib import Path

import numpy as np
import polars as pl

from nflbet.props import recalibrate as R


def _frame(beta, alpha=0.0, n=3000, seed=1, pos="QB", noise=0.8):
    rng = np.random.default_rng(seed)
    proj = rng.uniform(0.2, 2.0, n)
    y = alpha + beta * proj + rng.normal(0, noise, n)
    return pl.DataFrame({"pos": [pos] * n, "proj": proj, "actual": y})


def test_planted_slope_found():
    a, b = R.fit_linear(_frame(0.5, alpha=0.4))["QB"]
    assert 0.4 <= b <= 0.6 and 0.3 <= a <= 0.5


def test_calibrated_projection_keeps_identity():
    a, b = R.fit_linear(_frame(1.0))["QB"]
    assert 0.9 <= b <= 1.1 and abs(a) <= 0.1


def test_noise_gives_flat_line():
    a, b = R.fit_linear(_frame(0.0, alpha=0.7))["QB"]
    assert abs(b) <= 0.1 and 0.6 <= a <= 0.8


def test_hand_case_exact_line():
    z = pl.DataFrame({"pos": ["WR"] * 200, "proj": np.linspace(1, 3, 200), "actual": 0.5 + 0.25 * np.linspace(1, 3, 200)})
    a, b = R.fit_linear(z)["WR"]
    assert abs(a - 0.5) < 1e-9 and abs(b - 0.25) < 1e-9
    assert np.allclose(R.apply_linear(z, {"WR": (a, b)}), z["actual"].to_numpy())


def test_small_or_constant_group_keeps_projection():
    small = _frame(0.5, n=50)
    assert R.fit_linear(small)["QB"] == (0.0, 1.0)
    const = pl.DataFrame({"pos": ["TE"] * 300, "proj": [1.0] * 300, "actual": np.random.default_rng(0).normal(1, 1, 300)})
    assert R.fit_linear(const)["TE"] == (0.0, 1.0)


def test_groups_are_separate():
    z = pl.concat([_frame(0.2, pos="WR", seed=2), _frame(1.0, pos="TE", seed=3)])
    p = R.fit_linear(z)
    assert p["WR"][1] < 0.4 and p["TE"][1] > 0.9
    adj = R.apply_linear(z, p)
    assert adj.shape[0] == z.height
    assert R.apply_linear(z, {})[0] == z["proj"][0]                   # no fitted entry: unchanged


def test_level_only():
    z = pl.DataFrame({"pos": ["RB"] * 4, "proj": [1.0, 2.0, 3.0, 4.0], "actual": [0.5, 1.0, 1.5, 2.0]})
    assert abs(R.level_only(z)["RB"] - 0.5) < 1e-12


def _load_script():
    spec = importlib.util.spec_from_file_location("props_recalibration_eval",
                                                  Path(__file__).resolve().parents[1] / "scripts" / "props_recalibration_eval.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_build_rows_smoke():
    """Wiring on a tiny synthetic league: every market gets rows with the registered positions and floors."""
    rng = np.random.default_rng(4)
    weeks = [(s, w) for s in (2018, 2019) for w in range(1, 9)]
    players = [("Q1", "AAA", "BBB", "QB"), ("Q2", "BBB", "AAA", "QB"), ("R1", "AAA", "BBB", "RB"), ("W1", "AAA", "BBB", "WR"),
               ("W2", "BBB", "AAA", "WR"), ("T1", "BBB", "AAA", "TE")]
    st = []
    for s, w in weeks:
        for pid, team, opp, pos in players:
            qb, rb = pos == "QB", pos == "RB"
            st.append({"player_id": pid, "season": s, "week": w, "team": team, "opponent_team": opp, "pos": pos,
                       "pass_yds": 250.0 + rng.normal(0, 30) if qb else 0.0, "pass_att": 32.0 if qb else 0.0,
                       "pass_int": float(rng.integers(0, 3)) if qb else 0.0,
                       "rush_yds": 60.0 + rng.normal(0, 10) if rb else 0.0,
                       "rec": 0.0 if (qb or rb) else 5.0, "rec_yds": 0.0 if qb else 55.0 + rng.normal(0, 10), "t": s * 100 + w})
    st = pl.DataFrame(st).with_columns(pl.col("season").cast(pl.Int32), pl.col("week").cast(pl.Int32))
    imp = pl.DataFrame([{"season": s, "week": w, "team": t, "team_factor": 1.0} for s, w in weeks for t in ("AAA", "BBB")]) \
        .with_columns(pl.col("season").cast(pl.Int32), pl.col("week").cast(pl.Int32))
    mod = _load_script()
    out = mod.build_rows(st, imp)
    assert set(out) == set(mod.MARKETS)
    for m, x in out.items():
        assert x.height > 0 and x["market"].n_unique() == 1 and x["pos"].is_in(mod.MARKETS[m][0]).all()
    assert set(out["pass_int"]["player_id"].unique()) == {"Q1", "Q2"}
    assert set(out["rush_yds"]["player_id"].unique()) == {"R1"}
    assert set(out["rec"]["player_id"].unique()) >= {"W1", "W2", "T1"}


def test_registered_constants():
    mod = _load_script()
    assert (mod.BURN, mod.FIT, mod.CONFIRM) == (2018, [2019, 2020, 2021, 2022, 2023], [2024, 2025])
    assert 2026 not in [mod.BURN, *mod.FIT, *mod.CONFIRM]
    assert len(mod.MARKETS) == 6

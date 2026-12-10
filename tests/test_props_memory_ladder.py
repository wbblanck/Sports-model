"""Known answers for scripts/props_memory_ladder_eval.py (docs/props_repeatability_preregistration.md, part B). Synthetic data only."""
import importlib.util
from pathlib import Path

import numpy as np
import polars as pl

from nflbet.props import player_proj as M

spec = importlib.util.spec_from_file_location("props_memory_ladder_eval",
                                              Path(__file__).resolve().parents[1] / "scripts" / "props_memory_ladder_eval.py")
L = importlib.util.module_from_spec(spec)
spec.loader.exec_module(L)


def _league(persistent: bool, seed=6, n_pl=14, weeks=17, seasons=(2018, 2019, 2020, 2021, 2022)):
    """QBs whose true level is either constant (long memory wins) or a random walk (short memory wins)."""
    rng = np.random.default_rng(seed)
    st, imp = [], []
    level = {f"Q{i}": 1.0 + rng.uniform(0.2, 2.0) for i in range(n_pl)}
    for s in seasons:
        for w in range(1, weeks + 1):
            for i in range(n_pl):
                pid = f"Q{i}"
                if not persistent:
                    level[pid] = float(np.clip(level[pid] + rng.normal(0, 0.5), 0.2, 6.0))
                team, opp = f"T{i % 7}", f"T{(i + 1) % 7}"
                st.append({"player_id": pid, "season": s, "week": w, "team": team, "opponent_team": opp, "pos": "QB",
                           "pass_yds": 0.0, "pass_att": 30.0, "pass_int": float(rng.poisson(level[pid])),
                           "rush_yds": 0.0, "rec": 0.0, "rec_yds": 0.0, "t": s * 100 + w})
        for w in range(1, weeks + 1):
            for t in range(7):
                imp.append({"season": s, "week": w, "team": f"T{t}", "team_factor": 1.0})
    st = pl.DataFrame(st).with_columns(pl.col("season").cast(pl.Int32), pl.col("week").cast(pl.Int32))
    imp = pl.DataFrame(imp).with_columns(pl.col("season").cast(pl.Int32), pl.col("week").cast(pl.Int32))
    return st, imp


def test_registered_constants():
    assert (L.BURN, L.FIT, L.CONFIRM) == (2018, [2019, 2020, 2021, 2022, 2023], [2024, 2025])
    assert L.CURRENT == 4.0 and L.CURRENT in L.HL_GRID and 2026 not in [L.BURN, *L.FIT, *L.CONFIRM]


def test_half_life_restored_and_rows_aligned():
    st, imp = _league(True)
    before = M.HALF_LIFE
    rows = L.collect(st, imp, [2.0, 4.0, 32.0])
    assert M.HALF_LIFE == before
    k = {h: rows[h]["pass_int"].select("player_id", "season", "week").rows() for h in rows}
    assert k[2.0] == k[4.0] == k[32.0] and len(k[4.0]) > 0
    u = {h: rows[h]["pass_int"]["usage"].to_list() for h in rows}
    assert u[2.0] != u[32.0]                                       # the half-life changed the usage


def test_persistent_skill_picks_long_memory_random_walk_picks_short():
    for persistent, want_long in ((True, True), (False, False)):
        st, imp = _league(persistent)
        rows = L.collect(st, imp, [2.0, 4.0, 8.0, 32.0, 1000.0])
        res = L.ladder(rows, [2019, 2020, 2021], [2022])["pass_int"]
        assert (res["best_half_life"] >= 8.0) == want_long, (persistent, res["best_half_life"], res["fit_mse_by_half_life"])


def test_tie_prefers_current():
    st, imp = _league(True)
    rows = L.collect(st, imp, [4.0])                                  # only the current half-life on the grid
    res = L.ladder(rows, [2019, 2020, 2021], [2022])["pass_int"]
    assert res["best_half_life"] == 4.0 and res["diff"] == 0.0 and res["passes"] is False

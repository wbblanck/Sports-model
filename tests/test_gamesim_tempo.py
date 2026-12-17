"""Known-answer checks for the team tempo test (docs/gamesim_tempo_preregistration.md, amendments 1-2)."""
import json

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import engine as E, tempo as TP

TB = E.Tables(json.loads((config.ROOT / "data" / "backtests" / "gamesim_league.json").read_text()))
KS = np.full(200, 75.0)


def sim(N, tempo=None, clock_mult=1.0, seed=1, counts=None, stats=None):
    z = {f: np.zeros((N, 2)) for f in E.FACTORS}
    return E.simulate(TB, z, z, ([KS], np.zeros(N, int)), np.full(N, 0.94), np.full(N, 2019), 0.0, seed=seed,
                      clock_mult=clock_mult, tempo=tempo, counts=counts, stats=stats)


def test_1_tempo_off_or_zero_is_identical():
    a, b, c = sim(1500), sim(1500, tempo=np.zeros((1500, 2))), sim(1500, tempo=None, clock_mult=1.0)
    assert np.array_equal(a[0], b[0]) and np.array_equal(a[1], b[1])
    assert np.array_equal(a[0], c[0])


def snaps(tempo=None, clock_mult=1.0, N=6000):
    cnt = {}
    sim(N, tempo=tempo, clock_mult=clock_mult, counts=cnt, seed=5)
    return cnt["snaps"].mean()


def test_2_sandwich_slower_scrimmage_snaps_only():
    a = 0.2
    base = snaps()
    slow_all = snaps(clock_mult=float(np.exp(a)))                   # every step slower
    slow_scr = snaps(tempo=np.full((6000, 2), a))                   # scrimmage snaps slower only
    fast_scr = snaps(tempo=np.full((6000, 2), -a))
    assert slow_all < slow_scr < base < fast_scr


def test_3_counts_equal_engine_snap_stat():
    cnt, st = {}, {}
    sim(3000, counts=cnt, stats=st, seed=9)
    assert abs(cnt["snaps"].mean() - st["snap"]) < 1e-9


def test_3b_one_sided_tempo_moves_only_that_team_snaps():
    # home offense slowed: total snaps fall; away-only slowing does the same by symmetry within noise
    base = snaps()
    h = snaps(tempo=np.column_stack([np.full(6000, 0.3), np.zeros(6000)]))
    a = snaps(tempo=np.column_stack([np.zeros(6000), np.full(6000, 0.3)]))
    assert h < base and a < base and abs(h - a) < 0.8


def _pbp(rows):
    base = {"season_type": "REG", "game_id": "g1", "season": 2020, "week": 1, "qtr": 1, "half_seconds_remaining": 1800.0,
            "score_differential": 0.0, "down": 1, "yardline_100": 70.0, "play_type": "run", "penalty": 0, "two_point_attempt": 0,
            "qb_dropback": 0, "qb_scramble": 0, "incomplete_pass": 0, "touchdown": 0, "interception": 0, "fumble_lost": 0,
            "posteam": "AAA", "defteam": "BBB"}
    return pl.DataFrame([{**base, **r} for r in rows]).with_columns(pl.col("down").cast(pl.Int64), pl.col("yardline_100").cast(pl.Float64))


def test_4_measure_hand_case():
    T = {"secs": [[35.0, 30.0, 30.0, 10.0], [25.0, 20.0, 20.0, 8.0]]}
    pbp = _pbp([
        {"play_id": 1, "game_seconds_remaining": 3600.0, "play_type": "run"},                                   # runs: 30 s, running cell 35
        {"play_id": 2, "game_seconds_remaining": 3570.0, "play_type": "pass", "qb_dropback": 1, "incomplete_pass": 1},  # 20 s, stop cell 25
        {"play_id": 3, "game_seconds_remaining": 3550.0, "play_type": "pass", "qb_dropback": 1},                # 40 s, running cell 35
        {"play_id": 4, "game_seconds_remaining": 3510.0, "play_type": "punt", "down": None, "yardline_100": None},
    ])
    r = TP.team_game_seconds(pbp, T).to_dicts()[0]
    assert (r["obs"], r["exp"], r["n"], r["team"], r["opp"]) == (90.0, 95.0, 3, "AAA", "BBB")


def _tg(weeks, ratio, seasons=(2019, 2020)):
    rows = []
    teams = ["A", "B", "C", "D"]
    for s in seasons:
        for w in range(1, weeks + 1):
            pairs = [("A", "B"), ("C", "D")] if w % 2 else [("A", "C"), ("B", "D")]
            for x, y in pairs:
                for t, o in ((x, y), (y, x)):
                    rows.append({"season": s, "week": w, "game_id": f"{s}_{w}_{min(x, y)}", "team": t, "opp": o,
                                 "obs": 2000.0 * ratio[t], "exp": 2000.0, "n": 65})
    return pl.DataFrame(rows)


def test_5_factor_recovery_and_zero():
    f0 = TP.tempo_factors(_tg(16, {t: 1.0 for t in "ABCD"}), 8, 8, 0.7)
    assert f0["otempo"].abs().max() < 1e-12 and f0["dtempo"].abs().max() < 1e-12
    f5 = TP.tempo_factors(_tg(16, {t: 1.05 for t in "ABCD"}), 8, 8, 0.7)       # constant league slowdown sits at factor 0
    assert f5.filter(pl.col("season") == 2020)["otempo"].abs().max() < 0.001     # first-ever week has no league pace yet; its small residual is carried at r
    tg = _tg(16, {"A": 1.15, "B": 1.0, "C": 1.0, "D": 1.0})
    f = TP.tempo_factors(tg, 1000, 0.001, 0.7).filter(   # flat weights, almost no prior: the factor tends to the true log ratio
        pl.col("season") == 2020, pl.col("week") == 16)
    lam = TP.league_to_date(tg).filter(pl.col("season") == 2020, pl.col("week") == 16)["lam"][0]
    a = f.filter(pl.col("team") == "A")["otempo"][0]
    assert abs(a - np.log(1.15 / lam)) < 0.02
    # B plays A every other week and D never does, so B's defense factor carries A's slowness and D's does not
    assert f.filter(pl.col("team") == "B")["dtempo"][0] > f.filter(pl.col("team") == "D")["dtempo"][0]


def test_6_no_lookahead():
    tg = _tg(12, {"A": 1.2, "B": 0.9, "C": 1.0, "D": 1.05}, seasons=(2020,))
    rng = np.random.default_rng(0)
    full = tg.with_columns(pl.Series("obs", tg["obs"].to_numpy() * rng.uniform(0.9, 1.1, tg.height)))
    changed = full.with_columns(pl.when(pl.col("week") >= 7).then(pl.col("obs") * 1.5).otherwise(pl.col("obs")).alias("obs"))
    a = TP.tempo_factors(full, 8, 8, 0.7).filter(pl.col("week") <= 7).sort("week", "team")
    b = TP.tempo_factors(changed, 8, 8, 0.7).filter(pl.col("week") <= 7).sort("week", "team")
    assert np.allclose(a["otempo"].to_numpy(), b["otempo"].to_numpy()) and np.allclose(a["dtempo"].to_numpy(), b["dtempo"].to_numpy())


def test_7_statistic_planted_and_noise():
    rng = np.random.default_rng(11)
    G, K = 300, 60
    cl = np.repeat(np.arange(K), G // K)
    hit_planted = hit_null = 0
    for _ in range(100):
        true = rng.normal(0, 3, G)                     # planted: the tempo arm sees part of the game-level signal
        actual = 130 + true + rng.normal(0, 4, G)
        t_pred = 130 + true + rng.normal(0, 1, G)
        b_pred = 130 + np.zeros(G) + rng.normal(0, 1, G)
        d = np.abs(t_pred - actual) - np.abs(b_pred - actual)
        hit_planted += TP.cluster_bootstrap(d, cl, n=500, seed=1)["hi"] < 0
        a2 = 130 + rng.normal(0, 4, G)                 # noise: neither arm has information
        d2 = np.abs(130 + rng.normal(0, 1, G) - a2) - np.abs(130 + rng.normal(0, 1, G) - a2)
        r = TP.cluster_bootstrap(d2, cl, n=500, seed=1)
        hit_null += r["lo"] <= 0 <= r["hi"]
    assert hit_planted >= 80 and hit_null >= 93


def test_8_placebo_permutation_keeps_values_within_week():
    games = pl.DataFrame({"season": [2020] * 4, "week": [1, 1, 2, 2]})
    arr = np.array([[0.1, 0.2], [0.3, 0.4], [0.5, 0.6], [0.7, 0.8]])
    p = TP.permute_within_week(games, arr, seed=11)
    assert sorted(p[:2].ravel()) == [0.1, 0.2, 0.3, 0.4] and sorted(p[2:].ravel()) == [0.5, 0.6, 0.7, 0.8]


def test_9_v1c_switch_returns_frozen_scalar_and_shape():
    games = pl.DataFrame({"game_id": ["g1"], "home_team": ["AAA"], "away_team": ["BBB"], "season": [2020], "week": [2]})
    pbp = _pbp([
        {"play_id": 1, "game_seconds_remaining": 3600.0, "play_type": "run"},
        {"play_id": 2, "game_seconds_remaining": 3570.0, "play_type": "run"},
        {"play_id": 3, "game_seconds_remaining": 3540.0, "play_type": "punt", "down": None, "yardline_100": None},
    ]).with_columns(pl.col("score_differential").cast(pl.Float64))
    T = {"secs": [[35.0, 30.0, 30.0, 10.0], [25.0, 20.0, 20.0, 8.0]]}
    arr, c = TP.v1c_switch(games, pbp, T, frozen={"chosen_hkr": [4, 4, 0.5], "scalars": {"V1c": 1.0162}})
    assert arr.shape == (1, 2) and c == 1.0162 and np.isfinite(arr).all()

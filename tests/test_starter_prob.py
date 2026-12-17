"""Known-answer checks for the starter-probability test (docs/starter_probability_preregistration.md, validation 1-6)."""
import datetime as dt
import math
import os

import numpy as np
import polars as pl
import pytest

from nflbet.gamesim import starter_prob as S
from nflbet.ats import elo as E
from nflbet.gamesim import personnel as P
from nflbet.quant.stats import holm_levels

rng = np.random.default_rng(3)


def test_hand_case_mixture():  # check 2
    base_d, level, b, q = 20.0, 22.0, 0.0868, 400.0
    fair = S.pair_fairs(base_d, level, b, q, [0.10, -0.20], [0.0])
    d = np.array([base_d + q * 0.10, base_d - q * 0.20])
    mh, ma = E.means(d, [level, level], b)
    hand = mh - ma
    assert np.allclose(fair[:, 0], hand)
    out = S.mixture(fair, np.array([0.7, 0.3]), np.array([1.0]), 3.0, 13.0)
    assert math.isclose(out["mean"], 0.7 * hand[0] + 0.3 * hand[1], rel_tol=1e-12)
    dens = sum(w * math.exp(-0.5 * ((3.0 - f) / 13.0) ** 2) / (13.0 * math.sqrt(2 * math.pi)) for w, f in zip([0.7, 0.3], hand))
    assert math.isclose(out["logdens"], math.log(dens), rel_tol=1e-12)
    win = sum(w * S.norm_cdf(f / 13.0) for w, f in zip([0.7, 0.3], hand))
    assert math.isclose(out["win"], win, rel_tol=1e-12)


def test_one_hot_equals_single():  # check 1, synthetic part
    fair = S.pair_fairs(10.0, 22.0, 0.0868, 400.0, [0.1, 0.3, -0.2], [0.05, -0.1])
    out = S.mixture(fair, np.array([0.0, 1.0, 0.0]), np.array([1.0, 0.0]), 4.0, 13.0)
    assert out["mean"] == fair[1, 0]


def make_sets(n, w, b, informative=True):
    sets = []
    for _ in range(n):
        k = int(rng.integers(2, 5))
        X = np.zeros((k + 1, 4))
        X[:k, 0] = rng.dirichlet(np.ones(k))
        X[int(rng.integers(0, k)), 1] = 1
        X[:k, 2] = rng.random(k) < 0.15
        X[:k, 3] = rng.random(k) < 0.2
        p = S.softmax_p(X, w if informative else np.array([w[0], w[1], 0.0, 0.0]), b)
        y = np.zeros(k + 1)
        y[rng.choice(k + 1, p=p)] = 1.0
        sets.append((X, y))
    return sets


def test_planted_signal_recovered():  # check 3
    w = np.array([3.0, 1.0, -3.0, -1.0])
    w_hat, b_hat = S.fit(make_sets(6000, w, -2.0))
    assert np.all(np.abs(w_hat - w) < 0.4), w_hat


def test_noise_not_found():  # check 3
    w = np.array([3.0, 1.0, 0.0, 0.0])
    tr, te = make_sets(6000, w, -2.0, informative=False), make_sets(3000, w, -2.0, informative=False)
    w_hat, b_hat = S.fit(tr)
    assert abs(w_hat[2]) < 0.25 and abs(w_hat[3]) < 0.25, w_hat
    ce_full = np.mean([S.cross_entropy(y, S.softmax_p(X, w_hat, b_hat)) for X, y in te])
    w2 = np.array([w_hat[0], w_hat[1], 0.0, 0.0])
    ce_share = np.mean([S.cross_entropy(y, S.softmax_p(X, w2, b_hat)) for X, y in te])
    assert abs(ce_full - ce_share) < 0.01


def test_soft_labels_entropy():  # check 6
    y = np.array([0.6, 0.4, 0.0])
    p = np.array([0.6, 0.4, 0.0])
    assert math.isclose(S.cross_entropy(y, p), -(0.6 * math.log(0.6) + 0.4 * math.log(0.4)), rel_tol=1e-12)


def toy_qg(extra=None):
    rows = []
    d0 = 19000
    for g, (qb, n) in enumerate([("A", 30), ("A", 30), ("B", 28), ("A", 25)]):
        rows.append({"qb": qb, "game_id": f"g{g}", "season": 2020, "week": g + 1, "team": "T", "n": n, "s": 1.0, "day": d0 + 7 * g})
    if extra:
        rows += extra
    return pl.DataFrame(rows)


def test_look_ahead_guard():  # check 4
    rater = P.QBRater(toy_qg(), -0.07)
    day, flags = 19000 + 7 * 3, {}
    a = S.Cands(toy_qg(), rater).candidates("T", 2020, day, 4, flags)
    future = [{"qb": "Z", "game_id": "gx", "season": 2020, "week": 4, "team": "T", "n": 99, "s": 50.0, "day": day},
              {"qb": "B", "game_id": "gy", "season": 2020, "week": 5, "team": "T", "n": 99, "s": 50.0, "day": day + 7}]
    b = S.Cands(toy_qg(future), rater).candidates("T", 2020, day, 4, flags)
    assert a[0] == b[0] and np.array_equal(a[1], b[1])


def test_injury_after_kickoff_dropped():  # check 4
    sched = pl.DataFrame({"season": [2020], "week": [4], "gameday": ["2020-10-04"], "gametime": ["13:00"], "home_team": ["T"], "away_team": ["U"]})
    ko = S.kickoff_utc("2020-10-04", "13:00")
    inj = pl.DataFrame({"season": [2020.0, 2020.0], "week": [4.0, 4.0], "team": ["T", "T"], "position": ["QB", "QB"],
                        "gsis_id": ["A", "B"], "report_status": ["Out", "Out"],
                        "date_modified": [ko - dt.timedelta(hours=5), ko + dt.timedelta(hours=1)]})
    flags, dropped = S.injury_flags(inj, sched)
    assert dropped == 1 and (2020, 4, "T", "A") in flags and (2020, 4, "T", "B") not in flags
    # a later practice-only row (no game status) must not erase an earlier Out
    inj2 = pl.DataFrame({"season": [2020.0, 2020.0], "week": [4.0, 4.0], "team": ["T", "T"], "position": ["QB", "QB"],
                         "gsis_id": ["A", "A"], "report_status": ["Out", None],
                         "date_modified": [ko - dt.timedelta(hours=5), ko - dt.timedelta(hours=1)]})
    assert S.injury_flags(inj2, sched)[0][(2020, 4, "T", "A")] == (True, False)


def test_holm_and_bootstrap():  # check 5
    r = holm_levels({"a": 0.001, "b": 0.02, "c": 0.3})
    assert [r[k][1] for k in "abc"] == [True, True, False]
    assert math.isclose(r["a"][0], 0.05 / 3) and math.isclose(r["b"][0], 0.025)
    shifted = np.random.default_rng(1).normal(0.5, 1.0, 300)
    null = np.random.default_rng(2).normal(0.0, 1.0, 300)
    assert S.boot_p(shifted)[0] < 0.001 and S.boot_p(null)[0] > 0.05


CACHE = "/mnt/project-files/data_snapshots/nflverse_cache_2026-12-10"


@pytest.mark.skipif(not os.path.exists(CACHE), reason="needs the nflverse cache snapshot")
def test_pick_equals_recorded_and_batch1_on_real_games():  # check 1, real part (no outcome is scored)
    import json

    from nflbet import config
    sched = pl.read_parquet(f"{CACHE}/schedules.parquet").filter(pl.col("season").is_between(2016, 2018))
    pbp = pl.concat([pl.read_parquet(f"{CACHE}/pbp_{s}.parquet") for s in (2015, 2016, 2017, 2018)], how="diagonal_relaxed")
    games = E.prep(sched)
    qg = P.qb_games(pbp)
    gk = json.loads((config.ROOT / "data" / "backtests" / "gamesim_constants.json").read_text())
    rater = P.QBRater(qg, gk["personnel"]["replacement"])
    qbd = P.qb_delta(sched, qg, rater)
    qb = {(g, E.FRANCHISE.get(t, t)): v for g, t, v in zip(qbd["game_id"], qbd["team"], qbd["qb_delta"])}
    c = json.loads((config.ROOT / "data" / "backtests" / "batch1_constants.json").read_text())["eloqb"]
    r = E.run(games, c["k"], c["h"], c["c"], qb, c["q"]).join(E.scoring_level(games), on="game_id")
    mh, ma = E.means(r["d"], r["level"], c["b"])
    ref = dict(zip(r["game_id"], mh - ma))
    cands = S.Cands(qg, rater)
    nrow = 0
    for g in games.filter(pl.col("game_type") == "REG", pl.col("season") == 2018, pl.col("week") >= 2).iter_rows(named=True):
        day = P._day(g["gameday"])
        rr = r.filter(pl.col("game_id") == g["game_id"]).row(0, named=True)
        base = rr["r_home"] - rr["r_away"] + (0.0 if g["neutral"] else c["h"])
        dh = cands.delta(g["home_team"], day, g["home_qb_id"])
        da = cands.delta(g["away_team"], day, g["away_qb_id"])
        fair = S.pair_fairs(base, rr["level"], c["b"], c["q"], [dh], [da])[0, 0]
        assert abs(fair - ref[g["game_id"]]) < 1e-9
        nrow += 1
    assert nrow > 200

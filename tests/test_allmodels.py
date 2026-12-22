"""Known answers for the shared player-model setup (scripts/allmodels_lib.py)."""
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from nflbet.engine import scoring as S
import allmodels_lib as AM

rng = np.random.default_rng(0)


def data(n=6000, signal=8.0):
    X = rng.normal(size=(n, 5))
    y = 50 + signal * X[:, 0] + rng.normal(0, 10, n)
    seasons = np.repeat([2019, 2020, 2021], n // 3)
    return X, y, seasons


def run(learner, signal):
    X, y, s = data(signal=signal)
    Xn, yn, sn = data(signal=signal)
    mean = learner(X, y, s, Xn)
    const = np.full(len(yn), y.mean())
    w_m = AM.fit_wrapper("rec_yds", learner(X, y, s, X), y)
    w_c = AM.fit_wrapper("rec_yds", np.full(len(y), y.mean()), y)
    return AM.score("rec_yds", w_m, mean, yn).mean() - AM.score("rec_yds", w_c, const, yn).mean()


@pytest.mark.parametrize("learner", [lambda X, y, s, Xn: AM.ridge(X, y, s, Xn), lambda X, y, s, Xn: AM.xgb(X, y, Xn)],
                         ids=["ridge", "xgb"])
def test_planted_signal_is_found_and_noise_is_not(learner):
    pytest.importorskip("xgboost")
    pytest.importorskip("sklearn")
    assert run(learner, 8.0) < -0.8
    assert run(learner, 0.0) > -0.05          # noise must not look like skill (a slightly worse score is fine)


def test_sample_score_matches_the_distribution_score():
    """A forecast of 4 catches, negative binomial: the count CRPS equals the CRPS of a large sample from it."""
    size, mean, y = 3.0, 4.0, np.array([0.0, 4.0, 11.0])
    got = AM.score("rec", {"size": size}, np.full(3, mean), y)
    x = rng.negative_binomial(size, size / (size + mean), size=(3, 40_000))
    np.testing.assert_allclose(got, S.crps_samples(x, y), rtol=0.03)


def test_anytime_touchdown_is_log_loss_of_one_or_more():
    got = AM.score("tds", {"size": 200.0}, np.array([0.5, 0.5]), np.array([0.0, 2.0]))
    p = 1 - (200 / 200.5) ** 200
    np.testing.assert_allclose(got, [-np.log(1 - p), -np.log(p)], rtol=1e-6)


def test_wrapper_keeps_the_forecast_centre():
    mean = rng.uniform(5, 80, 5000)
    w = AM.fit_wrapper("rush_yds", mean, mean + rng.normal(0, 5, 5000))
    near = AM.score("rush_yds", w, np.array([40.0]), np.array([40.0]))[0]
    far = AM.score("rush_yds", w, np.array([40.0]), np.array([60.0]))[0]
    assert near < 2.0 < far


def test_game_columns_are_seen_from_the_players_side():
    t = {c: [1.0, 2.0] for c in (*AM.SIGNED, *AM.GAME, *AM.WEATHER)}
    for c in (*AM.TEAM_G, *AM.TEAM_E):
        t[f"home_{c}"], t[f"away_{c}"] = [10.0, 10.0], [20.0, 20.0]
    g = AM.game_inputs(pl.DataFrame(t), np.array([True, False]))
    X, names = g["G"]
    col = lambda n: X[:, names.index(n)].tolist()
    assert col("elo_diff") == [1.0, -2.0]
    assert col("own_elo") == [10.0, 20.0] and col("opp_elo") == [20.0, 10.0]
    assert g["E"][0].shape[1] == 2 * len(AM.TEAM_E)


def league(n_players=40, n_weeks=60, seed=1):
    """Two seasons of games, one row per player per week; each player has a level and each opponent an effect."""
    g = np.random.default_rng(seed)
    level, eff = g.uniform(20, 80, n_players), g.normal(0, 8, 8)
    week = np.repeat(np.arange(n_weeks), n_players)
    player = np.tile(np.arange(n_players), n_weeks)
    opp = (player + week) % 8
    season = 2000 + week // (n_weeks // 2)
    game = week * 100 + opp
    order = np.lexsort((player, game))
    week, player, opp, season, game = (a[order] for a in (week, player, opp, season, game))
    y = level[player] + eff[opp] + g.normal(0, 5, len(week))
    return game, week, season, player, opp, y, np.ones(len(y), bool), np.full(len(y), 50.0)


def test_rating_models_learn_the_players_and_never_see_the_game_they_forecast():
    game, week, season, player, opp, y, use, prior = league()
    late = week >= 40
    base = ((y - prior)[late] ** 2).mean()
    runs = {"elo": lambda z: AM.elo_means(game, season, player, opp, z, use, prior, 0.15, 0.03, 0.1),
            "kalman": lambda z: AM.kalman_means(game, season, player, z, use, prior, 0.001, 4.0, 0.9, 1.0)[0],
            "bayes": lambda z: AM.bayes_means(week, player, opp, z, use, prior, 0, 1.0, 5.0)}
    for name, run in runs.items():
        mean = run(y)
        assert ((y - mean)[late] ** 2).mean() < base / 4, name
        changed = y.copy()
        changed[week == 50] += 1000                               # a game's own result must not move its forecast
        np.testing.assert_allclose(run(changed)[week <= 50], mean[week <= 50], err_msg=name)


def test_simplex_weights_recover_a_known_mix():
    F = rng.normal(size=(500, 3))
    y = 0.7 * F[:, 0] + 0.3 * F[:, 2]
    np.testing.assert_allclose(AM.simplex_weights(F, y), [0.7, 0.0, 0.3], atol=1e-6)


def test_past_line_and_opponent_ratings_are_seen_from_the_players_side():
    cols = [*AM.SIGNED, *AM.GAME, *AM.WEATHER, "mkt_diff", "mkt_tot_sum"]
    t = {c: [3.0, 3.0] for c in cols}
    for c in (*AM.TEAM_G, *AM.TEAM_E):
        t[f"home_{c}"], t[f"away_{c}"] = [1.0, 1.0], [2.0, 2.0]
    for tag in ("all", "pass"):
        for k in ("off", "def"):
            t[f"oa_{tag}_h_{k}"], t[f"oa_{tag}_a_{k}"] = [0.1, 0.1], [0.2, 0.2]
    for c in ("mkt", "mkt_tot"):
        t[f"{c}_h"], t[f"{c}_a"] = [5.0, 5.0], [7.0, 7.0]
    g = AM.game_inputs(pl.DataFrame(t), np.array([True, False]))
    mkt, names = g["MKT"]
    col = lambda n: mkt[:, names.index(n)].tolist()
    assert col("mkt_diff") == [3.0, -3.0] and col("own_mkt") == [5.0, 7.0] and col("opp_mkt_tot") == [7.0, 5.0]
    oa, names = g["OA"]
    assert oa[:, names.index("own_oa_pass_def")].tolist() == [0.1, 0.2] and len(names) == 8


def test_past_games_are_only_earlier_ones_and_the_transformer_learns_from_them():
    torch = pytest.importorskip("torch")
    import allmodels_tft as TF
    rng = np.random.default_rng(0)
    n_players, weeks = 60, 30
    rows = [(f"p{i}", 2020 + (w >= 15), w % 15 + 1) for i in range(n_players) for w in range(weeks)]
    level = np.repeat(rng.uniform(5, 50, n_players), weeks)
    y = (level + rng.normal(0, 3, len(rows))).astype(np.float32)
    zero = {c: np.zeros(len(rows)) for c in (*TF.USAGE, "tds", "home")}
    hist = pl.DataFrame({"player_id": [r[0] for r in rows], "season": [r[1] for r in rows], "week": [r[2] for r in rows], "stat": y, **zero})
    seq, mask = TF.sequences(hist, hist)
    assert mask[0].sum() == 0 and mask[1].sum() == 1 and mask[29].sum() == TF.SEQ
    assert seq[1, -1, 0] == y[0] and seq[29, -1, 0] == y[28]               # never the game being forecast
    season = np.where(np.arange(len(rows)) % weeks < 10, 2019, np.where(np.arange(len(rows)) % weeks < 20, 2020, 2021))
    torch.set_num_threads(1)
    pred, epochs = TF.fit_predict(np.ones((len(rows), 2), np.float32), seq, mask, y, season, 2021, 0, False, max_epochs=30)
    te = season == 2021
    assert np.mean((pred - y[te]) ** 2) < 0.4 * np.var(y[te]) and epochs >= 1


def test_simulator_events_follow_the_counts():
    import sim_events as SE
    rng = np.random.default_rng(0)
    pool = np.arange(1.0, 41.0)
    n = np.array([0] * 100 + [1] * 4000 + [8] * 4000)
    best = SE.longest(rng, n, pool, pool.mean())
    assert best[:100].max() == 0 and abs(best[100:4100].mean() - 20.5) < 1 and best[4100:].mean() > 33
    smp = {"rec": np.full(4000, 6), "rush_att": np.full(4000, 10), "pass_att": np.full(4000, 40), "pass_cmp": np.full(4000, 25)}
    pools = {("rec", "QB"): pool, ("rush", "QB"): pool, "cmp": pool}
    ev = SE.add_events(smp, {"pos": "QB", "ypr": 20.5, "ypc": 20.5, "ypcmp": 20.5},
                       {"rush": 0.1, "rec": 0.0, "pass": 0.08, "int": 0.025}, pools, rng)
    assert abs(ev["tds"].mean() - 1.0) < 0.05 and abs(ev["pass_td"].mean() - 2.0) < 0.1 and abs(ev["pass_int"].mean() - 1.0) < 0.08
    assert ev["long_cmp"].mean() > ev["long_rec"].mean()


def test_play_simulator_records_scoring_without_changing_anything_else():
    import sim_events as SE
    sims = 3
    res = {k: np.zeros((sims, 2, 2), np.int16) for k in ("rtd", "rlng", "utd", "ulng")}
    res.update({k: np.zeros((sims, 2), np.int16) for k in ("ptd", "int", "clng")})
    res["rtd"][:, 1, 0], res["utd"][:, 1, 0], res["rlng"][:, 1, 0], res["ulng"][:, 1, 0] = 1, 2, 30, -2
    pair = ({"rec_ids": [], "rus_ids": [], "qb": "x"}, {"rec_ids": ["a"], "rus_ids": ["a"], "qb": "q"})
    ev = SE.play_events(res, pair, 1, "a")
    assert ev["tds"].tolist() == [3.0] * 3 and ev["long_rec"].tolist() == [30.0] * 3 and ev["long_rush"].tolist() == [0.0] * 3
    assert SE.play_events(res, pair, 1, "nobody") == {}


def test_holm_with_a_fixed_family():
    import allmodels_test as T
    p = {"a": 0.001, "b": 0.02, "c": 0.04}
    assert T.holm(p, 3) == {"a", "b", "c"}                     # 0.001 <= .05/3, 0.02 <= .05/2, 0.04 <= .05
    assert T.holm(p, 30) == {"a"}                              # tests not yet run still count in the family
    assert T.holm({**p, "d": 1e-9}, 30) >= T.holm(p, 30)       # running more of them never undoes a rejection


def test_week_bootstrap_finds_a_planted_gain_and_not_noise():
    import allmodels_test as T
    rng = np.random.default_rng(0)
    week = np.repeat(np.arange(36), 100)
    noise = rng.normal(0, 1, week.size)
    noise -= noise.mean()
    assert T.boot(noise, week)[0] > 0.9
    p, lo, hi = T.boot(noise - 0.3, week)
    assert p < 1e-4 and hi < 0


def test_the_family_lists_each_test_once():
    import allmodels_test as T
    plan = T.planned()
    keys = [(a, b, c) for a, b, c, _ in plan]
    assert len(keys) == len(set(keys))
    assert ("B-1.1 new heads", "pass_cmp", "live engine") not in keys and ("tabpfn_v2", "rec", "live engine") in keys
    assert len(T.MH) == 35

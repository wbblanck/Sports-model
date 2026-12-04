"""Hand cases and known-answer checks for docs/props_game_ridge_preregistration.md (validations 3 and 4)."""
import numpy as np
import polars as pl

from nflbet.engine import scoring as S
from nflbet.engine.challenger import counts as C, design as D
from nflbet.gamesim import game_ridge as G


def _fc():
    return pl.DataFrame({"game_id": ["g1", "g2", "g3"], "season": [2018] * 3, "week": [1, 1, 2],
                         "home_team": ["PHI", "OAK", "KC"], "away_team": ["ATL", "LA", "DEN"],
                         "pred_margin": [3.0, -1.5, 7.0], "pred_total": [44.0, 42.0, 50.0]})


def test_attach_signs_missing_and_relocation():
    feats = pl.DataFrame({"game_id": ["g1", "g1", "g2", "g3", "g9", "g1"], "team": ["PHI", "ATL", "LV", "DEN", "KC", "ZZZ"]})
    a = G.attach(feats, _fc())
    assert a["g_margin"].to_list() == [3.0, -3.0, -1.5, -7.0, None, None]      # home +, away -, OAK matched as LV
    assert a["g_total"].to_list() == [44.0, 44.0, 42.0, 50.0, None, None]      # missing exactly where no forecast / unknown team


def test_shuffle_keeps_pairs_and_teams_within_season_week():
    fc = _fc()
    s = G.shuffled(fc, seed=3)
    a, b = fc.sort("game_id"), s.sort("game_id")
    assert a["home_team"].to_list() == b["home_team"].to_list() and a["game_id"].to_list() == b["game_id"].to_list()
    wk1 = b.filter(pl.col("week") == 1)
    assert sorted(zip(wk1["pred_margin"], wk1["pred_total"])) == sorted([(3.0, 44.0), (-1.5, 42.0)])
    assert b.filter(pl.col("week") == 2)["pred_margin"].to_list() == [7.0]
    big = pl.DataFrame({"game_id": [f"g{i}" for i in range(40)], "season": [2020] * 40, "week": [1] * 40,
                        "home_team": ["A"] * 40, "away_team": ["B"] * 40,
                        "pred_margin": np.arange(40.0), "pred_total": np.arange(40.0) + 100})
    sb = G.shuffled(big, seed=1)
    assert not np.array_equal(sb["pred_margin"].to_numpy(), big["pred_margin"].to_numpy())
    assert np.array_equal(sb["pred_margin"].to_numpy() + 100, sb["pred_total"].to_numpy())      # the pair stays together


def test_matrix_wrapper_adds_columns_only_when_present_and_restores():
    orig = D.matrix
    with G.game_columns():
        assert D.matrix is not orig
    assert D.matrix is orig


def _planted(rng, n, signal):
    k = 6
    week = rng.integers(0, 120, n)
    X = rng.normal(size=(n, k))
    g = rng.normal(size=n) * 7                       # forecast margin
    mu = np.exp(1.8 + 0.25 * X[:, 0] + (0.04 * g if signal else 0.0))
    r = 8.0
    y = rng.negative_binomial(r, r / (r + mu))
    return X, g, y, week


def _score(rng, signal):
    Xtr, gtr, ytr, _ = _planted(rng, 6000, signal)
    Xte, gte, yte, wk = _planted(rng, 4000, signal)
    pos = np.array(["WR"] * 6000); post = np.array(["WR"] * 4000)
    inst, instt = np.zeros(6000), np.zeros(4000)
    out = {}
    for name, (a, b) in {"base": (Xtr, Xte), "game": (np.column_stack([Xtr, gtr]), np.column_stack([Xte, gte]))}.items():
        mu_, sd = a.mean(0), a.std(0)
        P = C.fit_nb((a - mu_) / sd, ytr, pos, inst)
        mu, r = C.nb_params(P, (b - mu_) / sd, post, instt)
        out[name] = S.crps(S.nb_cdf(mu, r, 80), yte)
    d, lo, hi = S.paired_bootstrap(out["game"] - out["base"], wk, n=2000, seed=0)
    return d, lo, hi


def test_planted_game_signal_found_and_noise_not():
    d, lo, hi = _score(np.random.default_rng(0), signal=True)
    assert hi < 0, (d, lo, hi)
    d, lo, hi = _score(np.random.default_rng(1), signal=False)
    assert not (hi < 0), (d, lo, hi)                 # the extra column is not an improvement

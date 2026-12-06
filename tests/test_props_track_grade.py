"""Known-answer checks for the tracking grader (docs/props_tracking_rules.md)."""
import sys

import numpy as np
import polars as pl

from nflbet.config import ROOT

sys.path.insert(0, str(ROOT / "scripts"))
import props_track_grade as G  # noqa: E402
import engine_b_tune as T  # noqa: E402
from nflbet.engine import forecast as FO, scoring as S  # noqa: E402


def test_hist_cdf_hand_case():
    f = G.hist_cdf(np.array([0, 1, 2]), np.array([1, 1, 2]), 3)
    assert np.allclose(f, [0.25, 0.5, 1.0, 1.0])
    f = G.hist_cdf(np.array([1, 9]), np.array([3, 1]), 3)                       # one run above the grid stays beyond F(K)
    assert np.allclose(f, [0, 0.75, 0.75, 0.75])


def _setup(market="pass_att"):
    kmax = T.KMAX[market]
    col = FO.MARKETS[market]
    keys = {"game_id": ["2026_14_BUF_NE"] * 3, "player_id": ["a", "b", "c"]}
    # every run of the engine says 30; the tracked model is a point mass at 28 (cdf 0 below, 1 from 28); baseline mean 25
    eng = pl.DataFrame({"game_id": keys["game_id"], "player_id": keys["player_id"], "value": [30] * 3, "count": [4000] * 3})
    cdf = [[0.0] * 28 + [1.0] * (kmax + 1 - 28)] * 3
    fc = pl.DataFrame({**keys, "cdf": cdf})
    bl = pl.DataFrame({**keys, "size": [10.0] * 3, "base_mean": [25.0] * 3})
    pw = pl.DataFrame({"game_id": keys["game_id"][:2], "player_id": ["a", "b"], col: [28, 40]})            # c did not play: void
    return market, fc, bl, eng, pw


def test_score_market_known_values_and_void():
    market, fc, bl, eng, pw = _setup()
    res, drops = G.score_market(market, fc, bl, eng, pw)
    assert res.height == 2 and drops["void (did not play)"] == 1
    r = res.sort("player_id")
    assert r["model"][0] == 0.0                                  # the point mass is exactly right for player a
    assert abs(r["b11"][0] - 2.0) < 1e-9                          # a point mass at 30 against an outcome of 28: two steps wrong
    assert abs(r["model"][1] - 12.0) < 1e-9 and abs(r["b11"][1] - 10.0) < 1e-9
    assert (r["week"] == 14).all()


def test_rec_compares_b11_with_itself_only_against_baseline():
    market, fc, bl, eng, pw = _setup("rec")
    res, _ = G.score_market(market, fc, bl, eng, pw)
    assert (res["model"] == res["b11"]).all()
    out = G.compare({"rec": res})
    assert "rec" not in out["b11"] and "rec" in out["base"]


def test_compare_planted_signal_found_noise_not():
    rng = np.random.default_rng(3)
    n = 400
    week = np.repeat(np.arange(14, 19), n // 5)
    b11 = rng.gamma(4, 1.0, n)
    better = pl.DataFrame({"week": week, "b11": b11, "base": b11 + 1.0, "model": b11 - 0.5 + rng.normal(0, 0.05, n)})
    noise = pl.DataFrame({"week": week, "b11": b11, "base": b11, "model": b11 + rng.normal(0, 0.5, n)})
    out = G.compare({"pass_att": better, "rush_att": noise})
    assert out["b11"]["pass_att"]["reject"] and out["base"]["pass_att"]["reject"]
    assert not out["b11"]["rush_att"]["reject"] and not out["base"]["rush_att"]["reject"]
    assert out["b11"]["pass_att"]["mde_80"] > 0


def test_a_worse_model_is_never_a_rejection_in_its_favour():
    week = np.repeat(np.arange(14, 19), 20)
    base = np.linspace(1, 3, 100)
    worse = pl.DataFrame({"week": week, "b11": base, "base": base, "model": base + 0.5})
    out = G.compare({"pass_att": worse})
    assert out["b11"]["pass_att"]["mean"] > 0 and not out["b11"]["pass_att"]["reject"]


def test_crps_of_histogram_matches_samples_estimator():
    rng = np.random.default_rng(1)
    x = rng.poisson(6, 4000)
    v, c = np.unique(x, return_counts=True)
    cdf = G.hist_cdf(v, c, 40)
    assert abs(S.crps(cdf[None, :], np.array([5.0]))[0] - S.crps_samples(x[None, :], np.array([5.0]))[0]) < 0.01


def test_four_markets_are_tracked_as_b11_and_two_as_tabpfn():
    assert set(G.B11_ONLY) == {"pass_yds", "rush_yds", "rec", "rec_yds"}
    assert G.SOURCES["pass_att"] == G.SOURCES["rush_att"] == ("tabpfn_forecasts", "T-props-1")

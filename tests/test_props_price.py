"""Hand cases and planted answers for docs/props_tabpfn_b12_price_preregistration.md."""
import numpy as np
import pytest

from nflbet.propsml import price as P


def test_p_over_from_cdf_and_runs_at_half_point_lines():
    pmf = np.array([0.1, 0.2, 0.3, 0.25, 0.15])             # Y = 0..4
    cdf = np.cumsum(pmf)
    assert P.p_over_cdf(cdf, 2.5) == pytest.approx(0.4)      # P(Y >= 3)
    assert P.p_over_cdf(cdf, 0.5) == pytest.approx(0.9)
    assert P.p_over_cdf(cdf, 9.5) == 0.0                      # beyond the grid
    runs = np.array([0, 1, 2, 3, 3, 4, 4, 4, 2, 1])
    assert P.p_over_runs(runs, 2.5) == pytest.approx(0.5)


def test_devig_screens_and_log_loss_hand_cases():
    p, hold = P.quote(-110, -110)
    assert p == pytest.approx(0.5) and hold == pytest.approx(2 * 110 / 210 - 1)
    p, _ = P.quote(-150, 120)                                  # implied .6 and .4545: de-vig .6/1.0545
    assert p == pytest.approx(0.6 / (0.6 + 100 / 220))
    assert P.passes_screens(24.0, -110, -110) == "whole-number line"
    assert P.passes_screens(24.5, -110, -110) is None
    assert P.passes_screens(1.5, 220, -300) == "fails the price screens"     # the BetMGM junk-quote example (de-vig p ~ .27)
    assert P.passes_screens(24.5, -110, -110) is None
    ll = P.log_loss(np.array([0.8, 0.8]), np.array([1.0, 0.0]))
    assert ll == pytest.approx([-np.log(0.8), -np.log(0.2)])
    assert P.log_loss(np.array([0.0]), np.array([1.0]))[0] == pytest.approx(-np.log(0.001))   # clipped


def test_side_result_picks_the_larger_ev_side():
    ev, r, won, imp = P.side_result(0.60, -110, -110, 1.0)     # model likes the over, over hits
    assert won == 1.0 and r == pytest.approx(100 / 110) and ev == pytest.approx(0.6 * (1 + 100 / 110) - 1)
    ev, r, won, imp = P.side_result(0.40, -110, -110, 1.0)     # model likes the under, over hits: loss
    assert won == 0.0 and r == -1.0


def _gap(model_noise, market_noise, n=6000, seed=1, informed=False):
    rng = np.random.default_rng(seed)
    p_true = rng.uniform(0.3, 0.7, n)
    y = (rng.random(n) < p_true).astype(float)
    market = np.clip(p_true + rng.normal(0, market_noise, n), 0.02, 0.98)
    model = np.clip(p_true + rng.normal(0, model_noise, n), 0.02, 0.98)
    return float((P.log_loss(model, y) - P.log_loss(market, y)).mean())


def test_planted_better_model_wins_noise_loses_equal_ties():
    assert _gap(0.0, 0.08) < -0.005          # the truth against a noisy market: negative (model better)
    assert _gap(0.08, 0.0) > 0.005           # a noisy model against the truth: positive
    assert _gap(0.0, 0.0) == pytest.approx(0.0, abs=1e-12)   # equal probabilities tie exactly

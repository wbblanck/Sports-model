"""Known-answer tests for src/nflbet/gamesim/open_compare.py (docs/gamesim_open_preregistration.md, step 1)."""
import numpy as np

from nflbet.gamesim import open_compare as O


def test_team_map_and_key():
    assert O.game_key(2024, 3, "OAK", "LAR") == "2024_03_LA_LV"
    assert O.map_team("LAC") == "LAC" and O.map_team("SD") == "LAC"


def test_spread_bets_hand_cases():
    line = np.array([3.0, 3.0, 3.0, 3.0, 3.0])
    fair = np.array([5.0, 5.0, 1.0, 1.0, 3.5])  # home, home, away, away, below threshold
    result = np.array([7.0, 3.0, 0.0, 10.0, 9.0])  # home covers, push, away covers, away loses, (no bet)
    sel, pnl, won, push = O.spread_bets(line, fair, result)
    assert sel.tolist() == [True, True, True, True, False]
    assert won.tolist() == [True, False, True, False] and push.tolist() == [False, True, False, False]
    assert np.allclose(pnl, [100 / 110, 0.0, 100 / 110, -1.0])


def test_total_bets_hand_cases():
    sel, pnl, won, push = O.total_bets(np.array([44.0, 44.0, 44.0]), np.array([46.0, 42.0, 46.0]), np.array([50.0, 44.0, 40.0]))
    assert won.tolist() == [True, False, False] and push.tolist() == [False, True, False]
    assert np.allclose(pnl, [100 / 110, 0.0, -1.0])


def test_profit_plus_price():
    assert np.allclose(O.profit([150.0, -200.0], [True, True]), [1.5, 0.5])


def test_simulator_equal_to_open_makes_no_bets():
    o = np.linspace(-7, 7, 40)
    sel, *_ = O.spread_bets(o, o.copy(), o + 3)
    assert sel.sum() == 0


def _planted(seed=1, n=400):
    rng = np.random.default_rng(seed)
    cl = np.repeat(np.arange(n // 10), 10)
    o = rng.normal(0, 5, n)
    return rng, cl, o


def test_planted_simulator_equals_result_gives_slope_one_and_all_covers():
    rng, cl, o = _planted()
    result = o + rng.normal(0, 12, len(o))
    t = O.slope_test(result, o, result - o, cl, B=300)  # fair = result
    assert abs(t["est"] - 1.0) < 1e-6 and t["p"] < 0.01
    sel, pnl, won, push = O.spread_bets(o, result.copy(), result, t=1.5)
    assert won.all() and not push.any()


def test_planted_drift_toward_simulator_recovered_and_noise_is_not():
    rng, cl, o = _planted(2, 800)
    fair = o + rng.normal(0, 4, len(o))
    close = o + 0.3 * (fair - o) + rng.normal(0, 1.0, len(o))
    t = O.move_test(close, o, fair, cl, B=400)
    assert 0.2 < t["est"] < 0.4 and t["p"] < 0.01
    noise = O.move_test(o + rng.normal(0, 1.0, len(o)), o, fair, cl, B=400)
    assert abs(noise["est"]) < 0.1 and noise["p"] > 0.05


def test_bootstrap_p_rule():
    s = O.summarize(0.0, np.array([-1.0] * 5 + [1.0] * 5))
    assert abs(s["p"] - 6 / 11) < 1e-12


def test_clv_toward_bet():
    assert O.clv_toward_bet(np.array([3.0, 3.0]), np.array([4.0, 4.0]), np.array([5.0, 1.0])).tolist() == [1.0, -1.0]


def test_per_game_prices_and_nan_fallback():
    line, fair, res = np.array([3.0, 3.0, 3.0]), np.array([5.0, 1.0, 1.0]), np.array([7.0, 0.0, 0.0])
    px = (np.array([150.0, np.nan, np.nan]), np.array([-200.0, -150.0, np.nan]))  # (home prices, away prices)
    sel, pnl, won, push = O.spread_bets(line, fair, res, price=px)
    assert np.allclose(pnl, [1.5, 100 / 150, 100 / 110])  # home at +150; away at -150; away NaN falls back to -110

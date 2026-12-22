import numpy as np
import polars as pl

from nflbet.gamesim import closing as CL


def frame(n=400, seed=0, perfect=False, same=False):
    rng = np.random.default_rng(seed)
    season = np.repeat([2022, 2023, 2024, 2025], n // 4)
    week = np.tile(np.arange(2, 2 + n // 4 // 1)[: n // 4] % 17 + 2, 4)
    close = rng.normal(2, 6, n)
    result = close + rng.normal(0, 12, n)
    fair = result.copy() if perfect else (close.copy() if same else close + rng.normal(0, 2, n))
    tot_close = rng.normal(45, 4, n)
    tot = tot_close + rng.normal(0, 10, n)
    simt = tot.copy() if perfect else (tot_close.copy() if same else tot_close + rng.normal(0, 2, n))
    return pl.DataFrame({"season": season, "week": week, "game_id": [f"g{i}" for i in range(n)], "result": result, "spread_line": close, "fair": fair,
                         "home_spread_odds": np.full(n, -110.0), "away_spread_odds": np.full(n, -110.0), "total": tot, "total_line": tot_close,
                         "sim_total": simt, "over_odds": np.full(n, -110.0), "under_odds": np.full(n, -110.0)})


def test_sim_equal_to_close_makes_no_bets():
    x = frame(same=True)
    r = CL.spread_metrics(x)
    assert all(v["n"] == 0 for v in r["bets"].values())
    assert all(v["n"] == 0 for v in CL.total_metrics(x)["bets"].values())


def test_sim_equal_to_actual_is_found():
    x = frame(perfect=True)
    s = CL.spread_metrics(x)
    assert abs(s["t1"]["coef"] - 1.0) < 1e-6 and s["mae_sim"] < 1e-9
    b = s["bets"]["1.5"]
    assert b["win_rate"] == 1.0 and b["roi"] > 0.9            # all wins at -110 return 100/110 each
    t = CL.total_metrics(x)
    assert t["bets"]["1.5"]["win_rate"] == 1.0


def test_hand_cases_pushes_and_prices():
    sim = np.array([3.0, 3.0, -3.0, 5.0])
    line = np.array([0.0, 0.0, 0.0, 0.0])
    act = np.array([4.0, 0.0, -1.0, -2.0])           # home win, push, away side wins, home side loses
    oa = np.array([150.0, -110.0, -110.0, -110.0])   # side A price
    ob = np.array([-110.0] * 4)
    sel, pnl, won, push = CL.side_bets(sim, line, act, oa, ob, 1.0)
    assert sel.all() and list(push) == [False, True, False, False]
    assert abs(pnl[0] - 1.5) < 1e-9 and pnl[1] == 0.0 and abs(pnl[2] - 100 / 110) < 1e-9 and pnl[3] == -1.0


def test_random_sim_noise_is_not_a_signal():
    x = frame(n=1200, seed=3)
    s = CL.spread_metrics(x)
    assert s["t1"]["lo"] < 0 < s["t1"]["hi"] or abs(s["t1"]["coef"]) < 0.3

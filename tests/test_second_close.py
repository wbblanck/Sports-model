"""Known answers for docs/second_close_preregistration.md (precondition 6)."""
import numpy as np
import polars as pl

from nflbet.gamesim import second_close as SC


def _frame(n_per_week=6, weeks=16, seed=0):
    rows = []
    for s in SC.SEASONS:
        for w in range(2, 2 + weeks):
            for g in range(n_per_week):
                rows.append((s, w, f"{s}_{w:02d}_A{g}_B{g}"))
    return pl.DataFrame(rows, schema=["season", "week", "game_id"], orient="row")


def _build(rng, kind):
    """kind 'planted': first close makes every bet win and the alternate close every bet lose. 'noise': two exchangeable noisy closes."""
    x = _frame()
    n = x.height
    m = np.round(rng.normal(0, 13, n))
    t = np.round(rng.normal(44, 10, n))
    if kind == "planted":
        e, d = rng.integers(0, 2, n), rng.integers(0, 2, n) * 0.5
        f = m + 3 + e
        c1, c2 = f + 3 + d, f - 1.5 - d
        ft = t + 3 + e
        tc1, tc2 = ft + 3 + d, ft - 1.5 - d
    else:
        f, ft = m + rng.normal(0, 10, n), t + rng.normal(0, 8, n)
        c1, tc1 = m + np.round(rng.normal(0, 7, n)), t + np.round(rng.normal(0, 7, n))
        # exchangeable closes (same noise law, independent draws): the null of equal information holds by construction
        c2, tc2 = m + np.round(rng.normal(0, 7, n)), t + np.round(rng.normal(0, 7, n))
    def mk(c, tc):
        return x.with_columns(pl.Series("result", m), pl.Series("fair", f), pl.Series("spread_line", c), pl.Series("total", t),
                              pl.Series("sim_total", ft), pl.Series("total_line", tc),
                              *[pl.lit(-110.0).alias(k) for k in ("home_spread_odds", "away_spread_odds", "over_odds", "under_odds")])
    return mk(c1, tc1), mk(c2, tc2)


def test_game_id_and_sign_mapping():
    assert SC.their_game_id("2024_05_LV_LA") == "2024_05_OAK_LAR"
    assert SC.their_game_id("2024_05_LAC_KC") == "2024_05_LAC_KC"
    j = pl.DataFrame({"game_id": ["2024_05_LV_KC"], "home_spread_last": [-3.0], "home_spread_last_price": [None], "away_spread_last_price": [None],
                      "total_line_last": [44.5], "over_price_last": [-105], "under_price_last": [None]},
                     schema_overrides={"home_spread_last_price": pl.Float64, "away_spread_last_price": pl.Float64, "under_price_last": pl.Int64})
    a = SC.with_alt_close(j, quoted=True)
    assert a["spread_line"][0] == 3.0 and a["total_line"][0] == 44.5            # home favored by 3 -> +3.0
    assert a["over_odds"][0] == -105 and a["under_odds"][0] == -110 and a["home_spread_odds"][0] == -110
    assert SC.with_alt_close(j, quoted=False)["over_odds"][0] == -110


def test_join_raises_on_missing():
    x = _frame().head(2)
    lines = pl.DataFrame({"game_id": [SC.their_game_id(x["game_id"][0])], "home_spread_last": [-1.0], "total_line_last": [40.0]})
    try:
        SC.join_close(x, lines)
    except ValueError:
        return
    raise AssertionError("a missing game must raise")


def test_identical_closes_give_exact_zero():
    first, _ = _build(np.random.default_rng(1), "noise")
    out = SC.primary(first, first, SC.Shared(first))
    assert all(v["diff"] == 0 and v["p"] == 1.0 and not v["reject"] for v in out.values())


def test_planted_sensitivity_rejects_h1_h2():
    first, alt = _build(np.random.default_rng(2), "planted")
    out = SC.primary(first, alt, SC.Shared(first))
    assert abs(out["H1"]["first"] - 100 / 110) < 1e-12 and out["H1"]["alt"] == -1.0
    assert abs(out["H2"]["first"] - 100 / 110) < 1e-12 and out["H2"]["alt"] == -1.0
    assert out["H1"]["reject"] and out["H2"]["reject"]


def test_t1_recovers_planted_coefficient():
    rng = np.random.default_rng(3)
    x = _frame()
    close, pred = rng.normal(0, 6, x.height), rng.normal(0, 6, x.height)
    y = 1.0 + 0.4 * close + 0.7 * (pred - close)
    sh = SC.Shared(x)
    full, boot = sh.t1(y, close, pred)
    assert abs(full - 0.7) < 1e-9 and np.allclose(boot, 0.7, atol=1e-9)


def test_noise_family_wise_rate_near_alpha():
    rng, rej = np.random.default_rng(4), 0
    reps = 200
    for _ in range(reps):
        first, alt = _build(rng, "noise")
        rej += any(v["reject"] for v in SC.primary(first, alt, SC.Shared(first, reps=1000)).values())
    assert rej / reps <= 0.09, rej / reps


def test_hand_pushes_and_profits_via_primary_inputs():
    from nflbet.gamesim import closing as CL
    sim, line, act = np.array([5.0, 5.0, -4.0]), np.array([3.0, 3.0, -1.0]), np.array([3.0, 4.0, -9.0])
    sel, pnl, won, push = CL.side_bets(sim, line, act, np.array([-110.0] * 3), np.array([-110.0] * 3), 1.5)
    assert sel.all() and push.tolist() == [True, False, False]
    assert np.allclose(pnl, [0.0, 100 / 110, 100 / 110])                        # push 0, home covers, away covers
    # +150 price: a win pays 1.5
    _, pnl2, _, _ = CL.side_bets(np.array([5.0]), np.array([3.0]), np.array([9.0]), np.array([150.0]), np.array([-110.0]), 1.5)
    assert np.allclose(pnl2, [1.5])
    assert not CL.side_bets(np.array([3.0]), np.array([3.0]), np.array([9.0]), np.array([-110.0]), np.array([-110.0]), 0.5)[0].any()   # fair = close: no bets

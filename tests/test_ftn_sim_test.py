import numpy as np
import polars as pl

from nflbet.gamesim import ftn_test as F


def _tab(rows):
    return pl.DataFrame(rows, schema=["game_id", "team", "num", "den"], orient="row")


ORDER = pl.DataFrame({"game_id": ["g1", "g2", "g3", "h1"], "season": [2022, 2022, 2022, 2023], "week": [1, 2, 3, 1]})


def _rates(tab, league=0.3, mean_den=10.0):
    return F.pre_rates(tab, "num", "den", league, mean_den, ORDER)


def test_pre_rate_hand_case_and_season_carry_over():
    tab = _tab([("g1", "A", 5, 10), ("g2", "A", 1, 10), ("g3", "A", 9, 10), ("h1", "A", 0, 10)])
    r = _rates(tab).sort("season", "week")
    kn = F.K * 10.0
    assert abs(r["pre"][0] - 0.3) < 1e-12                                   # no earlier games, no prior season: league
    exp2 = (5 + kn * 0.3) / (10 + kn)                                       # one earlier game, weight 1
    assert abs(r["pre"][1] - exp2) < 1e-12
    w = [0.5 ** (1 / F.H), 1.0]                                             # two earlier games, the older one half-weighted 1 game back
    exp3 = (w[0] * 5 + w[1] * 1 + kn * 0.3) / (w[0] * 10 + w[1] * 10 + kn)
    assert abs(r["pre"][2] - exp3) < 1e-12
    w3 = [0.5 ** (2 / F.H), 0.5 ** (1 / F.H), 1.0]                          # season 2022 final estimate feeds the 2023 prior
    fin = (w3[0] * 5 + w3[1] * 1 + w3[2] * 9 + kn * 0.3) / (sum(w3) * 10 + kn)
    assert abs(r["pre"][3] - (0.3 + F.R * (fin - 0.3))) < 1e-12


def test_pre_rate_never_uses_the_game_itself_or_later_games():
    a = _rates(_tab([("g1", "A", 5, 10), ("g2", "A", 1, 10), ("g3", "A", 9, 10), ("h1", "A", 2, 10)])).sort("season", "week")
    b = _rates(_tab([("g1", "A", 5, 10), ("g2", "A", 1, 10), ("g3", "A", 0, 10), ("h1", "A", 2, 10)])).sort("season", "week")
    assert list(a["pre"][:3]) == list(b["pre"][:3])                         # changing game 3 leaves its own and earlier rows alone
    assert a["pre"][3] != b["pre"][3]


def test_fits_recover_known_coefficients():
    rng = np.random.default_rng(1)
    X = np.c_[np.ones(4000), rng.normal(size=(4000, 2))]
    beta = np.array([-1.0, 0.5, -0.3])
    n = np.full(4000, 40.0)
    y = n / (1 + np.exp(-X @ beta))                                         # noise-free expected counts
    assert np.allclose(F.fit_logit(X, y, n), beta, atol=1e-5)
    yw = X @ np.array([7.0, 1.0, -2.0])
    assert np.allclose(F.fit_wls(X, yw, np.ones(4000)), [7.0, 1.0, -2.0], atol=1e-6)


def _plant(effect, seed, N=3000):
    rng = np.random.default_rng(seed)
    x, z = rng.normal(0, 0.3, N), rng.normal(0, 0.3, N)
    X = np.c_[np.ones(N), x, rng.normal(0, 0.3, N)]
    Xf = np.c_[X, z]
    n = np.full(N, 35.0)
    y = rng.binomial(35, 1 / (1 + np.exp(-(-2.7 + 0.4 * x + effect * z))))
    half = N // 2
    bb, bf = F.fit_logit(X[:half], y[:half], n[:half]), F.fit_logit(Xf[:half], y[:half], n[:half])
    sc = F.row_scores("logit", X[half:], Xf[half:], bb, bf, y[half:], n[half:])
    cl = np.arange(N - half) // 30
    return F.cluster_interval(sc, cl, n[half:], 0.05 / 4 / 2, reps=500)


def test_planted_signal_found_and_noise_not():
    est, lo, hi = _plant(1.5, 3)
    assert lo > 0 and est > 0
    fp = sum(_plant(0.0, s)[1] > 0 for s in range(40))
    assert fp <= 2                                                          # Bonferroni-level interval: almost never "passes" on noise


def test_pa_shift_hand_case_and_format():
    pre = pl.DataFrame({"game_id": ["g1", "g1"], "team": ["A", "B"], "pa_off": [0.05, -0.02]})
    s = F.pa_shift(pre, 10.0, coef=5.0)
    assert abs(s[("g1", "A")]["ypc"] - 5.0 * 0.05 / 10.0) < 1e-12 and abs(s[("g1", "B")]["ypc"] + 5.0 * 0.02 / 10.0) < 1e-12
    assert set(s[("g1", "A")]) == {"ypc"}                      # touches only the offense's yards-per-completion scale

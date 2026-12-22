import numpy as np
import pytest

from nflbet.quant import line_test as L


def world(seed, c=0.0, lean=0.0, n=4000, models=6, alike=0.7):
    rng = np.random.default_rng(seed)
    g, week = rng.integers(0, 4, n), np.sort(rng.integers(0, 34, n))
    x = rng.normal(0, 0.25, n)
    shared = rng.normal(0, 1, n)
    view = 0.4 * (alike ** 0.5 * shared + (1 - alike) ** 0.5 * rng.normal(0, 1, (models, n)))
    tilt = lean * np.array([1, -1, 1, -1])[g]
    y = (rng.random(n) < L.expit(x + tilt + c * view[0])).astype(float)
    return y, L.expit(x), g, week, view + x + 0.3 * np.sign(tilt)


def scores(w, own=True):
    y, price, g, week, v = w
    Z = L.controls(price, g) if own else np.column_stack([np.ones(len(y)), L.logit(price)])
    return np.stack([L.week_scores(Z, m, y, week, np.arange(34)) for m in v])


def test_fit_by_hand():
    y = np.array([1.0] * 3 + [0.0] + [1.0] + [0.0] * 3)                      # 3 of 4 and 1 of 4: log-odds +log 3 and -log 3
    Z = np.column_stack([np.ones(8), np.repeat([1.0, 0.0], 4)])
    assert L.fit(Z, y) == pytest.approx([-np.log(3), 2 * np.log(3)])


def test_t_by_hand():
    assert L.tstat(np.array([1.0, 2.0, 3.0])) == pytest.approx(6 / np.sqrt(3))        # mean 2 / (sd 1 / root 3)


def test_planted_weight_recovered_and_found():
    y, price, g, week, v = w = world(1, c=0.5, n=40_000)
    assert L.weight(L.controls(price, g), v[0], y) == pytest.approx(0.5, abs=0.08)
    p = L.stepdown(scores(w)[:, None, :], draws=20_000)
    assert p[0] < 0.001


def test_noise_and_player_blind_lean():
    """No model adds anything. Pooled controls credit a stat-wide lean to the models; controls per stat do not."""
    clean = np.array([L.p_value(scores(world(s, lean=0.15)))[0] < 0.05 for s in range(600)])
    fooled = np.array([L.p_value(scores(world(s, lean=0.15), own=False))[0] < 0.05 for s in range(200)])
    assert clean.mean() < 0.05 + 3 * np.sqrt(0.05 * 0.95 / 600) and fooled.mean() > 0.3


def test_stepdown_false_pass_rate_and_against_holm():
    P = np.array([L.stepdown(scores(world(s))[:, None, :], draws=2000, seed=s) for s in range(400)])
    assert (P.min(1) <= 0.05).mean() < 0.05 + 3 * np.sqrt(0.05 * 0.95 / 400)
    holm = lighter = 0
    for s in range(150):
        S = scores(world(s, c=0.35))
        holm += L.p_value(S)[0] * 6 <= 0.05
        lighter += L.stepdown(S[:, None, :], draws=2000, seed=s)[0] <= 0.05
    assert lighter >= holm


def test_every_method_must_pass():
    S = scores(world(3, c=0.6, n=20_000))
    both, one = np.stack([S, S], 1), np.stack([S, np.zeros_like(S)], 1)
    assert L.stepdown(both, 5000)[0] == L.stepdown(S[:, None, :], 5000)[0] < 0.01 and L.stepdown(one, 5000)[0] > 0.5


def test_many_models_at_once():
    y, price, g, week, v = w = world(5)
    assert L.week_scores(L.controls(price, g), v.T, y, week, np.arange(34)) == pytest.approx(scores(w))

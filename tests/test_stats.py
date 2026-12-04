"""Holm and the exact binomial on hand cases, a planted signal and noise, and agreement with the inline loops the
frozen scripts (batch1, batch3, batch4, batch5, market_ev_test) still use."""
import numpy as np
import pytest
from scipy import stats as sp

from nflbet.quant import stats as S


def test_holm_hand_cases():
    assert S.holm({"a": 0.01, "b": 0.02, "c": 0.04}) == {"a": True, "b": True, "c": True}
    assert S.holm({"a": 0.01, "b": 0.03, "c": 0.04}) == {"a": True, "b": False, "c": False}
    assert S.holm({"a": 0.03, "b": 0.001, "c": 0.9}) == {"a": False, "b": True, "c": False}
    lv = S.holm_levels({"a": 0.001, "b": 0.02}, 0.05)
    assert lv["a"] == (0.025, True) and lv["b"] == (0.05, True)


def test_holm_stops_at_first_failure_even_if_a_later_p_is_small_enough():
    # sorted: .04 fails its level .05/2 = .025, so .045 (level .05) must fail too
    assert S.holm({"a": 0.04, "b": 0.045}) == {"a": False, "b": False}


def test_holm_side_condition_and_strict():
    lv = S.holm_levels({"a": 0.001, "b": 0.002}, 0.05, ok={"a": False})
    assert lv["a"][1] is False and lv["b"][1] is False       # a failed side condition stops the chain
    assert S.holm_levels({"a": 0.025}, 0.05, strict=False)["a"][1] is True
    assert S.holm_levels({"a": 0.025, "b": 0.9}, 0.05, strict=True)["a"][1] is False   # p == level fails when strict


def _inline(p, alpha, ok=None):
    """The loop in scripts/batch5.py, copied."""
    order = sorted(p, key=p.get)
    stop, out = False, {}
    for i, n in enumerate(order):
        lvl = alpha / (len(order) - i)
        good = (not stop) and p[n] <= lvl and (ok or {}).get(n, True)
        out[n] = (lvl, bool(good))
        stop = stop or not good
    return out


def test_agrees_with_the_inline_script_loop_on_random_inputs():
    rng = np.random.default_rng(3)
    for _ in range(300):
        m = int(rng.integers(1, 7))
        p = {f"t{i}": float(rng.choice([rng.random(), rng.random() * 0.03])) for i in range(m)}
        ok = {k: bool(rng.random() > 0.2) for k in p}
        assert S.holm_levels(p, 0.05, ok) == _inline(p, 0.05, ok)


def test_binom_upper_hand_cases():
    assert S.binom_upper(0, 10) == 1.0 and S.binom_upper(11, 10) == 0.0
    assert S.binom_upper(8, 10) == pytest.approx(56 / 1024)        # (45 + 10 + 1) / 1024
    assert S.binom_upper(5, 5) == pytest.approx(1 / 32)
    assert S.binom_upper(2, 3, 0.25) == pytest.approx(3 * 0.25 ** 2 * 0.75 + 0.25 ** 3)


def test_binom_upper_matches_scipy():
    for n in (7, 40, 300):
        for k in (0, n // 3, n // 2, n // 2 + 5, n):
            assert S.binom_upper(k, n) == pytest.approx(sp.binom.sf(k - 1, n, 0.5), rel=1e-9, abs=1e-15)


def test_planted_signal_found_and_noise_not():
    rng = np.random.default_rng(11)
    n = 400
    signal = int((rng.random(n) < 0.62).sum())                      # a 62% rule
    noise = int((rng.random(n) < 0.50).sum())                       # a coin
    p = {"signal": S.sign_test_upper(signal, n - signal), "noise": S.sign_test_upper(noise, n - noise)}
    rej = S.holm(p)
    assert rej["signal"] is True and rej["noise"] is False
    # under pure noise the family-wise rejection rate stays near or under alpha
    hits = 0
    for _ in range(400):
        ws = rng.binomial(200, 0.5, 4)
        hits += any(S.holm({f"r{i}": S.sign_test_upper(int(w), 200 - int(w)) for i, w in enumerate(ws)}).values())
    assert hits / 400 < 0.09

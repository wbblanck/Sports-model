"""Known answers for docs/props_anchored_preregistration.md."""
import numpy as np
import pytest

from nflbet.propsml import anchor as AN, price as P


def test_logit_roundtrip_and_fit_recovers_planted_weights():
    assert AN.expit(AN.logit(np.array([0.3, 0.5, 0.8]))) == pytest.approx([0.3, 0.5, 0.8])
    rng = np.random.default_rng(0)
    n = 60000
    x1, x2 = rng.normal(0, 0.4, n), rng.normal(0, 0.4, n)
    y = (rng.random(n) < AN.expit(0.1 + 0.8 * x1 + 0.5 * x2)).astype(float)
    w = AN.fit(AN.expit(x1), AN.expit(x2), y)
    assert w == pytest.approx([0.1, 0.8, 0.5], abs=0.05)


def _world(n, seed, model_kind):
    rng = np.random.default_rng(seed)
    z = rng.normal(0, 0.5, n)                       # true logit
    y = (rng.random(n) < AN.expit(z)).astype(float)
    market = AN.expit(z + rng.normal(0, 0.35, n))   # noisy view of the truth
    if model_kind == "info":
        model = AN.expit(z + rng.normal(0, 0.15, n))        # an independent, sharper view
    elif model_kind == "noise":
        model = AN.expit(rng.normal(0, 0.5, n))             # unrelated to the outcome
    else:
        model = AN.expit(3.0 * (z + rng.normal(0, 0.15, n)))  # informative but over-confident
    return market, model, y


def _gap(market, model, y, train):
    w = AN.fit(market[train], model[train], y[train])
    te = ~train
    return w, float((P.log_loss(AN.predict(w, market[te], model[te]), y[te]) - P.log_loss(market[te], y[te])).mean())


def test_planted_information_is_found():
    m, x, y = _world(40000, 1, "info")
    tr = np.arange(len(y)) < 20000
    w, gap = _gap(m, x, y, tr)
    assert w[2] > 0.2 and gap < -0.005
    w0 = AN.fit_market_only(m[tr], y[tr])
    gap0 = float((P.log_loss(AN.predict_market_only(w0, m[~tr]), y[~tr]) - P.log_loss(m[~tr], y[~tr])).mean())
    assert gap < gap0 - 0.005                         # a real second view beats re-scaling the market alone


def test_planted_noise_is_not_found():
    m, x, y = _world(40000, 2, "noise")
    tr = np.arange(len(y)) < 20000
    w, gap = _gap(m, x, y, tr)
    assert abs(w[2]) < 0.1
    # the anchored model still beats a noisy market a little, but only by re-scaling the market itself (b < 1): the same fit with the
    # model's weight held at 0 does as well, so "anchored beats market" alone would wrongly credit the model
    w0 = AN.fit_market_only(m[tr], y[tr])
    gain_market_only = float((P.log_loss(AN.predict_market_only(w0, m[~tr]), y[~tr]) - P.log_loss(m[~tr], y[~tr])).mean())
    assert gain_market_only < -0.003 and abs(gap - gain_market_only) < 0.002


def test_overconfident_model_is_shrunk_and_beats_its_raw_self():
    m, x, y = _world(40000, 3, "overconfident")
    tr = np.arange(len(y)) < 20000
    w, gap = _gap(m, x, y, tr)
    raw = float((P.log_loss(x[~tr], y[~tr]) - P.log_loss(m[~tr], y[~tr])).mean())
    anchored = float((P.log_loss(AN.predict(w, m[~tr], x[~tr]), y[~tr]) - P.log_loss(m[~tr], y[~tr])).mean())
    assert anchored < raw - 0.01 and w[2] < 0.5      # raw model far worse than the market; anchored beats it, c well below 1

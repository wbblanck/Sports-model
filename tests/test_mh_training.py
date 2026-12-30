"""Known answers for scripts/mh_training.py: weather text, running-sum ridge, no peeking at later weeks, Huber's average, the level line."""
import sys
from pathlib import Path

import numpy as np
import polars as pl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
T = pytest.importorskip("mh_training")
rng = np.random.default_rng(0)


def test_weather_text_fills_only_gaps_outdoors():
    g = pl.DataFrame({"game_id": ["a", "b", "c", "d"], "wx_outdoor": [1.0, 1.0, 0.0, 1.0], "wx_wind": [None, 7.0, None, None],
                      "wx_wind_10": [None, 0.0, None, None], "wx_cold": [None, 0.0, None, None]})
    t = pl.DataFrame({"game_id": ["a", "b", "c"], "weather": ["Rain Temp: 28° F, Humidity: 52%, Wind: NE 16 mph", "Temp: 50° F, Wind: S 20 mph", "Temp: 20° F, Wind: N 30 mph"]})
    o = T.fill_weather(g, t)
    assert o["wx_wind"].to_list() == [16.0, 7.0, None, None]
    assert o["wx_wind_10"].to_list() == [6.0, 0.0, None, None] and o["wx_cold"].to_list() == [12.0, 0.0, None, None]
    assert pl.Series(["Temp: -3° F, Wind: 5-10 mph"]).str.extract(T.TEMP).to_list() == ["-3"]


def test_ridge_matches_scikit_learn():
    pytest.importorskip("sklearn")
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import Ridge
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    X = rng.normal(size=(500, 5))
    X[::7, 2] = np.nan
    y = 5 + 2 * X[:, 0] + rng.normal(size=500)
    w = np.where(np.arange(400) < 200, 0.5, 1.0)
    ref = make_pipeline(SimpleImputer(strategy="median", add_indicator=True), StandardScaler(), Ridge(alpha=31.6)).fit(X[:400], y[:400], ridge__sample_weight=w)
    assert np.allclose(ref.predict(X[400:]), T.Ridge(X[:400], y[:400], w).predict(X[400:], [31.6])[:, 0])


def fake(n=1200, late=0.0):
    r = np.random.default_rng(1)
    season, week = np.repeat(np.arange(2014, 2020), n // 6), np.tile(np.arange(n // 6) % 18 + 1, 6)
    X = r.normal(size=(n, 4))
    y = 10 + 3 * X[:, 0] + r.normal(size=n)
    y[(season == 2019) & (week >= 9)] += late
    return {"X": {"v3": X}, "y": y, "season": season, "week": week}


def test_weekly_refits_never_see_the_week_they_forecast():
    a, b = fake(), fake(late=1000.0)
    week = a["week"][a["season"] == 2019]
    for f in (lambda D: T.linear(D, D, "v3", "", 2019, {})[0], lambda D: T.forest(D, D, "v3", {}, 2019, {"trees": 20})):
        x, z = f(a), f(b)
        assert np.allclose(x[week <= 9], z[week <= 9])            # week 9's own outcomes are not used for week 9
        assert not np.allclose(x[week >= 13], z[week >= 13])      # later weeks have learned from it


def test_linear_finds_a_planted_signal_and_not_noise():
    D = fake()
    f, _ = T.linear(D, D, "v3", "", 2019, {})
    te = D["season"] == 2019
    assert np.corrcoef(f, D["X"]["v3"][te, 0])[0, 1] > 0.99
    D["y"] = rng.normal(size=len(D["y"]))
    f, pen = T.linear(D, D, "v3", "", 2019, {}, weekly=False)
    assert f.std() < 0.15


def test_huber_average_is_put_back():
    X = rng.normal(size=(2000, 2)).astype(np.float32)
    y = rng.exponential(30, size=2000)                            # lopsided, like yards
    f = T.grow(X, y, "huber", "10", 50)(X, 50)
    assert abs(f.mean() / y.mean() - 1) < 1e-4


def test_level_line():
    f = rng.uniform(1, 5, 5000)
    a, b = T.straighten(f, 1 + 0.5 * f)
    assert abs(a - 1) < 1e-9 and abs(b - 0.5) < 1e-9
    a, b = T.straighten(f, 5 - f)                                 # a forecast that points the wrong way is flattened, not flipped
    assert b == 0 and abs(a - (5 - f).mean()) < 1e-9


def test_expected_count_from_class_chances():
    slow = pytest.importorskip("mh_training_slow")

    class Fake:
        classes_ = np.array([0, 1, 3])

        def predict_proba(self, X):
            return np.tile([0.5, 0.25, 0.25], (len(X), 1))

    assert np.allclose(slow.mean_of_classes(Fake(), np.zeros((4500, 2))), 1.0) and len(slow.mean_of_classes(Fake(), np.zeros((4500, 2)))) == 4500

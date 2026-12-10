"""Known answers for docs/gamesim_inputs_preregistration.md Parts B and C (synthetic games only)."""
import numpy as np
import polars as pl

from nflbet.gamesim import inputs_game as IG


def synth(n_seasons=6, venue_eff=None, rest_coef=0.0, seed=0, teams=32, noise=3.0):
    rng = np.random.default_rng(seed)
    rows, gid = [], 0
    venue_eff = venue_eff or {}
    for s in range(2017, 2017 + n_seasons):
        for w in range(2, 19):
            for i in range(teams // 2):
                gid += 1
                v = f"S{i}"
                fair = rng.normal(0, 5)
                hr, ar = int(rng.choice([6, 7, 7, 8, 10])), int(rng.choice([6, 7, 7, 8, 10]))
                res = fair + venue_eff.get(v, 0.0) + rest_coef * np.clip(hr - ar, -7, 7) + rng.normal(0, noise)
                rows.append(dict(season=s, week=w, game_id=f"g{gid}", result=float(res), neutral=False, fair=float(fair),
                                 p_home=float(1 / (1 + np.exp(-fair / 5))), home_rest=hr, away_rest=ar, div_game=int(rng.random() < 0.3), stadium_id=v))
    df = pl.DataFrame(rows)
    return df.select("season", "week", "game_id", "result", "neutral", "fair", "p_home"), df.select("game_id", "home_rest", "away_rest", "div_game", "stadium_id")


def prepped(**kw):
    f, s = synth(**kw)
    return IG.prep(f, s)


def test_planted_venue_effect_is_recovered_and_noise_is_not():
    x = prepped(venue_eff={"S3": 3.0}, seed=1)
    v = IG.venue_term(x)
    s3 = np.array([i == "S3" for i in x["stadium_id"].to_list()])
    late = (x["season"].to_numpy() >= 2021)
    assert 1.5 < v[s3 & late].mean() < 3.2            # shrunk toward 0 but clearly positive
    assert abs(v[~s3 & late].mean()) < 0.35
    null = IG.venue_term(prepped(seed=2))
    assert np.abs(null[(prepped(seed=2)["season"].to_numpy() >= 2021)]).mean() < 0.8


def test_planted_rest_effect_is_recovered_and_null_is_near_zero():
    x = prepped(rest_coef=0.3, seed=3)
    beta = IG.fit_terms(x, IG.venue_term(x), use_venue=False)
    assert abs(beta[IG.TERMS.index("rest")] - 0.3) < 0.2          # all five terms together: rest and bye flags are correlated, so wider
    alone = IG.fit_terms(x, IG.venue_term(x), terms=["rest"], use_venue=False)
    assert abs(alone[0] - 0.3) < 0.1
    x0 = prepped(seed=4)
    b0 = IG.fit_terms(x0, IG.venue_term(x0), use_venue=False)
    assert np.abs(b0).max() < 0.35


def test_no_terms_gives_the_fair_margin_exactly():
    x = prepped(seed=5)
    assert np.allclose(IG.adjust(x, np.zeros(x.height), np.zeros(0), terms=[], use_venue=False), x["fair"].to_numpy())


def test_platt_fixes_a_known_miscalibration_and_leaves_calibrated_alone():
    rng = np.random.default_rng(0)
    z = rng.normal(0, 1.2, 20000)
    true_p = 1 / (1 + np.exp(-z))
    y = (rng.random(20000) < true_p).astype(float)
    a, b = IG.platt_fit(true_p, y)
    assert abs(a) < 0.08 and abs(b - 1) < 0.08
    over = 1 / (1 + np.exp(-2.0 * z))                      # overconfident by a factor 2
    a2, b2 = IG.platt_fit(over, y)
    assert abs(b2 - 0.5) < 0.06


def test_margin_scale_is_clamped():
    f = np.array([1.0, 2.0, 3.0])
    assert IG.margin_scale(f, 5 * f) == 1.2 and IG.margin_scale(f, 0.1 * f) == 0.8 and abs(IG.margin_scale(f, 1.05 * f) - 1.05) < 1e-12

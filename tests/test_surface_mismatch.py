"""Known answers for docs/surface_mismatch_preregistration.md (written before any real residual is read)."""
import numpy as np
import polars as pl
import pytest

from nflbet.gamesim import surface as S


def sched(games):
    """games: list of (season, week, home, away, surface or '' , location)."""
    return pl.DataFrame([{"game_id": f"g{i}", "season": s, "week": w, "home_team": h, "away_team": a, "surface": su, "location": loc}
                         for i, (s, w, h, a, su, loc) in enumerate(games)])


def test_class_rule():
    assert S.surface_class("grass") == "N" and S.surface_class("grass ") == "N" and S.surface_class("dessograss") == "N"
    for v in ["fieldturf", "astroturf", "sportturf", "matrixturf", "astroplay", "a_turf"]:
        assert S.surface_class(v) == "A"
    assert S.surface_class("") is None and S.surface_class(None) is None
    with pytest.raises(ValueError):
        S.surface_class("mud")


def test_usual_surface_majority_tie_and_first_game():
    # team X hosts 8 games on grass, then 5 on turf: usual flips only when turf is the majority of the last 8
    g = [(2020, w, "X", "Y", "grass", "Home") for w in range(1, 9)] + [(2021, w, "X", "Y", "fieldturf", "Home") for w in range(1, 6)]
    g += [(2021, 6, "Z", "X", "grass", "Home")]            # X is the visitor in week 6: its usual is from earlier home games only
    f = S.features(sched(g)).to_dicts()
    away_usual = [r["away_usual"] for r in f]
    assert f[0]["home_usual"] is None                      # first-ever home game: unknown
    # first turf game (index 8) sees 8 grass; indexes 9-11 still see a grass majority (7-1, 6-2, 5-3)
    assert [f[i]["home_usual"] for i in (8, 9, 10, 11)] == ["N", "N", "N", "N"]
    # before 2021 wk5 (index 12) the last 8 are 4 grass + 4 turf -> tie -> most recent (turf)
    assert f[12]["home_usual"] == "A"
    assert f[13]["away_usual"] == "A"
    assert away_usual[0] is None                           # Y has never hosted


def test_mismatch_definition():
    g = [(2020, 1, "T", "G", "fieldturf", "Home"), (2020, 1, "G", "T", "grass", "Home"),
         (2020, 2, "T", "G", "fieldturf", "Home"),   # home turf, visitor grass: M = 1
         (2020, 3, "G", "T", "grass", "Home"),       # home grass, visitor turf: M = 1
         (2020, 4, "T", "T2", "fieldturf", "Home"), (2020, 5, "T", "G", "fieldturf", "Neutral")]
    f = S.features(sched(g))
    r = {i: f.row(i, named=True) for i in range(f.height)}
    assert r[2]["M"] == 1 and r[2]["M_AN"] == 1 and r[2]["HT"] == 1 and r[2]["AT"] == 0
    assert r[3]["M"] == 1 and r[3]["M_NA"] == 1 and r[3]["HT"] == 0 and r[3]["AT"] == 1
    assert r[4]["M"] == 0                                  # T2 has no earlier home game: unknown -> 0
    assert r[5]["M"] == 0 and r[5]["HT"] == 0 and r[5]["AT"] == 0   # neutral site


def test_no_leak_from_later_or_same_week_games():
    rng = np.random.default_rng(3)
    g = synth(rng, seasons=3)
    base = S.features(sched(g))
    # perturb the surface of every game in week >= 5 of the last season, except we compare only games before week 5 and week-5 usual surfaces
    g2 = [(s, w, h, a, ("fieldturf" if su == "grass" else "grass") if (s == 2002 and w >= 5) else su, loc) for (s, w, h, a, su, loc) in g]
    pert = S.features(sched(g2))
    ids = [i for i, (s, w, *_r) in enumerate(g) if s < 2002 or (s == 2002 and w <= 5)]
    for col in ["home_usual", "away_usual", "HT", "AT"]:
        assert base[col].gather(ids).to_list() == pert[col].gather(ids).to_list()


def synth(rng, seasons=5, teams=32, weeks=17, art_share=0.45):
    art = rng.random(teams) < art_share
    g = []
    for s in range(2000, 2000 + seasons):
        for w in range(1, weeks + 1):
            order = rng.permutation(teams)
            for i in range(0, teams, 2):
                h, a = int(order[i]), int(order[i + 1])
                g.append((s, w, f"T{h}", f"T{a}", "fieldturf" if art[h] else "grass", "Home"))
    return g


def frame(g, rng, plant=None, sd=13.0):
    f = S.features(sched(g)).with_columns(pl.Series("season", [x[0] for x in g]), pl.Series("week", [x[1] for x in g]))
    f = f.with_columns(pl.lit(1.0).alias("nn"))
    r = rng.normal(0, sd, f.height)
    for col, eff in (plant or {}).items():
        r = r + eff * f[col].to_numpy()
    return f.with_columns(pl.Series("fair", np.zeros(f.height)), pl.Series("resid", r))


def run_once(f):
    base_cols, full_cols = ["nn", "HT", "AT"], ["nn", "HT", "AT", "M"]
    b0, b1 = S.fit(f, base_cols), S.fit(f, full_cols)
    e_base = np.abs(f["resid"].to_numpy() - S.design(f, base_cols) @ b0)
    e_full = np.abs(f["resid"].to_numpy() - S.design(f, full_cols) @ b1)
    return b1, S.cluster_boot(e_full - e_base, f["season"].to_numpy() * 100 + f["week"].to_numpy(), reps=1000)


def test_zero_terms_equal_fair():
    rng = np.random.default_rng(1)
    f = frame(synth(rng, 2), rng)
    assert np.array_equal(S.predict(f, ["nn", "HT", "AT", "M"], np.zeros(4)), f["fair"].to_numpy())


def test_pure_noise_interval_includes_zero():
    hits, ss = 0, []
    for i in range(100):
        rng = np.random.default_rng(100 + i)
        f = frame(synth(rng, 3), rng)
        b, (m, lo, hi, p, sd) = run_once(f)
        hits += lo <= 0 <= hi
        ss.append(b[3])
    assert hits >= 93
    assert abs(np.mean(ss)) < 0.25


def test_planted_M_is_recovered_and_HT_only_is_not_mistaken_for_it():
    rng = np.random.default_rng(7)
    g = synth(rng, 12)
    f = frame(g, rng, plant={"M": 1.0})
    b, _ = run_once(f)
    se = coef_se(f, 3)
    assert abs(b[3] - 1.0) < 2.5 * se and abs(b[1]) < 2.5 * coef_se(f, 1)
    f2 = frame(g, np.random.default_rng(8), plant={"HT": 1.0})
    b2, _ = run_once(f2)
    assert abs(b2[3]) < 2.5 * coef_se(f2, 3) and abs(b2[1] - 1.0) < 2.5 * coef_se(f2, 1)


def test_effect_only_on_neutral_games_leaves_s_near_zero():
    rng = np.random.default_rng(9)
    g = synth(rng, 12)
    g = [(s, w, h, a, su, "Neutral" if i % 25 == 0 else loc) for i, (s, w, h, a, su, loc) in enumerate(g)]
    f = frame(g, rng)
    neutral = np.array([x[5] == "Neutral" for x in g])
    f = f.with_columns(pl.Series("nn", (~neutral).astype(float)))
    f = f.with_columns(pl.Series("resid", f["resid"].to_numpy() + 3.0 * neutral))
    b, _ = run_once(f)
    assert abs(b[3]) < 2.5 * coef_se(f, 3)


def coef_se(f, which):
    X = S.design(f, ["nn", "HT", "AT", "M"])
    r = f["resid"].to_numpy() - X @ np.linalg.lstsq(X, f["resid"].to_numpy(), rcond=None)[0]
    return float(np.sqrt(np.linalg.inv(X.T @ X)[which, which] * (r @ r) / (len(r) - 4)))

"""Known-answer checks for src/nflbet/quant/rookie_qb.py (docs/rookie_qb_preregistration.md, 'Known answers first').
Synthetic data only: no real play-by-play, draft or schedule row is read."""
import numpy as np
import polars as pl
import pytest

from nflbet.quant import rookie_qb as R


def plays(qb, team, game, season, week, n, epa=0.0, start_id=0):
    return [dict(qb=qb, team=team, game_id=game, season=season, week=week, play_id=start_id + i, epa=epa) for i in range(n)]


def starts_df(rows):
    return pl.DataFrame(rows, schema=dict(game_id=pl.Utf8, season=pl.Int64, week=pl.Int64, team=pl.Utf8, qb=pl.Utf8), orient="row")


DRAFT = pl.DataFrame({"gsis_id": ["A", "B"], "season": [2005, 2005], "pick": [1, 33], "position": ["QB", "QB"]})


def test_first_dropbacks_hand_case():
    # A: 10 relief dropbacks in week 1 (not a start), then starts of 40, 40, 40 -> uses 40 + 40 + 20
    rows = plays("A", "X", "g0", 2010, 1, 10, 9.0) + plays("O", "X", "g0", 2010, 1, 5, 0.0, 100)
    rows += plays("A", "X", "g1", 2010, 2, 40, 1.0) + plays("A", "X", "g2", 2010, 3, 40, 2.0) + plays("A", "X", "g3", 2010, 4, 40, 3.0)
    # B: 15 starter dropbacks only -> excluded; C: 50 total -> weight 50
    rows += plays("B", "Y", "h1", 2010, 2, 15, 1.0) + plays("C", "Z", "k1", 2010, 2, 50, 1.0)
    db = pl.DataFrame(rows)
    st = starts_df([("g0", 2010, 1, "X", "O"), ("g1", 2010, 2, "X", "A"), ("g2", 2010, 3, "X", "A"), ("g3", 2010, 4, "X", "A"),
                    ("h1", 2010, 2, "Y", "B"), ("k1", 2010, 2, "Z", "C")])
    draft = pl.concat([DRAFT, pl.DataFrame({"gsis_id": ["C", "O"], "season": [2005, 2005], "pick": [60, 90], "position": ["QB", "QB"]})])
    t, c = R.first_time_starters(db.with_columns(pl.col("epa").alias("ec")), st, draft, 2000, 2020)
    a = t.filter(pl.col("qb") == "A").row(0, named=True)
    assert a["n"] == 100 and a["y"] == pytest.approx((40 * 1 + 40 * 2 + 20 * 3) / 100)
    assert "B" not in t["qb"].to_list() and c["below_min_n"] == 2     # B (15 dropbacks) and the reliever-turned-starter O (5)
    assert t.filter(pl.col("qb") == "C")["w"][0] == 50 and c["below_horizon"] >= 1


def test_weighted_fit_hand_case():
    pick = np.array([1, 5, 20, 60, 120], float)
    y = 0.3 - 0.1 * np.log(pick)
    tb = pl.DataFrame(dict(lnpick=np.log(pick), t=np.zeros(5), y=y, w=np.array([100, 80, 60, 40, 20.0])))
    b = R.wls(tb, "D")
    assert b == pytest.approx([0.3, -0.1])
    e = R.sq_err(tb, R.fit_all(tb))
    assert e["D"].max() < 1e-20
    w = tb["w"].to_numpy()
    assert R.wmean(e["R"], w) == pytest.approx(R.wmean((y - R.wmean(y, w)) ** 2, w))
    # weights move the fit exactly as a hand weighted mean says
    assert R.wls(tb, "R")[0] == pytest.approx((w * y).sum() / w.sum())


def test_league_centering_removes_drift():
    rng = np.random.default_rng(1)
    rows = []
    for s, drift in zip([2000, 2001, 2002], [-0.1, 0.0, 0.2]):
        for i in range(300):
            rows.append(dict(qb="q", team="X", game_id=f"{s}", season=s, week=1, play_id=i, epa=drift + rng.normal()))
    c = R.center(pl.DataFrame(rows))
    assert all(abs(v) < 1e-12 for v in c.group_by("season").agg(pl.col("ec").mean())["ec"])


def test_team_level_has_no_lookahead():
    def build(extra):
        rows = plays("L", "X", "a", 2009, 1, 60, 0.5) + plays("L", "Y", "b", 2009, 1, 60, -0.5)
        rows += plays("Q", "X", "c", 2010, 2, 60, 0.1) + extra
        db = R.center(pl.DataFrame(rows))
        st = starts_df([("c", 2010, 2, "X", "Q"), ("a", 2009, 1, "X", "L"), ("b", 2009, 1, "Y", "L")])
        dr = pl.DataFrame({"gsis_id": ["Q", "L"], "season": [2005, 2001], "pick": [10, 3], "position": ["QB", "QB"]})
        return R.first_time_starters(db, st, dr, 2010, 2010)[0]
    base = build([])
    later = build(plays("Q", "X", "d", 2011, 3, 80, 5.0))     # a later game must change nothing
    assert base.row(0, named=True) == later.row(0, named=True)
    # level is the 2009 mean of team X only, and the starter's own 2010 plays are not in it
    lv = R.team_levels(R.center(pl.DataFrame(plays("L", "X", "a", 2009, 1, 60, 0.5) + plays("L", "Y", "b", 2009, 1, 60, -0.5))))
    assert lv.filter(pl.col("team") == "X")["level"][0] == pytest.approx(0.5 - 0.0)


# Planted effects: y = slope_d * ln(pick) + slope_t * t + noise (sd 0.12 at 100 dropbacks, larger for fewer). The sizes are large on
# purpose: they check that the machinery finds a signal, not how big a real one is. Smaller slopes lose power (see report).
def table(n, rng, slope_d=0.0, slope_t=0.0, season_span=10):
    pick = rng.integers(1, 200, n).astype(float)
    t = rng.normal(0, 0.1, n)
    w = rng.integers(40, 101, n).astype(float)
    y = slope_d * np.log(pick) + slope_t * t + rng.normal(0, 0.12, n) * np.sqrt(100 / w)
    return pl.DataFrame(dict(qb=[f"q{i}" for i in range(n)], lnpick=np.log(pick), t=t, y=y, w=w, season=rng.integers(2000, 2000 + season_span, n),
                             n=w.astype(int), ss=np.ones(n)))


def _run(n_runs, n, **kw):
    rng = np.random.default_rng(5)
    passed = {k: 0 for k in ["H1_D_beats_R", "H2_T_beats_R", "H3_DT_beats_T", "H4_DT_beats_D"]}
    any_pass = 0
    for _ in range(n_runs):
        fit, held = table(160, rng, **kw), table(n, rng, **kw)
        res = R.holm_family(held, R.fit_all(fit), draws=200, flips=2000)
        for k, v in res["tests"].items():
            passed[k] += bool(v.get("pass"))
        any_pass += any(v.get("pass") for v in res["tests"].values())
    return {k: v / n_runs for k, v in passed.items()}, any_pass / n_runs


def test_planted_draft_signal_found_team_not():
    rate, _ = _run(200, 60, slope_d=-0.25)
    assert rate["H1_D_beats_R"] >= 0.80 and rate["H2_T_beats_R"] <= 0.10


def test_planted_team_signal_found_draft_not():
    rate, _ = _run(200, 60, slope_t=4.0)
    assert rate["H2_T_beats_R"] >= 0.80 and rate["H1_D_beats_R"] <= 0.10


def test_both_planted_each_adds():
    rate, _ = _run(200, 60, slope_d=-0.25, slope_t=4.0)
    assert rate["H3_DT_beats_T"] >= 0.80 and rate["H4_DT_beats_D"] >= 0.80


def test_noise_not_found():
    _, any_pass = _run(200, 60)
    assert any_pass <= 0.10


def test_sign_flip_exact_hand_count_and_null_rate():
    # four quarterbacks, equal weights, d = [3, 2, 1, -1]: observed mean 1.25; 16 sign patterns; count those >= 1.25
    d, w = np.array([3.0, 2.0, 1.0, -1.0]), np.ones(4)
    vals = [sum(s * x for s, x in zip(signs, d)) / 4 for signs in __import__("itertools").product([1, -1], repeat=4)]
    assert R.sign_flip_p(d, w) == pytest.approx(sum(v >= 1.25 - 1e-12 for v in vals) / 16)
    rng = np.random.default_rng(3)
    hits = sum(R.sign_flip_p(rng.normal(size=40) * (1 + rng.exponential(size=40)), np.ones(40), flips=2000) <= 0.05 for _ in range(500))
    assert hits / 500 <= 0.08


def test_benched_quarterbacks_stay_in_with_smaller_weight():
    rows = plays("A", "X", "g1", 2010, 2, 100, 0.2) + plays("B", "Y", "h1", 2010, 2, 25, -0.4)
    db = pl.DataFrame(rows).with_columns(pl.col("epa").alias("ec"))
    st = starts_df([("g1", 2010, 2, "X", "A"), ("h1", 2010, 2, "Y", "B")])
    dr = pl.DataFrame({"gsis_id": ["A", "B"], "season": [2005, 2005], "pick": [5, 40], "position": ["QB", "QB"]})
    t, c = R.first_time_starters(db, st, dr, 2010, 2010)
    assert sorted(t["w"].to_list()) == [25.0, 100.0] and c["below_horizon"] == 1


def test_starter_fallback_and_disagreement():
    rows = plays("A", "X", "g1", 2010, 2, 30) + plays("B", "X", "g1", 2010, 2, 5, 0, 100) + plays("B", "X", "g2", 2010, 3, 30)
    db = pl.DataFrame(rows)
    sched = pl.DataFrame(dict(game_id=["g1", "g2"], season=[2010, 2010], week=[2, 3], game_type=["REG", "REG"], home_team=["X", "X"],
                              away_team=["Y", "Y"], home_qb_id=pl.Series([None, None], dtype=pl.Utf8), away_qb_id=pl.Series([None, None], dtype=pl.Utf8)))
    st, bad = R.starters(sched, db)
    assert bad == {2010: 1.0} and sorted(st.filter(pl.col("team") == "X")["qb"].to_list()) == ["A", "B"]
    sched2 = sched.with_columns(pl.Series("home_qb_id", ["B", "A"]), pl.Series("away_qb_id", ["Y1", "Y2"]))
    st2, bad2 = R.starters(sched2, db)
    assert bad2 == {} and R.first_dropback_disagreement(db, st2.filter(pl.col("team") == "X")).height == 2


def test_noise_ceiling_and_power_line():
    rng = np.random.default_rng(2)
    tb = table(120, rng, slope_d=-0.05)
    tb = tb.with_columns((pl.Series(rng.normal(1.0, 0.1, 120)) * pl.col("n")).alias("ss"))
    nc = R.noise_ceiling(tb)
    assert 0 < nc["noise_share"] and nc["sigma"] > 0
    sd = R.loso_pair_sd(tb)
    assert set(sd) == {"R-D", "R-T", "T-DT", "D-DT"} and all(v >= 0 for v in sd.values())
    assert R.min_detectable(0.02, tb["w"].to_numpy()) == pytest.approx(3.083 * 0.02 / (tb["w"].sum() ** 2 / (tb["w"] ** 2).sum()) ** 0.5, rel=2e-3)


def test_not_evaluable_below_minimum():
    rng = np.random.default_rng(1)
    res = R.holm_family(table(25, rng), R.fit_all(table(80, rng)), draws=100, flips=500)
    assert res["verdict"].startswith("not evaluable")

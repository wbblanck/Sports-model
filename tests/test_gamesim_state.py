"""Known-answer tests for the game-state test (docs/gamesim_state_preregistration.md, Amendment 1). Synthetic data only."""
import inspect
import json

import numpy as np
import polars as pl
import pytest
from scipy.stats import norm

pytest.importorskip("nflbet.gamesim.rules")      # the late-game rules live on the simulator branch, not on main
from nflbet.gamesim import state as S  # noqa: E402

COLS = dict(season=2022, week=3, season_type="REG", home_team="AAA", away_team="BBB", down=1, ydstogo=10, yardline_100=75.0,
            total_home_score=0, total_away_score=0, timeout=0, timeout_team=None, out_of_bounds=0, incomplete_pass=0,
            touchdown=0, penalty=0, desc="x", result=3, spread_line=2.5, home_wp=0.5, vegas_home_wp=0.5,
            posteam_timeouts_remaining=3, defteam_timeouts_remaining=3, half_seconds_remaining=0.0)


def row(pid, qtr, gsr, pt="run", po="AAA", **kw):
    r = dict(COLS, game_id="g1", play_id=pid, qtr=qtr, game_seconds_remaining=float(gsr), play_type=pt, posteam=po,
             defteam="BBB" if po == "AAA" else "AAA")
    r.update(kw)
    return r


def mini():
    sc = dict(total_home_score=14, total_away_score=17)
    rows = [row(1, 1, 3600, "kickoff", po="BBB", down=None),                       # BBB receives the opening kickoff
            row(9, 2, 2705, "pass", down=None),                                     # no down: skipped
            row(10, 2, 2695),                                                       # mark 2700
            row(15, 2, 2000, "no_play", timeout=1, timeout_team="AAA"),            # first-half timeout (AAA)
            row(20, 3, 1790, down=2, yardline_100=40.0),                            # mark 1800 (second half, AAA used 0 here)
            row(30, 4, 880), row(31, 4, 850), row(32, 4, 700),                      # mark 900 at play 30
            row(40, 4, 590),                                                        # mark 600
            row(45, 4, 400, "no_play", timeout=1, timeout_team="BBB", **sc),        # BBB timeout
            row(50, 4, 290, **sc),                                                  # mark 300: BBB has 2 timeouts left
            row(52, 4, 270, "qb_spike", **sc),                                      # real spike
            row(55, 4, 200, "run", **sc),                                           # clock keeps running
            row(60, 4, 170, "pass", **sc),                                          # mark 180: previous row is a run -> rc True
            row(66, 4, 140, "no_play", timeout=1, timeout_team="AAA", **sc),        # AAA trails 14-17: timeout by trailing team
            row(70, 4, 100, "pass", incomplete_pass=1, **sc),                       # mark 120: prev row (66) is a timeout -> rc False
            row(75, 4, 60, "qb_kneel", po="BBB", **sc),
            row(76, 4, 55, "kickoff", po="AAA", down=None, desc="Kicks onside", **sc),
            row(77, 4, 50, "no_play", po="AAA", timeout=1, timeout_team="BBB", **sc)]
    return pl.DataFrame(rows, infer_schema_length=None)


def test_extraction_hand_case():
    s = S.states(mini()).sort("mark")
    assert s["mark"].to_list() == [120, 180, 300, 600, 900, 1800, 2700]
    r = {m: s.filter(pl.col("mark") == m).row(0, named=True) for m in s["mark"]}
    assert r[2700]["play_id"] == 10 and r[1800]["play_id"] == 20 and r[900]["play_id"] == 30 and r[600]["play_id"] == 40
    assert r[300]["play_id"] == 50 and r[180]["play_id"] == 60 and r[120]["play_id"] == 70
    assert r[2700]["half2"] is False and r[1800]["half2"] is True
    assert r[1800]["recv1"] == 1                                    # BBB (away) received the opening kickoff
    assert (r[300]["tos_h"], r[300]["tos_a"]) == (3, 2)             # BBB used one at play 45 (posteam AAA = home)
    assert (r[1800]["tos_h"], r[1800]["tos_a"]) == (3, 3)           # the first-half timeout does not carry over
    assert (r[180]["tos_h"], r[180]["tos_a"]) == (3, 2)
    assert (r[120]["tos_h"], r[120]["tos_a"]) == (2, 2)             # AAA took one at play 66
    assert r[180]["rc"] is True and r[120]["rc"] is False
    assert (r[300]["sc_h"], r[300]["sc_a"]) == (14, 17) and r[1800]["yl"] == 40.0 and r[1800]["down"] == 2
    assert r[300]["pos"] == 0


def test_window_drops_far_rows():
    p = mini().filter(pl.col("play_id") != 40)                       # mark 600: the first row <= 600 is play 45 (400) -> outside window
    s = S.states(p)
    assert 600 not in s["mark"].to_list()


def test_real_behavior_counts():
    p = mini()
    b = S.real_behavior(p, S.states(p)).sort("mark")
    r = {m: b.filter(pl.col("mark") == m).row(0, named=True) for m in b["mark"]}
    assert (r[300]["r_spike"], r[300]["r_kneel"], r[300]["r_ons"], r[300]["r_toA"], r[300]["r_toB"]) == (1, 1, 1, 1, 1)
    assert (r[120]["r_spike"], r[120]["r_kneel"], r[120]["r_ons"], r[120]["r_toA"], r[120]["r_toB"]) == (0, 1, 1, 0, 1)


def test_scoring_hand_values():
    assert np.isclose(S.log_loss(0.8, 1.0), -np.log(0.8)) and np.isclose(S.log_loss(0.8, 0.0), -np.log(0.2))
    assert np.isclose(S.log_loss(0.5, 0.5), np.log(2))                              # tie scored 0.5
    assert np.isclose(S.log_loss(0.0, 1.0), -np.log(S.EPS))                         # clipped
    assert np.isclose(S.brier(0.7, 1.0), 0.09)
    assert list(S.win_outcome([7, 0, -3])) == [1.0, 0.5, 0.0]
    c = S.cover_outcome([7, 3, -3], [3.5, 3.0, -2.5])
    assert c[0] == 1.0 and np.isnan(c[1]) and c[2] == 0.0
    h = np.array([[10, 10, 3, 7]]); a = np.array([[3, 10, 10, 7]])                  # margins +7, 0, -7, 0
    pw, pc = S.sim_probs(h, a, np.array([3.0]))
    assert np.isclose(pw[0], (1 + 0.5 * 2 + 0.5) / 5)
    assert np.isclose(pc[0], (1 + 0.5) / (1 + 3 + 1))                               # one run above 3, three below


def test_fit_recovers_brownian_probability():
    rng = np.random.default_rng(3)
    n = 60000
    sec = rng.uniform(60, 3500, n)
    d = rng.integers(-21, 22, n)
    spread = rng.choice([-7.0, -3.0, 0.0, 3.0, 7.0], n)
    sigma = 13.5
    tau = (sec + 30) / 3600
    p_true = norm.cdf((d + spread * tau) / (sigma * np.sqrt(tau)))
    y = (rng.random(n) < p_true).astype(float)
    s = pl.DataFrame(dict(sec=sec, sc_h=d.astype(float), sc_a=np.zeros(n), spread_line=spread, pos=np.zeros(n, int), yl=np.full(n, 50.0)))
    b = S.fit_logit(S.feats_win(s), y)
    assert np.mean(np.abs(S.predict(S.feats_win(s), b) - p_true)) < 0.03
    # noise-only outcome: the fitted state signal collapses to 0.5
    y0 = (rng.random(n) < 0.5).astype(float)
    p0 = S.predict(S.feats_win(s), S.fit_logit(S.feats_win(s), y0))
    assert np.abs(p0 - 0.5).mean() < 0.02


def test_planted_signal_found_and_noise_not():
    rng = np.random.default_rng(5)
    clusters = np.repeat(np.arange(200), 3)
    p = rng.uniform(0.05, 0.95, 600)
    y = (rng.random(600) < p).astype(float)
    good, bad = S.log_loss(p, y), S.log_loss(0.5 + 0.4 * (p - 0.5), y)
    r = S.paired(good - bad, clusters, reps=1000)
    assert r["hi"] < 0 and r["p"] < 0.01
    rej = 0
    for k in range(120):
        y = (rng.random(600) < p).astype(float)
        a = S.log_loss(np.clip(p + rng.normal(0, 0.05, 600), 0.02, 0.98), y)
        b = S.log_loss(np.clip(p + rng.normal(0, 0.05, 600), 0.02, 0.98), y)
        rej += S.paired(a - b, clusters, reps=300, seed=k)["p"] < 0.05
    assert rej / 120 < 0.12
    assert S.holm({"a": 0.001, "b": 0.02, "c": 0.04, "d": 0.5}) == {"a": True, "b": False, "c": False, "d": False}


def test_mde_formula():
    assert np.isclose(S.mde(0.001), (2.58 + 0.84) * 0.001)


# ---------------------------------------------------------------- engine hand cases (need the `start` patch on the simulator branch)
eng = pytest.importorskip("nflbet.gamesim.engine")
RU = pytest.importorskip("nflbet.gamesim.rules")
pytestmark_engine = pytest.mark.skipif("start" not in inspect.signature(eng.simulate).parameters, reason="engine lacks the start switch (scripts/gamesim_state_start.patch)")


@pytest.fixture(scope="module")
def world():
    from nflbet import config
    from nflbet.gamesim import fix as FX
    BT = config.ROOT / "data" / "backtests"
    N = 3000
    tb = eng.Tables(json.loads((BT / "gamesim_league.json").read_text()))
    ext = RU.Ext(json.loads((BT / "gamesim_rules_2025_26_fix.json").read_text()), fix=None)
    return N, tb, ext


def _st(N, sh, sa, sec, pos, yl, down, togo, half2=True, tos=(3, 3), rc=False):
    f = lambda v: np.full(N, v)  # noqa: E731
    return dict(score=np.c_[f(sh), f(sa)].astype(float), sec=f(float(sec)), pos=f(pos), recv1=f(0), half2=f(half2), yl=f(float(yl)),
                down=f(down), togo=f(float(togo)), tos=np.c_[f(tos[0]), f(tos[1])].astype(int), rc=f(rc))


def _run(world, start=None, ext=None, stats=None, seed=1):
    N, tb, _ = world
    z = {f: np.zeros((N, 2)) for f in eng.FACTORS}
    return eng.simulate(tb, z, z, ([np.array([75.0])], np.zeros(N, int)), np.full(N, 0.94), np.full(N, 2025), 0.0, seed=seed, ext=ext, start=start, stats=stats)


@pytestmark_engine
def test_engine_start_cases(world):
    N, tb, ext = world
    h, a = _run(world, _st(N, 20, 17, 1, 1, 75, 1, 10))
    assert np.mean(h - a == 3) > 0.98                                        # one second left: lead holds unless one snap scores
    h, a = _run(world, _st(N, 27, 20, 110, 0, 75, 1, 10, tos=(3, 3)))      # old rule: kneel inside 2:00
    assert np.all(h - a == 7)
    h, a = _run(world, _st(N, 27, 20, 110, 0, 75, 1, 10, tos=(3, 0)), ext)  # rule-based kneel, no defensive timeouts
    assert np.all(h - a == 7)
    s = {}
    h, a = _run(world, _st(N, 27, 20, 110, 0, 75, 1, 10, tos=(3, 3)), ext, s)   # 3 defensive timeouts: play on
    assert np.mean(h - a == 7) < 1.0 and s["ext"]["kneel"] < 3.0


@pytestmark_engine
def test_engine_start_none_identical_and_rc(world):
    N, tb, ext = world
    z = {f: np.zeros((N, 2)) for f in eng.FACTORS}
    h1, a1 = _run(world, None, None, seed=5)
    h2, a2 = eng.simulate(tb, z, z, ([np.array([75.0])], np.zeros(N, int)), np.full(N, 0.94), np.full(N, 2025), 0.0, seed=5)
    assert np.array_equal(h1, h2) and np.array_equal(a1, a2)
    sp = {}
    for flag in (False, True):
        s = {}
        _run(world, _st(N, 17, 20, 35, 0, 40, 2, 10, tos=(0, 3), rc=flag), ext, s)
        sp[flag] = s["ext"]["spike"]
    assert sp[True] > sp[False]
    s = {}
    _run(world, _st(N, 17, 20, 120, 0, 40, 1, 10), ext, s)
    assert "toA" in s["ext"] and "toB" in s["ext"]


def test_timeout_tieout_conventions():
    s = pl.DataFrame(dict(pos=[0, 0, 0, 0], tos_h=[3, 3, 3, 1], tos_a=[3, 3, 3, 3], posteam_timeouts_remaining=[3.0, 2.0, 3.0, 3.0],
                          defteam_timeouts_remaining=[3.0, 3.0, 2.0, 3.0], nto=[0, 1, 1, 0], nto_team=[None, "AAA", "BBB", None], posteam=["AAA"] * 4))
    r = S.timeout_tieout(s)
    # row 1 agrees as is; rows 2 and 3 agree only when the next-row timeout is added back to the column; row 4 agrees with neither
    assert (r["agree_as_is"], r["agree_with_next_row_timeout_added"], r["neither"]) == (1, 2, 1)

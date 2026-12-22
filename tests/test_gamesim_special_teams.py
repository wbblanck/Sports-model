import json

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import engine as E, rules as RU, special_teams as ST

BT = config.ROOT / "data" / "backtests"


# ---------------------------------------------------------------- outcome definitions (hand cases)
def _pbp(rows):
    base = dict(season=2022, week=2, game_id="g1", play_id=0, season_type="REG", play_type=None, posteam=None, defteam=None, down=None,
                yardline_100=None, kick_distance=None, field_goal_result=None, kicker_player_id=None, punter_player_id=None, touchback=0,
                return_yards=0, return_touchdown=0)
    return pl.DataFrame([{**base, **r, "play_id": i} for i, r in enumerate(rows)], schema_overrides={"kick_distance": pl.Float64})


def test_event_definitions_hand_cases():
    p = _pbp([
        dict(play_type="punt", posteam="A", defteam="B", yardline_100=70, kick_distance=40, return_yards=0, punter_player_id="p1"),   # lands at 30 -> receiver 70
        dict(play_type="punt", posteam="A", defteam="B", yardline_100=60, kick_distance=45, touchback=1, punter_player_id="p1"),     # touchback -> 80
        dict(play_type="punt", posteam="A", defteam="B", yardline_100=70, kick_distance=40, return_yards=10, punter_player_id="p1"),  # returned 10 -> 100-(30+10)=60
        dict(play_type="punt", posteam="A", defteam="B", yardline_100=70, kick_distance=40, return_touchdown=1, punter_player_id="p1"),  # excluded
        dict(play_type="field_goal", posteam="A", defteam="B", yardline_100=20, kick_distance=38.0, field_goal_result="made", kicker_player_id="k1"),
        dict(play_type="field_goal", posteam="B", defteam="A", yardline_100=30, kick_distance=48.0, field_goal_result="missed", kicker_player_id="k2"),
        dict(play_type="kickoff", posteam="B", defteam="A"),
        dict(play_type="run", posteam="B", defteam="A", down=1, yardline_100=72),
    ])
    ev = ST.events(p)
    assert sorted(ev["PUNT"]["x"].to_list()) == [60.0, 70.0, 80.0]
    assert ev["FG"].sort("dist")["x"].to_list() == [1.0, 0.0] and ev["FG"].sort("dist")["own"].to_list() == ["A", "B"]
    ko = ev["KO"]
    assert ko.height == 1 and ko["x"][0] == 72.0 and ko["own"][0] == "B" and ko["opp"][0] == "A"


# ---------------------------------------------------------------- estimators (hand calculation)
def test_estimator_hand_cases():
    c = {"nbar": 2.0, "vbar": 0.2}
    # yards: two games, h = 1 -> weights 0.5, 1; hist (n, s, v)
    hist = [(2, 4.0, 0.0), (1, -1.0, 0.0)]
    got = ST.estimate(hist, "PUNT", 1.0, 4.0, 0.3, c)
    assert abs(got - ((0.5 * 4 + 1 * -1 + 8 * 0.3) / (0.5 * 2 + 1 * 1 + 8))) < 1e-12
    assert ST.estimate([], "PUNT", 1.0, 4.0, 0.3, c) == 0.3
    # FG: shrunk one-step logit estimate
    histf = [(2, 0.5, 0.4), (1, -0.2, 0.2)]
    kn = 4.0 * 2.0 * 0.2
    assert abs(ST.estimate(histf, "FG", 1.0, 4.0, 0.1, c) - ((0.5 * 0.5 + -0.2 + kn * 0.1) / (0.5 * 0.4 + 0.2 + kn))) < 1e-12
    assert abs(ST.estimate([], "FG", 8.0, 8.0, 0.25, c) - 0.25) < 1e-12


# ---------------------------------------------------------------- planted signal and noise (synthetic league)
def _league(true_punt=None, seed=3, seasons=(2016, 2017, 2018, 2019), weeks=17, teams=32):
    rng = np.random.default_rng(seed)
    tn = [f"T{i:02d}" for i in range(teams)]
    shift = {t: (0.0 if true_punt is None else float(rng.normal(0, true_punt))) for t in tn}
    gm, ev = [], []
    gid = 0
    for s in seasons:
        for w in range(1, weeks + 1):
            order = rng.permutation(teams)
            for a, b in zip(order[::2], order[1::2]):
                gid += 1
                gm += [dict(season=s, week=w, game_id=f"g{gid}", team=tn[a], opp=tn[b]), dict(season=s, week=w, game_id=f"g{gid}", team=tn[b], opp=tn[a])]
                for own, opp in ((tn[a], tn[b]), (tn[b], tn[a])):
                    for _ in range(4):
                        ev.append(dict(season=s, week=w, game_id=f"g{gid}", own=own, opp=opp, x=float(rng.normal(70 + shift[own], 10)),
                                       bucket=2, pid=None))
    return pl.DataFrame(gm), pl.DataFrame(ev), shift


def test_planted_punter_effect_is_recovered_and_noise_is_not():
    games, ev, shift = _league(true_punt=3.0)
    ev = ST.with_expectation(ev, "PUNT")
    const = ST.constants(ev, "PUNT", games)
    f = ST.factors(games, ev, "PUNT", 32.0, 4.0, 1.0, const)         # long memory: a team's number is stable
    last = f.filter(pl.col("season") == 2019, pl.col("week") == 17).sort("team")
    est = last["own"].to_numpy()
    tru = np.array([shift[t] for t in last["team"].to_list()])
    assert np.corrcoef(est, tru)[0, 1] > 0.8
    new, base = ST.event_loss(ev, "PUNT", f), ST.event_loss(ev, "PUNT", None)
    r = ST.pct_change(ev, new, base, [2018, 2019], weeks=(2, 18))
    assert r["pct"] < -1.0 and r["interval"][1] < 0
    games0, ev0, _ = _league(true_punt=None, seed=4)
    ev0 = ST.with_expectation(ev0, "PUNT")
    f0 = ST.factors(games0, ev0, "PUNT", 8.0, 8.0, 0.7, ST.constants(ev0, "PUNT", games0))
    r0 = ST.pct_change(ev0, ST.event_loss(ev0, "PUNT", f0), ST.event_loss(ev0, "PUNT", None), [2018, 2019])
    assert r0["interval"][0] <= 0.0 <= r0["interval"][1] or r0["pct"] > -0.5


def test_planted_kicker_effect_in_fg_estimator():
    rng = np.random.default_rng(8)
    tn = [f"T{i:02d}" for i in range(32)]
    true = {t: float(rng.normal(0, 0.6)) for t in tn}
    gm, ev, gid = [], [], 0
    for s in range(2016, 2020):
        for w in range(1, 18):
            order = rng.permutation(32)
            for a, b in zip(order[::2], order[1::2]):
                gid += 1
                gm += [dict(season=s, week=w, game_id=f"g{gid}", team=tn[a], opp=tn[b]), dict(season=s, week=w, game_id=f"g{gid}", team=tn[b], opp=tn[a])]
                for own, opp in ((tn[a], tn[b]), (tn[b], tn[a])):
                    for _ in range(int(rng.integers(1, 4))):
                        d = float(rng.integers(20, 55))
                        q = 1 / (1 + np.exp(-(3.0 - 0.07 * d + true[own])))
                        ev.append(dict(season=s, week=w, game_id=f"g{gid}", own=own, opp=opp, x=float(rng.random() < q), dist=d, pid=None))
    games, ev = pl.DataFrame(gm), pl.DataFrame(ev)
    ev = ST.with_expectation(ev, "FG")
    f = ST.factors(games, ev, "FG", 32.0, 4.0, 1.0, ST.constants(ev, "FG", games))
    last = f.filter(pl.col("season") == 2019, pl.col("week") == 17).sort("team")
    assert np.corrcoef(last["own"].to_numpy(), [true[t] for t in last["team"].to_list()])[0, 1] > 0.6
    r = ST.pct_change(ev, ST.event_loss(ev, "FG", f), ST.event_loss(ev, "FG", None), [2018, 2019])
    assert r["pct"] < 0
    # zero numbers give the baseline loss exactly
    z = f.with_columns(pl.lit(0.0).alias("own"), pl.lit(0.0).alias("opp_role"))
    assert np.allclose(ST.event_loss(ev, "FG", z), ST.event_loss(ev, "FG", None))


# ---------------------------------------------------------------- engine hook
def _sim(st=None, N=20000, seed=5, fg_flat=None):
    tb = E.Tables(json.loads((BT / "gamesim_league_2025_26_full.json").read_text()))
    if fg_flat is not None:
        tb.fg = np.full_like(tb.fg, fg_flat)
    rules = json.loads((BT / "gamesim_rules_2025_26_fix.json").read_text())
    z = {f: np.zeros((N, 2)) for f in E.FACTORS}
    stats = {}
    pool = np.array([20.0, 25, 30, 35, 40, 45, 50, 55, 60])
    h, a = E.simulate(tb, z, z, ([pool], np.zeros(N, int)), np.full(N, 0.94), np.full(N, 2025), 0.0, seed=seed, stats=stats,
                      ext=RU.Ext(rules), stm=st)
    return h, a, stats["dg"]


def _stv(N, **kw):
    out = {k: np.zeros((N, 2)) for k in ST.ALL_NUMS}
    for k, v in kw.items():
        out[k] = np.full((N, 2), v)
    return out


def test_zero_special_teams_numbers_are_bit_identical():
    h0, a0, _ = _sim(None, N=5000)
    h1, a1, _ = _sim(_stv(5000), N=5000)
    assert np.array_equal(h0, h1) and np.array_equal(a0, a1)


def test_hook_moves_only_what_it_should():
    N = 20000
    _, _, s0 = _sim(_stv(N), N=N, fg_flat=0.5)
    _, _, s1 = _sim(_stv(N, fg_k=1.0), N=N, fg_flat=0.5)
    rate0 = s0["fg_good"] / (s0["fg_good"] + s0["fg_miss"])
    rate1 = s1["fg_good"] / (s1["fg_good"] + s1["fg_miss"])
    assert abs(rate0 - 0.5) < 0.02 and abs(rate1 - 1 / (1 + np.exp(-1.0))) < 0.02
    _, _, p1 = _sim(_stv(N, pt_k=-3.0, pt_r=-3.0), N=N)
    _, _, p0 = _sim(_stv(N), N=N)
    d = p1["start_punt_y"] / p1["start_punt_n"] - p0["start_punt_y"] / p0["start_punt_n"]
    assert -6.2 < d < -4.5, d      # a shift of -6 on each punt, less the floor at yard 1 and game paths that differ between runs
    _, _, k1 = _sim(_stv(N, ko_r=-2.0, ko_k=-2.0), N=N)
    d = k1["start_ko_y"] / k1["start_ko_n"] - p0["start_ko_y"] / p0["start_ko_n"]
    assert -4.3 < d < -3.7, d


# ---------------------------------------------------------------- Part B statistics (planted)
def test_slope_and_mae_planted_effect_and_noise():
    rng = np.random.default_rng(2)
    n = 1020
    cl = np.repeat(np.arange(68), n // 68)[:n]
    base = rng.normal(0, 6, n)
    D = rng.normal(0, 0.4, n)
    actual = base + D + rng.normal(0, 13, n)                 # the world contains the effect with b = 1
    r = ST.slope(actual, base, base + D, cl, reps=1000)
    assert 0.0 < r["b"] and r["interval"][0] < r["b"] < r["interval"][1] and r["interval"][1] > 0.5
    actual0 = base + rng.normal(0, 13, n)                    # no effect: b near 0, interval holds 0
    r0 = ST.slope(actual0, base, base + D, cl, reps=1000)
    assert r0["interval"][0] < 0.0 < r0["interval"][1] and r0["p_one_sided"] > 0.05
    # identical fair margins: MAE difference is exactly 0
    m = ST.mae_difference(actual, base, base, cl, reps=500)
    assert m["diff"] == 0.0
    # a new fair margin equal to the actual margin is better by exactly the base error
    m2 = ST.mae_difference(actual, base, actual, cl, reps=500)
    assert abs(m2["diff"] + np.abs(base - actual).mean()) < 1e-9 and m2["interval"][1] < 0

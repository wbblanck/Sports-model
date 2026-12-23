"""Known answers for docs/gamesim_five_piece_preregistration.md, written before any real game was scored. Synthetic data only."""
import json

import numpy as np
import polars as pl
import pytest

from nflbet import config
from nflbet.gamesim import engine as E, fix as FX, opp_adjust as OA, package as PK, package_score as PS, rules as RU, run as R, teams as TM, wintotal as WT
from test_wintotal import LG, syn_league

BT = config.ROOT / "data" / "backtests"
_j = lambda n: json.loads((BT / n).read_text())  # noqa: E731
TB = E.Tables(_j("gamesim_league_2025_26_full.json"))
NUM = ["o" + f for f in TM.FACT] + ["d" + f for f in TM.FACT]


@pytest.fixture(scope="module")
def league():
    return syn_league(3, seasons=range(2015, 2018))


def ext(late=1.0):
    return RU.Ext(_j("gamesim_rules_2025_26_fix.json"), fix=FX.Fix(_j("gamesim_fix_2025_26.json"), far=True, pshift=False, fumble=False), to_late=late)


# ---- 1. off = step C
def world(gs):
    g = gs.filter(pl.col("season") == 2017, pl.col("week") <= 2).sort("game_id", "team")
    games = g.group_by("season", "week", "game_id", maintain_order=True).agg(pl.col("team").first().alias("home_team"), pl.col("team").last().alias("away_team")) \
        .with_columns(pl.lit(False).alias("neutral"))
    kicks = pl.DataFrame({"season": [2016] * 200, "week": [3] * 200, "y": [70.0, 75.0] * 100})
    xps = pl.DataFrame({"season": [2016] * 200, "week": [3] * 200, "good": [True] * 190 + [False] * 10})
    team = pl.concat([games.select("game_id", pl.col(c).alias("team")) for c in ("home_team", "away_team")])
    punt = team.with_columns(pl.lit(4.0).alias("pt_k"), *[pl.lit(0.0).alias(c) for c in ("fg_k", "fg_d", "pt_r", "ko_r", "ko_k")])
    pace = team.with_columns(pl.lit(0.1).alias("otempo"), pl.lit(0.0).alias("dtempo"))
    return games, kicks, xps, punt, pace


def test_all_off_is_step_c_and_each_piece_changes_something(league):
    gs, zv, _ = league
    games, kicks, xps, punt, pace = world(gs)
    coefs = {k: {"coef": [0.5, 0.0, 0.05]} for k in WT.KEYS}
    inp = {"factors": {(o, w): PK.team_factors(gs, LG, zv, o, w, coefs) for o in (False, True) for w in (False, True)},
           "pace": pace, "punt": punt, "kicks": kicks, "xps": xps}
    ref, m0 = R.simulate_games(games, TM.factors(gs, LG, 8.0, 8.0, 0.7), TB, kicks, xps, _j("gamesim_constants.json")["hfa"], sims=60, seed=101, ext=ext())
    _, off = PK.simulate(games, inp, on=(), sims=60)
    assert np.array_equal(m0, off)
    for piece in PK.PIECES:
        _, m = PK.simulate(games, inp, on=(piece,), sims=60, late=2.5)
        assert not np.array_equal(m0, m), piece
    with pytest.raises(ValueError):
        PK.simulate(games, inp, on=("weather",), sims=5)


# ---- 2. opponent adjustment and win totals joined
def close(a, b, tol):
    for c in NUM:
        np.testing.assert_allclose(a[c].to_numpy(), b[c].to_numpy(), atol=tol, err_msg=c)


def test_joined_pieces_reduce_to_each_piece_alone(league):
    gs, zv, _ = league
    lam = PK.lambdas()
    carry = {k: {"coef": [0.7, 0.0, 0.0]} for k in WT.KEYS}
    close(PK.team_factors(gs, LG, zv, True, True, carry), OA.factors_adj(gs, LG, 8.0, 8.0, 0.7, lam, "joint"), 1e-12)
    coefs = {k: {"coef": [0.4, 0.0, 0.03]} for k in WT.KEYS}
    close(PK.team_factors(gs, LG, zv, True, True, coefs, lam=0.0), PK.team_factors(gs, LG, zv, False, True, coefs), 1e-6)
    both, opp = PK.team_factors(gs, LG, zv, True, True, coefs), PK.team_factors(gs, LG, zv, True, False)
    first = (both["season"] == 2015).to_numpy()
    d = np.abs(both["ocomp"].to_numpy() - opp["ocomp"].to_numpy())
    assert d[first].max() == 0 and d[~first].max() > 0.01                      # the history season is untouched, later ones move


def test_alpha_is_dropped_and_the_rest_is_as_fitted():
    b = _j("wintotal_explore.json")["coefficients"]["B"]
    c = PK.win_total_coefs()
    assert set(c) == set(WT.KEYS)
    for k in c:
        assert c[k]["coef"] == [b[k]["coef"][0], 0.0, b[k]["coef"][2]]


# ---- 3. no look-ahead
def test_later_results_change_no_earlier_input(league):
    gs, zv, _ = league
    late = (pl.col("season") == 2017) & (pl.col("week") >= 9)
    gs2 = gs.with_columns(pl.when(late).then(pl.col("comp_y") * 3).otherwise(pl.col("comp_y")).alias("comp_y"),
                          pl.when(late).then(pl.col("sack") + 5).otherwise(pl.col("sack")).alias("sack"))
    a, b = PK.team_factors(gs, LG, zv, True, True), PK.team_factors(gs2, LG, zv, True, True)
    upto = ((a["season"] < 2017) | (a["week"] <= 9)).to_numpy()
    for c in NUM:
        assert np.array_equal(a[c].to_numpy()[upto], b[c].to_numpy()[upto]), c
    assert not np.array_equal(a["osack"].to_numpy(), b["osack"].to_numpy())


def _punts(seed=0, extra=0.0):
    rng = np.random.default_rng(seed)
    rows, i = [], 0
    for s in (2006, 2007):
        for w in range(1, 11):
            for h, a in (("AAA", "BBB"), ("CCC", "DDD")):
                for k in range(12):
                    i += 1
                    po, de = (h, a) if k % 2 else (a, h)
                    bump = extra if (s == 2007 and w >= 6) else 0.0
                    rows.append({"season": s, "week": w, "game_id": f"{s}_{w}_{h}", "play_id": float(i), "season_type": "REG", "home_team": h, "away_team": a,
                                 "posteam": po, "defteam": de, "play_type": "punt", "yardline_100": float(rng.integers(50, 95)), "down": 4.0,
                                 "kick_distance": float(np.round(rng.normal(44 + (6 if po == "AAA" else 0) + bump, 5))), "return_yards": 5.0,
                                 "return_touchdown": 0.0, "touchback": 0.0, "punter_player_id": po, "field_goal_result": None, "kicker_player_id": None})
    return pl.DataFrame(rows, infer_schema_length=None)


def test_punt_numbers_planted_team_and_no_look_ahead():
    a, b = PK.punt_numbers(_punts(), 6.0), PK.punt_numbers(_punts(extra=20.0), 6.0)
    last = a.filter(pl.col("game_id") == "2007_10_AAA")
    assert last.filter(pl.col("team") == "AAA")["pt_k"][0] > 1.5 > last.filter(pl.col("team") == "BBB")["pt_k"][0]
    assert a.select(pl.max_horizontal(pl.col("fg_k", "fg_d", "ko_r", "ko_k").abs().max())).item() == 0
    ids = [f"2007_{w}_{t}" for w in range(1, 7) for t in ("AAA", "CCC")]
    f = lambda d: d.filter(pl.col("game_id").is_in(ids)).sort("game_id", "team")["pt_k"].to_numpy()  # noqa: E731
    assert np.array_equal(f(a), f(b))
    assert a["pt_k"].abs().max() < 10


# ---- 4. timeout repair
def _late(mult, N=20000, seed=5):
    z = {f: np.zeros((N, 2)) for f in E.FACTORS}
    start = dict(score=np.tile([20.0, 17.0], (N, 1)), sec=np.full(N, 170.0), pos=np.ones(N, int), recv1=np.zeros(N, int), half2=np.ones(N, bool),
                 yl=np.full(N, 60.0), down=np.ones(N, int), togo=np.full(N, 10.0), tos=np.full((N, 2), 3), rc=np.zeros(N, bool))
    st = {}
    h, a = E.simulate(TB, z, z, ([np.full(200, 72.0)], np.zeros(N, int)), np.full(N, 0.94), np.full(N, 2022), 0.0, seed=seed, ext=ext(mult), stats=st, start=start)
    return h, a, st["ext"]


def test_timeout_multiplier_one_changes_nothing_and_more_calls_more():
    h1, a1, _ = _late(1.0)
    rules = _j("gamesim_rules_2025_26_fix.json")
    assert RU.Ext(rules).to_late == 1.0
    h2, a2, e1 = _late(1.0)
    assert np.array_equal(h1, h2) and np.array_equal(a1, a2)
    e2 = _late(2.0)[2]
    assert e2["toA"] + e2["toB"] > e1["toA"] + e1["toB"] + 0.1
    assert e2["tos_min"] >= 0


def test_every_timeout_used_is_counted_once():
    """A timeout used after a kneel-down is a timeout: toA + toB + toK, not toA + toB. Leading offense, 60 s left, defense has 2 left."""
    N = 4000
    z = {f: np.zeros((N, 2)) for f in E.FACTORS}
    start = dict(score=np.tile([20.0, 17.0], (N, 1)), sec=np.full(N, 60.0), pos=np.zeros(N, int), recv1=np.zeros(N, int), half2=np.ones(N, bool),
                 yl=np.full(N, 40.0), down=np.ones(N, int), togo=np.full(N, 10.0), tos=np.tile([0, 2], (N, 1)), rc=np.zeros(N, bool))
    st = {}
    E.simulate(TB, z, z, ([np.full(200, 72.0)], np.zeros(N, int)), np.full(N, 0.94), np.full(N, 2022), 0.0, seed=1, ext=ext(), stats=st, start=start)
    e = st["ext"]
    # 60 s, 1st down, two timeouts: 40*(3-2)+3*2 = 46 < 60, so a snap comes first; from 2nd down the kneel rule can hold and each kneel draws a timeout
    assert e.get("toK", 0.0) > 0
    assert e["toA"] + e["toB"] + e["toK"] <= 2.0 + 1e-9


def test_planted_timeout_shortage_is_recovered(monkeypatch):
    import sys
    sys.path.insert(0, str(config.ROOT / "scripts"))
    import gamesim_timeout_fit as TF
    true = 1.6
    f = lambda data, m, sims=0: {"timeouts": 0.4 + 0.9 * m}  # noqa: E731
    monkeypatch.setattr(TF, "simulate", f)
    monkeypatch.setattr(TF, "real", lambda data: {"timeouts": f(None, true)["timeouts"]})
    m, path = TF.fit(None)
    assert len(path) == 4 and abs(m - true) < 0.05


# ---- 5. scoring
def _games(seed, gain=0.0, n=15, weeks=17, seasons=5):
    rng = np.random.default_rng(seed)
    N = n * weeks * seasons
    season, week = np.repeat(np.arange(seasons), n * weeks), np.tile(np.repeat(np.arange(weeks), n), seasons)
    true = rng.normal(0, 6, N)
    y = true + rng.normal(0, 12, N)
    noise = rng.normal(0, 3, N)
    alt = noise * (1 - gain) if gain else rng.normal(0, 3, N)
    return season, season * 100 + week, y, true + noise, true + alt


def test_planted_improvement_found_and_noise_at_the_stated_rate():
    s, cl, y, b, p = _games(0, gain=1.0, n=60)
    r = PS.cluster_t(np.abs(p - y) - np.abs(b - y), cl)
    assert r["mean"] < 0 and r["p"] < 0.025 and r["clusters"] == 85
    ps = []
    for i in range(1500):
        s, cl, y, b, p = _games(i + 10)
        ps.append(PS.cluster_t(np.abs(p - y) - np.abs(b - y), cl)["p"])
    assert 0.035 < np.mean(np.array(ps) < 0.05) < 0.066


def test_cluster_t_hand_case():
    r = PS.cluster_t(np.array([1.0, 1.0, 3.0, 3.0]), np.array([1, 1, 2, 2]))
    # cluster sums of residuals -2, +2: se = sqrt(2/1 * 8) / 4 = 1; t = 2 on 1 df -> p = 0.29517
    assert r["mean"] == 2 and r["se"] == pytest.approx(1.0) and r["p"] == pytest.approx(0.295167, abs=1e-5)


def test_s2_ignores_a_constant_shift():
    s, cl, y, b, p = _games(3)
    a = PS.differences({"fair": b, "total": b}, {"fair": p, "total": p}, y, y, s)
    c = PS.differences({"fair": b, "total": b}, {"fair": p, "total": p + 4.0}, y, y, s)
    np.testing.assert_allclose(a["S2"], c["S2"], atol=1e-9)
    assert abs(a["S2_uncorrected"].mean() - c["S2_uncorrected"].mean()) > 0.1


def test_crps_hand_case():
    # two draws 0 and 2, outcome 1: E|X-y| = 1, E|X-X'|/2 = 0.5
    assert PS.crps(np.array([[0.0, 2.0]]), np.array([1.0]))[0] == pytest.approx(0.5)
    assert PS.crps(np.array([[3.0, 3.0, 3.0]]), np.array([1.0]))[0] == pytest.approx(2.0)


@pytest.mark.parametrize("s1,s2,want", [
    ((-0.2, 0.01), (0.0, 0.9), "pass"), ((-0.2, 0.03), (0.0, 0.9), "can't tell"), ((-0.2, 0.01), (0.2, 0.02), "worse"),
    ((-0.2, 0.001), (0.2, 0.045), "worse"), ((0.2, 0.01), (-0.1, 0.3), "worse"), ((-0.2, 0.01), (-0.2, 0.04), "pass"), ((0.1, 0.3), (0.1, 0.4), "can't tell")])
def test_verdict_table(s1, s2, want):
    mk = lambda m, p: {"mean": m, "p": p, "lo": m - abs(m) * (1.2 if p > 0.05 else 0.8) - (0.01 if m == 0 else 0)}  # noqa: E731
    assert PS.verdict({"S1": mk(*s1), "S2": mk(*s2)}) == want

"""Known answers for the nfelohfa walk-forward test (docs/nfelohfa_walkforward_preregistration.md, known answers 1-2).
Synthetic data and hand cases only; no real outcome is read here."""
import numpy as np
import polars as pl

from nflbet.ats import elo as E
from nflbet.ats import hfa_wf as H


def test_bliss_hand_cases():
    F = np.array([[0, 1, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0], [1, 0, 0, 1, 0, 0], [1, 0, 0, 0, 0, 0]], float)
    w = np.array([1.0, -1.0, 0.0, 1.0, 0.0, 0.0])
    f = H.bliss(F, w)
    assert abs(f[0] - 0.0) < 1e-12        # away bye alone: HFA is zero
    assert abs(f[1] - 1.0) < 1e-12        # no flag: factor 1
    assert abs(f[2] - 2.5) < 1e-12        # two contributions of 1.0: 1 + 2 * (1 - 0.5 * 0.5)
    assert abs(f[3] - 1.0 - 2 * 0.5) < 1e-12   # one contribution of 1.0: 1 + 2 * 0.5
    big = H.bliss(np.ones((1, 6)), np.ones(6) * 1.0)[0]
    assert big <= 1 + H.C_POS + 1e-12      # capped at c_pos


def test_base_path_hand_case_and_constant():
    y = np.array([1.0, 2, 3, 4, 5])
    roll = H.base_path(y, level=2.0, lw=1, rw=3, ki=0.0)
    assert abs(roll[0] - 2.0) < 1e-12 and abs(roll[1] - 2.0) < 1e-12
    assert abs(roll[2] - (1 / 3 * 1 + 2 / 3 * 2.0)) < 1e-12       # week 1: window [1], a_ = 1/3
    flat = H.base_path(np.random.default_rng(1).normal(size=400), 2.45, 3, 276, 1.0)
    assert np.allclose(flat[:276], 2.45)                            # before kick_in * reg_weeks the path sits at level


def synth(seed, n_seasons=8, per_week=15, effect=0.0, base=2.0, sd=13.0, prob=0.3, flag="div_game"):
    rng = np.random.default_rng(seed)
    rows = []
    gid = 0
    for s in range(2005, 2005 + n_seasons):
        for w in range(1, 18):
            for _ in range(per_week):
                f = {k: int(rng.random() < prob) if k != "home_time_advantage" else float(rng.integers(-1, 2)) for k in H.FLAGS}
                e = base + effect * f[flag] + rng.normal(0, sd)
                rows.append({"game_id": f"g{gid}", "season": s, "week": w, "e": e, **f})
                gid += 1
    return pl.DataFrame(rows).with_columns((pl.col("season") * 100 + pl.col("week")).alias("cl"))


def test_grid_vector_equals_slow_reference():
    df = synth(3, n_seasons=3, per_week=6)
    g = H.grid_fit(df)
    y, wi = H.week_series(df)
    e = df["e"].to_numpy()
    mae = lambda p: np.abs(e - H.base_path(y, p["level"], p["level_weeks"], p["reg_weeks"], p["kick_in"])[wi]).mean()
    assert abs(mae(g) - g["mae"]) < 1e-9
    rng = np.random.default_rng(0)
    for _ in range(6):
        other = {"kick_in": float(rng.choice(H.GRID["kick_in"])), "level": float(rng.choice(H.GRID["level"])),
                 "level_weeks": int(rng.choice(H.GRID["level_weeks"])), "reg_weeks": int(rng.choice(H.GRID["reg_weeks"]))}
        assert mae(other) >= g["mae"] - 1e-9


def test_bootstrap_hand_case():
    d = np.ones(40)
    cl = np.repeat(np.arange(10), 4)
    r = H.hm_test(np.ones(40) * 2, np.ones(40), cl, n=500)
    assert r["mean"] == 1.0 and r["p"] == 0.0 and r["lo95"] == 1.0 and r["hi95"] == 1.0
    delta = np.tile([0.0, 1.0], 20)
    q = H.hq_test(3.0 * delta + 1.0, delta, cl, n=500)
    assert abs(q["slope"] - 3.0) < 1e-9 and q["p"] == 0.0


def run_hm(df, lam=100, S=2009):
    tr, te = df.filter(pl.col("season") < S), df.filter(pl.col("season") >= S)
    c = H.c_value(tr, S)
    pl_ = H.l_fit(tr, lam)
    e = te["e"].to_numpy()
    return H.hm_test((e - c) ** 2, (e - H.l_predict(pl_, te)) ** 2, te["cl"].to_numpy(), n=1000), te, c, pl_


def test_planted_l_recovered_and_null_rate():
    big = synth(1, n_seasons=14, per_week=40, effect=3.0)
    p = H.l_fit(big, 10)
    k = H.FLAGS.index("div_game")
    assert abs(p["w"][k] / p["sd"][k] - 3.0) < 0.6               # raw per-flag effect recovered
    assert all(abs(w / s) < 1.0 for i, (w, s) in enumerate(zip(p["w"], p["sd"])) if i != k)
    passes = sum(run_hm(synth(100 + i, effect=5.0))[0]["p"] <= 0.0125 for i in range(30))
    assert passes >= 15                                           # large planted effect passes at the first Holm level
    null = sum(run_hm(synth(500 + i, effect=0.0))[0]["p"] <= 0.0125 for i in range(100))
    assert null <= 6                                              # nominal 1.25% of 100, binomial 99th percentile


def test_planted_close_test():
    rng = np.random.default_rng(7)
    passes = nulls = 0
    for i in range(100):
        df = synth(900 + i, n_seasons=6, per_week=15, effect=1.0)
        te = df.filter(pl.col("season") >= 2008)
        delta = te["div_game"].to_numpy().astype(float) * 1.0
        for beta, which in ((3.0, "pos"), (0.0, "null")):
            y = beta * delta + rng.normal(0, 11.95, len(delta))
            r = H.hq_test(y, delta, te["cl"].to_numpy(), n=300, seed=i)
            if r["p"] <= 0.0125:
                if which == "pos":
                    passes += 1
                else:
                    nulls += 1
    assert passes >= 40 and nulls <= 6


def test_r_weights_recovers_planted_factor():
    df = synth(11, n_seasons=10, per_week=40, effect=0.0, base=2.45, sd=13.0)
    k = H.FLAGS.index("div_game")
    F = df.select(H.FLAGS).to_numpy().astype(float)
    e = df["e"].to_numpy() + 2.45 * 0.4 * F[:, k]               # planted: HFA = 2.45 * (1 + 0.4 * div_game)
    base = np.full(len(e), 2.45)
    w = H.r_weights(F, base, e, single=True)
    assert abs(w[k] - 0.4) < 0.2
    w0 = H.r_weights(F, base, df["e"].to_numpy(), single=True)
    assert abs(w0[k]) < 0.2


def test_flags_toy_schedule():
    def g(i, season, week, away, home, t, surf, div=0):
        return {"game_id": f"{season}_{week:02d}_{away}_{home}", "season": season, "week": week, "game_type": "REG",
                "home_team": home, "away_team": away, "gametime": t, "surface": surf, "div_game": div}
    rows = [g(0, 2010, 1, "MIA", "BUF", "13:00", "fieldturf", 1), g(1, 2010, 2, "BUF", "MIA", "13:00", "grass", 1),
            g(2, 2010, 3, "MIA", "BUF", "13:00", "fieldturf", 1), g(3, 2010, 4, "BUF", "MIA", "13:00", "grass", 1),
            g(4, 2010, 6, "SF", "NYG", "13:00", "grass"),
            g(5, 2010, 7, "NYG", "SF", "16:25", "grass"), g(6, 2010, 8, "NYG", "BUF", "13:00", "fieldturf")]
    f = H.flags(pl.DataFrame(rows)).to_dict(as_series=False)
    ix = {gid: i for i, gid in enumerate(f["game_id"])}
    def v(gid, k):
        return f[k][ix[gid]]
    assert v("2010_01_MIA_BUF", "week_1") == 1 and v("2010_02_BUF_MIA", "week_1") == 0
    assert v("2010_01_MIA_BUF", "home_bye") == 0 and v("2010_01_MIA_BUF", "div_game") == 1
    assert v("2010_06_SF_NYG", "home_bye") == 0                    # first listed game of the season: no bye flag
    assert v("2010_07_NYG_SF", "home_bye") == 0 and v("2010_07_NYG_SF", "away_bye") == 0
    assert v("2010_06_SF_NYG", "home_time_advantage") == 3.0       # 13:00 ET: NYG optimal 14:00, SF optimal 17:00 ET
    assert v("2010_07_NYG_SF", "home_time_advantage") == 2.0       # 16:25 ET at SF
    assert v("2010_01_MIA_BUF", "dif_surface") == 1                # game on BUF's usual artificial, MIA usual natural
    assert v("2010_02_BUF_MIA", "dif_surface") == 1
    assert v("2010_08_NYG_BUF", "dif_surface") == 1                # BUF usual artificial, NYG usual natural, game on artificial
    assert v("2010_08_NYG_BUF", "home_bye") == 1                   # BUF last played week 4, now week 8


def test_margin_zero_at_gap_zero():
    mh, ma = E.means(np.array([0.0]), np.array([22.0]), 0.0853)
    assert abs(mh[0] - ma[0]) < 1e-12

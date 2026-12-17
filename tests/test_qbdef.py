"""Known-answer checks for the opponent-defense QB adjustment (docs/qb_opp_defense_preregistration.md, "Known answers first").
Synthetic data only."""
import numpy as np
import polars as pl

from nflbet.ats import qbdef as Q
from nflbet.gamesim import personnel as P


def table(rows):
    """rows: (game_id, qb, team, opp, day, n, s)."""
    return pl.DataFrame([dict(game_id=g, qb=q, team=t, opp=o, day=d, n=n, s=s, season=2000 + d // 400, week=1 + (d % 400) // 7,
                              game_date="2000-01-01") for g, q, t, o, d, n, s in rows])


def league(rng, seasons=3, defense_sd=0.0, soft=True, qb_sd=0.10, noise=1.4, n=35):
    """32 QBs Q0-Q31 play every week against defenses D0-D31. True defense effect: +0.15 for D0-D7, -0.15 for D24-D31 when
    soft, plus N(0, defense_sd). Soft QBs (0-7) draw 80% of their opponents from D0-D7, hard QBs (24-31) from D24-D31."""
    skill = rng.normal(0.0, qb_sd, 32)
    b = np.zeros(32)
    if soft:
        b[:8], b[24:] = 0.15, -0.15
    b = b + rng.normal(0.0, defense_sd, 32)
    rows = []
    for yr in range(seasons):
        for wk in range(1, 18):
            for i in range(32):
                pool = range(8) if (soft and i < 8 and rng.random() < 0.8) else range(24, 32) if (soft and i >= 24 and rng.random() < 0.8) else range(32)
                j = int(rng.choice(list(pool)))
                y = skill[i] + b[j] + rng.normal(0.0, noise / np.sqrt(n))
                rows.append((f"{yr}_{wk}_{i}", f"Q{i}", f"T{i}", f"D{j}", 400 * (2000 + yr - 2000) + 7 * wk + 400 * 0, n, n * y))
    return table(rows), skill, b


def ratings_end(qg, kd=200, dd=365, lam=1.0, lq=200, ld=600):
    end = int(qg["day"].max()) + 7
    u = P.QBRater(qg, 0.0)
    p = P.QBRater(Q.adjust(qg, dd, kd, lam), 0.0)
    j = Q.JointRater(qg, 0.0, dd, lq, ld)
    names = [f"Q{i}" for i in range(32)]
    return [np.array([r.rating(q, end) for q in names]) for r in (u, p, j)]


def test_hand_case_p():
    qg = table([("g1", "x1", "X", "A", 1000, 500, 200.0), ("g2", "x2", "Y", "A", 1001, 500, 200.0),
                ("g3", "x1", "X", "B", 1000, 500, 0.0), ("g4", "x2", "Y", "B", 1001, 500, 0.0),
                ("g5", "z", "Z", "A", 1100, 40, 10.0)])
    dr = Q.defense_ratings(qg, float("inf"), 0.0)
    assert abs(dr[("g5", "A")] - 0.2) < 1e-12
    adj = Q.adjust(qg, float("inf"), 0.0, 1.0)
    assert abs(float(adj.filter(pl.col("game_id") == "g5")["s"][0]) - 2.0) < 1e-9
    assert abs(float(Q.adjust(qg, float("inf"), 0.0, 0.0).filter(pl.col("game_id") == "g5")["s"][0]) - 10.0) < 1e-12


def test_hand_case_j():
    qg = table([("g1", "x", "X", "A", 1000, 40, 20.0), ("g2", "x", "X", "A", 1100, 1, 0.0)])  # fit on g1 only (day < 1100)
    off = Q.JointRater(qg, 0.0, float("inf"), 200.0, 200.0, constraint=False)
    a, b = off.fit(1100.0)
    assert abs(a["x"] - 40 * 0.5 / (80 + 200)) < 1e-9 and abs(b["A"] - a["x"]) < 1e-9
    on = Q.JointRater(qg, 0.0, float("inf"), 200.0, 200.0, constraint=True)
    a2, b2 = on.fit(1100.0)
    assert abs(b2["A"]) < 1e-5


def test_no_lookahead_and_own_game_excluded():
    qg, _, _ = league(np.random.default_rng(1), seasons=2)
    cut = 400 * 0 + 7 * 9 + 400
    full, part = qg, qg.filter(pl.col("day") < cut)
    d_full, d_part = Q.defense_ratings(full, 365, 200), Q.defense_ratings(part, 365, 200)
    assert all(abs(d_full[k] - v) < 1e-12 for k, v in d_part.items())
    jf, jp = Q.JointRater(full, 0.0, 365), Q.JointRater(part, 0.0, 365)
    d0 = float(part["day"].max())
    af, bf = jf.fit(d0)
    ap, bp = jp.fit(d0)
    assert all(abs(af[k] - v) < 1e-9 for k, v in ap.items()) and all(abs(bf[k] - v) < 1e-9 for k, v in bp.items())
    first = qg.sort("day").head(1)  # the very first game has no earlier game: Def 0
    assert Q.defense_ratings(first, 365, 200)[(first["game_id"][0], first["opp"][0])] == 0.0


def test_planted_signal_found():
    rng = np.random.default_rng(3)
    wins_p = wins_j = 0
    for _ in range(200):
        qg, skill, _ = league(rng, seasons=3)
        u, p, j = ratings_end(qg)
        cu, cp, cj = (np.corrcoef(r, skill)[0, 1] for r in (u, p, j))
        wins_p += cp > cu
        wins_j += cj > cu
    assert wins_p / 200 >= 0.9 and wins_j / 200 >= 0.9, (wins_p, wins_j)


def test_confound_recovery_reported():
    """Item 5: no pass rule. Prints P's and J's recovery of the planted defense effects; asserts only that both are finite."""
    rng = np.random.default_rng(5)
    ep, ej = [], []
    for _ in range(50):
        qg, _, b = league(rng, seasons=3)
        dr = Q.defense_ratings(qg, 365, 200)
        end = float(qg["day"].max()) + 7
        jb = Q.JointRater(qg, 0.0, 365, 200, 600).fit(Q.JointRater(qg, 0.0, 365).week_start(end))[1]
        # P's defense rating at the end: average of its per-game ratings over the final season's last 4 weeks
        last = qg.filter(pl.col("day") >= end - 28)
        pd = {f"D{j}": np.mean([dr[(g, o)] for g, o in zip(last["game_id"], last["opp"]) if o == f"D{j}"] or [0.0]) for j in range(32)}
        ep.append(np.sqrt(np.mean([(pd[f"D{j}"] - b[j]) ** 2 for j in range(32)])))
        ej.append(np.sqrt(np.mean([(jb.get(f"D{j}", 0.0) - b[j]) ** 2 for j in range(32)])))
    print(f"defense-effect RMSE, P {np.mean(ep):.4f}  J {np.mean(ej):.4f}")
    assert np.isfinite(ep).all() and np.isfinite(ej).all()


def test_noise_not_found():
    """Item 6 (v2.1 wording): every defense equal. lam = 0 reproduces U exactly; fitted defense effects are unbiased (mean within
    0.01 of 0); the QB-level paired 95% interval for P and for J lies above 0 (a spurious gain) in at most 20 of 200 runs
    (nominal 5), and the mean paired difference is within 0.001 of 0."""
    rng = np.random.default_rng(7)
    mean_def, above, md = [], {"P": 0, "J": 0}, {"P": [], "J": []}
    for k in range(200):
        qg, _, _ = league(rng, seasons=2, soft=False)
        if k == 0:
            assert np.allclose(Q.adjust(qg, 365, 200, 0.0)["s"].to_numpy(), qg["s"].to_numpy())
        dr = Q.defense_ratings(qg, 365, 200)
        mean_def.append(np.mean(list(dr.values())))
        raters = {"U": P.QBRater(qg, 0.0), "P": P.QBRater(Q.adjust(qg, 365, 200, 1.0), 0.0), "J": Q.JointRater(qg, 0.0, 365, 200, 600)}
        fr = Q.qb_level_frame(qg, raters)
        cl = (fr["season"] * 100 + fr["week"]).to_numpy()
        for arm in ("P", "J"):
            d = Q.qb_level_d(fr["y"], fr["n"], fr["U"], fr[arm])
            n = fr["n"].to_numpy().astype(float)
            _, dr_ = Q.boot_draws(lambda ix: d[ix].sum() / n[ix].sum(), cl, b=300, seed=k)
            lo, hi = np.quantile(dr_, [0.025, 0.975])
            above[arm] += lo > 0
            md[arm].append(d.sum() / n.sum())
    print("noise run: mean Def", np.mean(mean_def), "above 0", above, "mean diff", {a: np.mean(v) for a, v in md.items()})
    assert abs(np.mean(mean_def)) < 0.01 and above["P"] <= 20 and above["J"] <= 20
    assert all(abs(np.mean(v)) < 0.001 for v in md.values())


def test_defense_effect_recovered():
    """Item 7: planted defense effects (+0.15 / -0.15) recovered within 25% (regression slope of estimate on truth)."""
    rng = np.random.default_rng(11)
    sp, sj = [], []
    for _ in range(30):
        qg, _, b = league(rng, seasons=4)
        end = float(qg["day"].max()) + 7
        jr = Q.JointRater(qg, 0.0, 365, 200, 200)
        jb = jr.fit(jr.week_start(end))[1]
        dr = Q.defense_ratings(qg, 365, 200)
        last = qg.filter(pl.col("day") >= end - 28)
        pd = np.array([np.mean([dr[(g, o)] for g, o in zip(last["game_id"], last["opp"]) if o == f"D{j}"] or [0.0]) for j in range(32)])
        jv = np.array([jb.get(f"D{j}", 0.0) for j in range(32)])
        sp.append(np.polyfit(b, pd, 1)[0])
        sj.append(np.polyfit(b, jv, 1)[0])
    print(f"slope P {np.mean(sp):.3f}  J {np.mean(sj):.3f}")
    assert 0.75 <= np.mean(sp) <= 1.25 and 0.75 <= np.mean(sj) <= 1.25

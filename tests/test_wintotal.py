"""Known-answer tests for docs/gamesim_wintotal_prior_preregistration.md (written before any real win-total or outcome data was read)."""
import numpy as np
import polars as pl
import pytest

from nflbet.gamesim import inputs_test as IT, teams as TM, wintotal as WT

LG = {"sack": 0.06, "sack_n": 38, "scr": 0.04, "scr_n": 36, "int": 0.023, "int_n": 35, "comp": 0.65, "comp_n": 34,
      "ypc": 11.3, "ypc_n": 22, "ypr": 4.4, "ypr_n": 25}


def syn_league(seed, n_teams=8, seasons=range(2015, 2022), persist=0.0, wt_noise=0.3, effect=0.25):
    """Synthetic game_stats frame. Team strength q (offense comp logit and ypc log shift = effect x q) is redrawn each season (persist 0)
    or carried (persist 1); the win-total value z = 4 q + noise. Returns (gs, zv, q)."""
    rng = np.random.default_rng(seed)
    teams = [f"T{i}" for i in range(n_teams)]
    q = {t: rng.normal() for t in teams}
    rows, zv, qs = [], {}, {}
    for s in seasons:
        q = {t: persist * q[t] + np.sqrt(1 - persist ** 2) * rng.normal() for t in teams}
        qs[s] = dict(q)
        zv.update({(s, t): 4 * q[t] + wt_noise * rng.normal() for t in teams})
        for w in range(1, 18):
            perm = rng.permutation(teams)
            for a, b in zip(perm[::2], perm[1::2]):
                for t, o in ((a, b), (b, a)):
                    db = 40
                    sack = rng.binomial(db, LG["sack"])
                    scr = rng.binomial(db - sack, LG["scr"])
                    att = db - sack - scr
                    it = rng.binomial(att, LG["int"])
                    natt = att - it
                    pc = 1 / (1 + np.exp(-(np.log(LG["comp"] / (1 - LG["comp"])) + effect * q[t])))
                    comp = rng.binomial(natt, pc)
                    ypc = LG["ypc"] * np.exp(effect * q[t] * 0.5 + rng.normal(0, 0.08))
                    run = 25
                    rows.append({"season": s, "week": w, "game_id": f"{s}_{w}_{min(a, b)}", "team": t, "opp": o, "db": db, "sack": sack,
                                 "scr": scr, "int": it, "comp": comp, "att": att, "comp_y": comp * ypc, "run": run,
                                 "run_y": run * LG["ypr"] * np.exp(rng.normal(0, 0.05)), "nsdb": db - sack, "natt": natt,
                                 "p_obs": 30, "p_exp": 28.0, "p_n": 55})
    return pl.DataFrame(rows), zv, qs


# 1. hand case
def test_z_hand_case():
    wt = pl.DataFrame({"season": [2019] * 3 + [2021] * 3, "team": ["A", "B", "C"] * 2, "line": [8.5, 9.5, 10.5, 8.5, 9.5, 10.5],
                       "over_odds": [-110] * 6, "under_odds": [-110] * 6, "source": ["x"] * 6, "source_date": ["d"] * 6})
    z = WT.z_values(wt, "z")
    assert [z[(2019, t)] for t in "ABC"] == pytest.approx([-1, 0, 1])
    assert [z[(2021, t)] for t in "ABC"] == pytest.approx([-16 / 17, 0, 16 / 17])
    zp = WT.z_values(wt, "zp")
    assert [zp[(2019, t)] for t in "ABC"] == pytest.approx([-1, 0, 1])           # even prices: no adjustment
    wt2 = wt.with_columns(pl.Series("over_odds", [-150, -110, -110, -150, -110, -110]), pl.Series("under_odds", [130, -110, -110, 130, -110, -110]))
    p = WT._am_to_prob([-150, 130])
    pv = p[0] / p.sum()
    expect = 8.5 + 0.479942 * np.log(pv / (1 - pv))
    zr = WT.z_values(wt2, "zp")
    assert zr[(2019, "A")] == pytest.approx(expect - (expect + 9.5 + 10.5) / 3)


# 2. planted OLS
def test_ols_recovers_planted_coefficients():
    rng = np.random.default_rng(1)
    n = 4000
    z, fl = rng.normal(size=n), rng.normal(size=n)
    rows = {k: [{"season": 2017, "team": str(i), "y": 0.3 + 0.5 * z[i] + rng.normal(0, 0.1), "z": z[i], "f_last": fl[i]} for i in range(n)] for k in WT.KEYS[:1]}
    c = WT.fit(rows, "A")[WT.KEYS[0]]["coef"]
    assert c == pytest.approx([0.3, 0.5], abs=0.01)
    rowsb = {WT.KEYS[0]: [{**r, "y": 0.1 + 0.4 * r["f_last"] + 0.2 * r["z"] + rng.normal(0, 0.1)} for r in rows[WT.KEYS[0]]]}
    cb = WT.fit(rowsb, "B")[WT.KEYS[0]]["coef"]
    assert cb == pytest.approx([0.4, 0.1, 0.2], abs=0.01)
    rowsb0 = {WT.KEYS[0]: [{**r, "y": 0.7 * r["f_last"] + 0.2 * r["z"] + rng.normal(0, 0.1)} for r in rows[WT.KEYS[0]]]}
    assert WT.fit(rowsb0, "B0")[WT.KEYS[0]]["coef"] == pytest.approx([0.2], abs=0.01)


def _run(gs, zv, arm, explore, score, variant_h=8.0, k=8.0, r=0.7):
    base_fac, raw = WT.factors_with_prior(gs, LG, variant_h, k, r)
    fs = WT.season_factors(gs, LG)
    coefs = WT.fit(WT.build_rows(fs, raw, zv, set(explore)), arm)
    teams = sorted(gs["team"].unique().to_list())
    pri = {s: WT.prior_from_fit(coefs, arm, zv, raw, s, teams) for s in range(min(explore), max(score) + 1)}
    fac, _ = WT.factors_with_prior(gs, LG, variant_h, k, r, pri)
    return IT.total_loss(IT.losses(gs, base_fac, LG), score), IT.total_loss(IT.losses(gs, fac, LG), score)


# 3. planted signal and noise
def test_planted_signal_lowers_loss():
    gs, zv, _ = syn_league(11, n_teams=16, seasons=range(2015, 2023), persist=0.0, wt_noise=0.2, effect=0.5)
    for arm in ("A", "B", "B0"):
        base, new = _run(gs, zv, arm, [2016, 2017, 2018, 2019], [2020, 2021, 2022])
        assert new["comp"] < base["comp"] and new["ypc"] < base["ypc"], (arm, base, new)


def test_noise_stays_within_sampling_error():
    diffs = []
    for seed in range(6):
        gs, zv, _ = syn_league(100 + seed, persist=0.0, wt_noise=1.0, effect=0.0)
        zv = {k: float(np.random.default_rng(seed).normal()) + 0 * v for k, v in zv.items()}
        base, new = _run(gs, zv, "A", [2016, 2017, 2018], [2019, 2020, 2021])
        diffs.append(100 * (sum(new.values()) / sum(base.values()) - 1))
    assert abs(np.mean(diffs)) < 1.0 and max(abs(d) for d in diffs) < 2.0


# 4. override equal to r x last season's factor reproduces the baseline exactly
def test_override_equal_to_baseline_is_bit_for_bit():
    gs, zv, _ = syn_league(5, seasons=range(2015, 2019))
    base = TM.factors(gs, LG, 8, 8, 0.7)
    f0, raw = WT.factors_with_prior(gs, LG, 8, 8, 0.7)
    assert f0.equals(base)
    pri = {s: {t: {k: 0.7 * v for k, v in raw[s - 1][t].items()} for t in raw[s - 1]} for s in (2016, 2017, 2018)}
    f1, _ = WT.factors_with_prior(gs, LG, 8, 8, 0.7, pri)
    assert f1.equals(base)


# 5. leak checks
def test_no_leak_into_earlier_seasons_or_frozen_coefficients():
    gs, zv, _ = syn_league(7, seasons=range(2015, 2020))
    zv2 = dict(zv)
    for t in {t for (_, t) in zv}:
        zv2[(2019, t)] += 3.0                                   # change the 2019 win totals only
    fs = WT.season_factors(gs, LG)
    _, raw = WT.factors_with_prior(gs, LG, 8, 8, 0.7)
    teams = sorted(gs["team"].unique().to_list())
    explore = {2016, 2017, 2018}
    c1 = WT.fit(WT.build_rows(fs, raw, zv, explore), "B")
    c2 = WT.fit(WT.build_rows(fs, raw, zv2, explore), "B")
    assert c1 == c2                                              # coefficients fixed by explore seasons only
    p1 = {s: WT.prior_from_fit(c1, "B", zv, raw, s, teams) for s in range(2016, 2020)}
    p2 = {s: WT.prior_from_fit(c1, "B", zv2, raw, s, teams) for s in range(2016, 2020)}
    f1, _ = WT.factors_with_prior(gs, LG, 8, 8, 0.7, p1)
    f2, _ = WT.factors_with_prior(gs, LG, 8, 8, 0.7, p2)
    assert f1.filter(pl.col("season") < 2019).equals(f2.filter(pl.col("season") < 2019))
    assert not f1.filter(pl.col("season") == 2019).equals(f2.filter(pl.col("season") == 2019))
    # changing a game in week 9 of 2018 does not move any factor used for earlier games or for weeks <= 9 of 2018
    gs3 = gs.with_columns(pl.when((pl.col("season") == 2018) & (pl.col("week") == 9)).then(pl.col("comp") // 2).otherwise(pl.col("comp")).alias("comp"))
    f3, _ = WT.factors_with_prior(gs3, LG, 8, 8, 0.7, p1)
    early = (pl.col("season") < 2018) | ((pl.col("season") == 2018) & (pl.col("week") <= 9))
    assert f1.filter(early).equals(f3.filter(early))


# 6. join checks
def _wt_frame(n=32, dup=False, null=False):
    teams = [f"T{i}" for i in range(n)]
    df = pl.DataFrame({"season": [2020] * n, "team": teams, "line": [8.5] * n, "over_odds": [-110] * n, "under_odds": [-110] * n,
                       "source": ["x"] * n, "source_date": ["d"] * n})
    if dup:
        df = pl.concat([df, df.head(1)])
    if null:
        df = df.with_columns(pl.when(pl.col("team") == "T0").then(None).otherwise(pl.col("line")).alias("line"))
    return df


def test_loader_refuses_bad_files(tmp_path):
    for kw in ({"n": 31}, {"dup": True}, {"null": True}):
        p = tmp_path / "w.csv"
        _wt_frame(**kw).write_csv(p)
        with pytest.raises(ValueError):
            WT.load_win_totals(p)
    p = tmp_path / "ok.csv"
    _wt_frame().write_csv(p)
    assert WT.load_win_totals(p).height == 32
    with pytest.raises(ValueError):                                   # teams must equal the schedule's
        WT.load_win_totals(p, {2020: {f"X{i}" for i in range(32)}})
    old = _wt_frame().with_columns(pl.when(pl.col("team") == "T0").then(pl.lit("OAK")).when(pl.col("team") == "T1").then(pl.lit("WSH")).otherwise(pl.col("team")).alias("team"))
    old.write_csv(p)
    assert {"LV", "WAS"} <= set(WT.load_win_totals(p)["team"].to_list())

"""Confirm runs of docs/kickoff_timezone_preregistration.md (Amendments 1-4). Each mode runs once and refuses if its output exists.
  p1  <schedules.parquet> <fair_confirm.parquet> <out.json>                                 literature replication vs the closing spread, 2012-2025
  p2  <schedules.parquet> <fair_confirm.parquet> <fair_desc2026.parquet> <fair_explore.parquet> <explore.json> <out.json>
Fair files are data/backtests/gamesim_inputs_fair_*.parquet on branch claude/project-thread-x3edr9 (read, not copied)."""
import json
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kickoff_tz as K

REPS = 4000
COLS = ["game_id", "season", "week", "game_type", "weekday", "gameday", "gametime", "home_team", "away_team", "location", "result", "spread_line", "home_rest", "away_rest"]
OFF = {"America/New_York": 0, "America/Indiana/Indianapolis": 0, "America/Chicago": 1, "America/Denver": 2, "America/Phoenix": 2, "America/Los_Angeles": 3}


def pval(boot):
    lo, hi = int((boot <= 0).sum()), int((boot >= 0).sum())
    return min(1.0, 2 * (min(lo, hi) + 1) / (len(boot) + 1))


def boot_p1_season(df, grp="grp", reps=REPS, seed=7):
    seasons = np.unique(df.season)
    S = {g: np.array([df[(df.season == s) & (df[grp] == g)].x.sum() for s in seasons]) for g in ("evening", "day")}
    N = {g: np.array([((df.season == s) & (df[grp] == g)).sum() for s in seasons]) for g in ("evening", "day")}
    idx = np.random.default_rng(seed).integers(0, len(seasons), (reps, len(seasons)))
    ev = S["evening"][idx].sum(1) / N["evening"][idx].sum(1)
    dy = S["day"][idx].sum(1) / N["day"][idx].sum(1)
    pe, pd_ = S["evening"].sum() / N["evening"].sum(), S["day"].sum() / N["day"].sum()
    out = {}
    for name, b, pt in (("evening_mean", ev, pe), ("day_mean", dy, pd_), ("evening_minus_day", ev - dy, pe - pd_)):
        out[name] = {"point": float(pt), "lo95": float(np.quantile(b, 0.025)), "hi95": float(np.quantile(b, 0.975)), "p": pval(b)}
    out["n_evening"], out["n_day"] = int(N["evening"].sum()), int(N["day"].sum())
    return out


def boot_p1(df, grp="grp", reps=None, seed=None):
    """Amendment 5: t intervals. Evening mean: one-sample t; evening minus day: Welch (Satterthwaite). p two-sided from the t distribution."""
    from scipy import stats
    ev, dy = df[df[grp] == "evening"].x.to_numpy(), df[df[grp] == "day"].x.to_numpy()
    out = {}
    for name, a, b in (("evening_mean", ev, None), ("day_mean", dy, None), ("evening_minus_day", ev, dy)):
        if b is None:
            m, se, dof = a.mean(), a.std(ddof=1) / np.sqrt(len(a)), len(a) - 1
        else:
            va, vb = a.var(ddof=1) / len(a), b.var(ddof=1) / len(b)
            m, se = a.mean() - b.mean(), np.sqrt(va + vb)
            dof = (va + vb) ** 2 / (va ** 2 / (len(a) - 1) + vb ** 2 / (len(b) - 1))
        q = stats.t.ppf(0.975, dof)
        out[name] = {"point": float(m), "lo95": float(m - q * se), "hi95": float(m + q * se), "p": float(2 * stats.t.sf(abs(m / se), dof))}
    out["n_evening"], out["n_day"] = len(ev), len(dy)
    return out


def ols(y, A, names):
    A = np.column_stack(A).astype(float)
    b, *_ = np.linalg.lstsq(A, y, rcond=None)
    e = y - A @ b
    cov = (e @ e / (len(y) - A.shape[1])) * np.linalg.inv(A.T @ A)
    return {n: {"coef": float(v), "se": float(se)} for n, v, se in zip(names, b, np.sqrt(np.diag(cov)))}


def est_hour(gameday, hours):
    y, m, d = (int(v) for v in gameday.split("-"))
    k = datetime(y, m, d, int(hours), int(round((hours % 1) * 60)), tzinfo=K.ET)
    return k.astimezone(ZoneInfo("Etc/GMT+5")).hour + k.astimezone(ZoneInfo("Etc/GMT+5")).minute / 60.0


def prep(path):
    s = pd.read_parquet(path, columns=COLS)
    s = s[s.game_type == "REG"].copy()
    s["hours"] = [K.clock_hours(g, w, se) for g, w, se in zip(s.gametime, s.weekday, s.season)]
    s["grp"] = [K.p1_group(h, a, l, hr) for h, a, l, hr in zip(s.home_team, s.away_team, s.location, s.hours)]
    return s


def p1(sched, out_path):
    s = prep(sched)
    ok = s.result.notna() & s.spread_line.notna()
    main = s[s.season.between(2012, 2025) & s.grp.notna()].copy()
    out = {"n_before_filters": len(main), "n_missing_result_or_spread": int((~ok[main.index]).sum())}
    main = main[ok[main.index]]
    main["x"] = [K.p1_x(h, a, r, sp) for h, a, r, sp in zip(main.home_team, main.away_team, main.result, main.spread_line)]
    out["n_pushes_removed"] = int(main.x.isna().sum())
    main = main[main.x.notna()]
    r = boot_p1(main)
    out["primary"] = r
    out["season_cluster_sensitivity"] = boot_p1_season(main)
    out["p1_p"] = max(r["evening_mean"]["p"], r["evening_minus_day"]["p"])
    out["p1_pass_intervals"] = bool(r["evening_mean"]["lo95"] > 0 and r["evening_minus_day"]["lo95"] > 0)
    out["by_season"] = {int(k): {g: {"n": int(len(v[v.grp == g])), "mean_x": float(v[v.grp == g].x.mean()) if (v.grp == g).any() else None} for g in ("evening", "day")} for k, v in main.groupby("season")}
    ev = main[main.grp == "evening"].copy()
    ev["pac_home"] = ev.home_team.isin(K.PACIFIC).astype(float)
    ev["hours_"] = ev.hours
    ev["abs_spread"] = ev.spread_line.abs()
    out["smith_regression_evening"] = ols(ev.x.to_numpy(), [np.ones(len(ev)), ev.season - 2012, ev.pac_home, ev.hours_, ev.abs_spread], ["const", "year_since_2012", "pacific_home", "kickoff_clock", "abs_spread"])
    out["evening_by_pacific_home"] = {str(k): {"n": int(len(v)), "mean_x": float(v.x.mean())} for k, v in ev.groupby("pac_home")}
    out["evening_by_weekday"] = {k: {"n": int(len(v)), "mean_x": float(v.x.mean())} for k, v in ev.groupby("weekday")}
    both = main.copy()
    both["evening"] = (both.grp == "evening").astype(float)
    both["pac_home"] = both.home_team.isin(K.PACIFIC).astype(float)
    pac_rest = np.where(both.pac_home == 1, both.home_rest, both.away_rest)
    east_rest = np.where(both.pac_home == 1, both.away_rest, both.home_rest)
    both["rest_diff"] = pac_rest - east_rest
    bb = both[both.rest_diff.notna()]
    out["rest_control_regression"] = ols(bb.x.to_numpy(), [np.ones(len(bb)), bb.evening, bb.pac_home, bb.rest_diff], ["const", "evening", "pacific_home", "rest_diff_pacific_minus_eastern"])
    out["denver_control"] = "not applicable: Denver is neither Eastern nor Pacific"
    pac = np.where(both.home_team.isin(K.PACIFIC), both.home_team, both.away_team)
    both["pacteam"] = pac
    out["within_team_evening_minus_day"] = {t: {"n_evening": int((v.grp == "evening").sum()), "n_day": int((v.grp == "day").sum()),
                                                "diff": float(v[v.grp == "evening"].x.mean() - v[v.grp == "day"].x.mean()) if (v.grp == "evening").any() and (v.grp == "day").any() else None}
                                            for t, v in both.groupby("pacteam")}
    # variants
    v1 = main.copy()
    v1.loc[v1.hours == 20.0, "grp"] = None
    v1 = v1[v1.grp.notna()]
    out["variant_exclude_exactly_20_00"] = boot_p1(v1)
    v2 = main.copy()
    eh = np.array([est_hour(g, h) for g, h in zip(v2.gameday, v2.hours)])
    v2["grp"] = np.where(eh >= 20.0, "evening", np.where((v2.hours >= 12.5) & (v2.hours <= 17.0), "day", None))
    v2 = v2[v2.grp.notna()]
    out["variant_fixed_EST_reading"] = boot_p1(v2)
    # direction by zones table, all pairs
    a = s[s.season.between(2012, 2025) & (s.location == "Home") & s.result.notna() & s.spread_line.notna()].copy()
    a["dz"] = [OFF[K.ZONE[h]] - OFF[K.ZONE[v]] for h, v in zip(a.home_team, a.away_team)]
    a["slot"] = np.where(a.hours >= 20.0, "evening", np.where((a.hours >= 12.5) & (a.hours <= 17.0), "day", None))
    a["vc"] = a.spread_line - a.result
    a = a[a.slot.notna() & (a.vc != 0)]
    tab = {}
    for (slot, dz), v in a.groupby(["slot", "dz"]):
        tab[f"{slot}|zones_visitor_travelled_west={dz}"] = {"n": int(len(v)), "mean_visitor_cover_margin": float(v.vc.mean()), "visitor_cover_rate": float((v.vc > 0).mean())}
    out["direction_table_all_pairs_2012_2025"] = tab
    # fair-margin scoring of the same exposure, 2022-2025 weeks 2-18
    fc = pd.read_parquet(sys.argv[3]) if len(sys.argv) > 4 else None
    if fc is not None:
        m = main.merge(fc[["game_id", "fair"]], on="game_id", how="inner")
        m = m[m.week >= 2]
        pm = np.where(m.home_team.isin(K.PACIFIC), m.result - m.fair, -(m.result - m.fair))
        out["vs_simulator_fair_2022_2025"] = {g: {"n": int((m.grp == g).sum()), "mean_pacific_margin_minus_fair": float(pm[(m.grp == g).to_numpy()].mean())} for g in ("evening", "day")}
    # 2026 descriptive, weeks 1-13 with results
    t = s[(s.season == 2026) & s.grp.notna() & s.result.notna() & s.spread_line.notna()].copy()
    t["x"] = [K.p1_x(h, a_, r_, sp) for h, a_, r_, sp in zip(t.home_team, t.away_team, t.result, t.spread_line)]
    t = t[t.x.notna()]
    out["desc_2026_weeks_with_results"] = {"max_week": int(t.week.max()) if len(t) else None,
                                           **{g: {"n": int((t.grp == g).sum()), "mean_x": float(t[t.grp == g].x.mean()) if (t.grp == g).any() else None} for g in ("evening", "day")}}
    Path(out_path).write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


def p2(sched, fair_confirm, fair_2026, fair_explore, explore_json, out_path):
    fr = json.loads(Path(explore_json).read_text())
    c, t = fr["primary"]["c"], fr["primary"]["t"]
    s = pd.read_parquet(sched, columns=COLS)

    def frame(path, lo, hi):
        f = pd.read_parquet(path)
        x = f.merge(s[["game_id", "weekday", "gameday", "gametime", "location", "spread_line"]], on="game_id", how="left")
        assert x.season.between(lo, hi).all() and x.week.between(2, 18).all()
        return K.add_x(x)

    x = frame(fair_confirm, 2022, 2025)
    nn = (x.location == "Home").to_numpy().astype(float)
    assert ((~x.neutral).to_numpy() == (nn == 1)).all()
    res = x.result.to_numpy() - x.fair.to_numpy()
    X = x.X.to_numpy()
    cl = (x.season * 100 + x.week).to_numpy()
    d = np.abs(res - (c * nn + t * X)) - np.abs(res - c * nn)
    seasonweeks = np.unique(cl)
    inv = np.searchsorted(seasonweeks, cl)
    cs, cw = np.bincount(inv, weights=d), np.bincount(inv)
    idx = np.random.default_rng(7).integers(0, len(seasonweeks), (REPS, len(seasonweeks)))
    boot = cs[idx].sum(1) / cw[idx].sum(1)
    out = {"n_games": len(x), "n_season_weeks": int(len(seasonweeks)), "frozen": {"c": c, "t": t},
           "primary": {"mean_mae_change_vs_c_only": float(d.mean()), "lo95": float(np.quantile(boot, 0.025)), "hi95": float(np.quantile(boot, 0.975)), "p": pval(boot)}}
    out["p2_pass_interval"] = bool(out["primary"]["hi95"] < 0)
    out["mae_raw_fair"], out["mae_c_only"], out["mae_adjusted"] = float(np.abs(res).mean()), float(np.abs(res - c * nn).mean()), float(np.abs(res - (c * nn + t * X)).mean())
    sp = x.spread_line.to_numpy()
    okp = ~np.isnan(sp)
    out["mae_closing_spread_same_games"] = float(np.abs(x.result.to_numpy()[okp] - sp[okp]).mean())
    out["mae_adjusted_same_games"] = float(np.abs(res - (c * nn + t * X))[okp].mean())
    out["adjusted_vs_raw_fair_mae_change"] = float(np.abs(res - (c * nn + t * X)).mean() - np.abs(res).mean())
    out["by_season_mae_change_vs_c_only"] = {int(k): float(d[(x.season == k).to_numpy()].mean()) for k in sorted(x.season.unique())}
    out["x_counts"] = {"abs>=1": int((np.abs(X) >= 1).sum()), "abs>=2": int((np.abs(X) >= 2).sum()), "abs>=3": int((np.abs(X) >= 3).sum())}
    # variants frozen from explore
    ex = frame(fair_explore, 2017, 2021)
    exres = ex.result.to_numpy() - ex.fair.to_numpy()
    exnn = (ex.location == "Home").to_numpy().astype(float)
    var = {}
    for ref, v in fr["descriptive_reference_hours"].items():
        Xr = K.add_x(x, float(ref)).X.to_numpy()
        var[f"ref_{ref}"] = float((np.abs(res - (v["c"] * nn + v["t"] * Xr)) - np.abs(res - v["c"] * nn)).mean())
    Xrd = np.round(X)
    cr, tr, _ = K.fit_ct(exres, exnn, np.round(ex.X.to_numpy()))
    var["rounded_X_refit_on_explore"] = {"c": cr, "t": tr, "mae_change": float((np.abs(res - (cr * nn + tr * Xrd)) - np.abs(res - cr * nn)).mean())}
    sd = fr["descriptive_separate_distances"]

    def dist(df, col):
        return np.array([abs(K.body_hour(g, h, tm) - K.REF_HOUR) if (l == "Home" and h == h) else 0.0 for g, h, tm, l in zip(df.gameday, df.hours, df[col], df.location)])
    pred = sd["c"] * nn + sd["t_visitor"] * dist(x, "away_team") + sd["t_home"] * dist(x, "home_team")
    var["separate_distances_frozen_explore"] = float((np.abs(res - pred) - np.abs(res - sd["c"] * nn)).mean())
    out["descriptive_variants_mae_change"] = var
    # 2026 descriptive
    g = frame(fair_2026, 2026, 2026)
    gres = g.result.to_numpy() - g.fair.to_numpy()
    gnn = (g.location == "Home").to_numpy().astype(float)
    gd = np.abs(gres - (c * gnn + t * g.X.to_numpy())) - np.abs(gres - c * gnn)
    gcl = (g.season * 100 + g.week).to_numpy()
    u = np.unique(gcl)
    gi = np.searchsorted(u, gcl)
    gs, gw = np.bincount(gi, weights=gd), np.bincount(gi)
    gi2 = np.random.default_rng(7).integers(0, len(u), (REPS, len(u)))
    gb = gs[gi2].sum(1) / gw[gi2].sum(1)
    out["desc_2026_weeks_2_12"] = {"n": len(g), "mean_mae_change": float(gd.mean()), "lo95": float(np.quantile(gb, 0.025)), "hi95": float(np.quantile(gb, 0.975))}
    Path(out_path).write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    mode = sys.argv[1]
    outp = Path(sys.argv[-1])
    if outp.exists():
        sys.exit("output exists: this confirm run is spent")
    if mode == "p1":
        p1(sys.argv[2], str(outp))
    else:
        p2(*sys.argv[2:7], str(outp))

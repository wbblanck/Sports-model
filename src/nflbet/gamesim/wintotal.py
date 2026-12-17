"""Preseason win-total prior for the team factors (docs/gamesim_wintotal_prior_preregistration.md).

The baseline carries last season's final factor times r into the next season as the prior (teams.factors). Here the prior for a
season can instead come from that season's preseason win total (arm A), or from last season's factor plus the win total (arm B, B0).
No win-total file is stored in this repo (the upstream repo has no licence file); `load_win_totals` reads it from a path given at run time.
"""
from __future__ import annotations

import math

import numpy as np
import polars as pl

from . import teams as TM

KEYS = ["o" + f for f in list(TM.RATES) + list(TM.YARDS) + ["proe"]] + ["d" + f for f in list(TM.RATES) + list(TM.YARDS)]   # the 13 factors
FRANCHISE = {**TM.FRANCHISE, "WSH": "WAS"}
ELO_C = 0.479942          # logit coefficient from the nfelosrs config, taken from source and not verified (variant z')


def games_per_team(season: int) -> int:
    return 16 if season <= 2020 else 17      # a rule, not a count: the 2022 schedule file has 271 games (one cancelled)


def _am_to_prob(odds):
    o = np.asarray(odds, float)
    return np.where(o < 0, -o / (-o + 100.0), 100.0 / (o + 100.0))


def load_win_totals(path, teams_by_season: dict | None = None) -> pl.DataFrame:
    """Read the upstream win_totals.csv; map team codes to the repo's franchise codes; refuse a file that is not 32 distinct teams per season
    (equal to the schedule's teams when teams_by_season is given), has a null, or has a duplicate team-season."""
    wt = pl.read_csv(path)
    wt = wt.select(["season", "team", "line", "over_odds", "under_odds", "source", "source_date"]).with_columns(pl.col("team").replace(FRANCHISE))
    if wt.null_count().to_numpy().sum() > 0:
        raise ValueError("win totals: null value")
    if wt.height != wt.select("season", "team").unique().height:
        raise ValueError("win totals: duplicate team-season")
    for s in wt["season"].unique().to_list():
        t = set(wt.filter(pl.col("season") == s)["team"].to_list())
        if len(t) != 32 or (teams_by_season is not None and s in teams_by_season and t != teams_by_season[s]):
            raise ValueError(f"win totals: season {s} does not hold the 32 schedule teams")
    return wt


def z_values(wt: pl.DataFrame, variant: str = "z") -> dict:
    """{(season, team): value}: win total (variant z) or price-adjusted win total (variant zp), minus the league mean of that season,
    times 16 / games per team."""
    if variant not in ("z", "zp"):
        raise ValueError(variant)
    out = {}
    for s in sorted(wt["season"].unique().to_list()):
        w = wt.filter(pl.col("season") == s)
        line = w["line"].to_numpy().astype(float)
        if variant == "zp":
            po, pu = _am_to_prob(w["over_odds"].to_numpy()), _am_to_prob(w["under_odds"].to_numpy())
            p = np.clip(po / (po + pu), 1e-6, 1 - 1e-6)
            line = line + ELO_C * np.log(p / (1 - p))
        v = (line - line.mean()) * 16.0 / games_per_team(int(s))
        out.update({(int(s), t): float(x) for t, x in zip(w["team"].to_list(), v)})
    return out


def season_factors(gs: pl.DataFrame, lg: dict) -> dict:
    """Fs: {(season, team): {key: value}} from all regular-season games (weeks <= 18) of the season, unweighted, no prior."""
    opp = gs.select(*TM.KEYS, pl.col("team").alias("opp"), *[pl.col(c).alias("d_" + c) for c in
                    ("sack", "db", "scr", "nsdb", "int", "att", "comp", "natt", "comp_y", "run", "run_y")])
    x = gs.join(opp, on=[*TM.KEYS, "opp"], how="left").filter(pl.col("week") <= 18)
    out = {}
    for (s, t), g in x.group_by(["season", "team"]):
        d = {}
        for side, pre in (("o", ""), ("d", "d_")):
            for f, (a, b) in TM.RATES.items():
                n = float(g[pre + b].sum())
                d[side + f] = TM._lo(float(g[pre + a].sum()) / n if n > 0 else lg[f]) - TM._lo(lg[f])
            for f, (a, b) in TM.YARDS.items():
                n, y = float(g[pre + b].sum()), float(g[pre + a].sum())
                d[side + f] = math.log((y / n if n > 0 and y > 0 else lg[f]) / lg[f])
        pn = g["p_n"].to_numpy().astype(float)
        po, pe = g["p_obs"].to_numpy().astype(float), g["p_exp"].to_numpy().astype(float)
        m = pn > 0
        d["oproe"] = float(np.mean([TM._lo(a / n) - TM._lo(b / n) for a, b, n in zip(po[m], pe[m], pn[m])])) if m.any() else 0.0
        out[(int(s), t)] = d
    return out


def factors_with_prior(gs: pl.DataFrame, lg: dict, h: float, k: float, r: float, prior_by_season: dict | None = None):
    """teams.factors with an optional replacement prior. prior_by_season {season: {team: {key: value}}} replaces the carried prior
    (r x last season's final factor) of that season; a season or team missing from it, or a key missing, keeps the baseline rule (0 for a missing key
    of a given team, as teams.factors does for a team with no history). Returns (factor frame, {season: {team: end-of-season factors before r}})."""
    prior_by_season = prior_by_season or {}
    opp = gs.select(*TM.KEYS, pl.col("team").alias("opp"), *[pl.col(c).alias("d_" + c) for c in
                    ("sack", "db", "scr", "nsdb", "int", "att", "comp", "natt", "comp_y", "run", "run_y")])
    x = gs.join(opp, on=[*TM.KEYS, "opp"], how="left")
    rows, raw = [], {}
    prior: dict = {}
    for season in sorted(x["season"].unique().to_list()):
        s = x.filter(pl.col("season") == season)
        hist: dict = {}
        if season in prior_by_season:
            for t, v in prior_by_season[season].items():
                prior[t] = dict(v)

        def est(team):
            pr = prior.get(team, {})
            xs = hist.get(team, [])
            n = len(xs)
            w = np.array([0.5 ** ((n - 1 - i) / h) for i in range(n)]) if n else np.zeros(0)
            out = {}
            for side, pre in (("o", ""), ("d", "d_")):
                for f, (a, b) in TM.RATES.items():
                    num = sum(wi * g[pre + a] for wi, g in zip(w, xs))
                    den = sum(wi * g[pre + b] for wi, g in zip(w, xs))
                    p0 = 1 / (1 + math.exp(-(TM._lo(lg[f]) + pr.get(side + f, 0.0))))
                    kn = k * lg[f + "_n"]
                    out[side + f] = TM._lo((num + kn * p0) / (den + kn)) - TM._lo(lg[f])
                for f, (a, b) in TM.YARDS.items():
                    num = sum(wi * g[pre + a] for wi, g in zip(w, xs))
                    den = sum(wi * g[pre + b] for wi, g in zip(w, xs))
                    y0 = lg[f] * math.exp(pr.get(side + f, 0.0))
                    kn = k * lg[f + "_n"]
                    out[side + f] = math.log((num + kn * y0) / (den + kn) / lg[f])
            a_ = [(TM._lo(g["p_obs"] / g["p_n"]) - TM._lo(g["p_exp"] / g["p_n"])) if g["p_n"] else 0.0 for g in xs]
            out["oproe"] = (sum(wi * ai for wi, ai in zip(w, a_)) + k * pr.get("oproe", 0.0)) / (w.sum() + k)
            out["dproe"] = 0.0
            return out

        for week in sorted(s["week"].unique().to_list()):
            g = s.filter(pl.col("week") == week)
            pre = {t: est(t) for t in g["team"].to_list()}
            for row in g.iter_rows(named=True):
                rows.append({"season": season, "week": week, "game_id": row["game_id"], "team": row["team"], **pre[row["team"]]})
            for row in g.iter_rows(named=True):
                hist.setdefault(row["team"], []).append(row)
        raw[int(season)] = {t: est(t) for t in hist}
        prior = {t: {kk: r * v for kk, v in e.items()} for t, e in raw[int(season)].items()}
    return pl.DataFrame(rows), raw


def _design(rows, arm):
    cols = [np.ones(len(rows))]
    if arm in ("B", "B0"):
        cols.insert(0, np.array([r["f_last"] for r in rows]))
    cols.append(np.array([r["z"] for r in rows]))
    return np.column_stack(cols)


def build_rows(fs: dict, raw_base: dict, zv: dict, seasons) -> dict:
    """{key: list of {season, team, y, z, f_last}} for the seasons given (f_last = baseline end-of-previous-season factor, 0 if none)."""
    out = {k: [] for k in KEYS}
    for (s, t), d in fs.items():
        if s not in seasons or (s, t) not in zv:
            continue
        last = raw_base.get(s - 1, {}).get(t, {})
        for k in KEYS:
            out[k].append({"season": s, "team": t, "y": d[k], "z": zv[(s, t)], "f_last": last.get(k, 0.0)})
    return out


def fit(rows: dict, arm: str, r_fixed: float = 0.7) -> dict:
    """OLS per factor. arm A: (alpha, beta). arm B: (gamma, alpha, beta). arm B0: beta only, gamma fixed at r_fixed and alpha = 0
    (the target is y - r_fixed x f_last, regressed on z without an intercept, so the baseline is exactly beta = 0). Returns {key: {coef, se}}."""
    out = {}
    for k, rs in rows.items():
        y = np.array([r["y"] for r in rs])
        if arm == "B0":
            X = np.array([[r["z"]] for r in rs])
            y = y - r_fixed * np.array([r["f_last"] for r in rs])
        else:
            X = _design(rs, arm)
        coef, *_ = np.linalg.lstsq(X, y, rcond=None)
        res = y - X @ coef
        dof = max(len(y) - X.shape[1], 1)
        cov = (res @ res / dof) * np.linalg.pinv(X.T @ X)
        out[k] = {"coef": coef.tolist(), "se": np.sqrt(np.diag(cov)).tolist()}
    return out


def prior_from_fit(coefs: dict, arm: str, zv: dict, raw_base: dict, season: int, teams, r_fixed: float = 0.7) -> dict:
    """{team: {key: prior}} for one season."""
    out = {}
    for t in teams:
        last = raw_base.get(season - 1, {}).get(t, {})
        z = zv[(season, t)]
        p = {}
        for k in KEYS:
            c = coefs[k]["coef"]
            if arm == "A":
                p[k] = c[0] + c[1] * z
            elif arm == "B":
                p[k] = c[0] * last.get(k, 0.0) + c[1] + c[2] * z
            else:
                p[k] = r_fixed * last.get(k, 0.0) + c[0] * z
        p["dproe"] = 0.0
        out[t] = p
    return out

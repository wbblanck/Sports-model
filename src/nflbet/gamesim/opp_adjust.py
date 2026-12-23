"""Opponent-adjusted team factors (docs/gamesim_opp_adjust_preregistration.md, with Amendment 1).

Same output columns as `teams.factors`. For every earlier game used in a team's estimate, `lam` x the opponent's factor is taken out
(the opponent's defense factor for a team's offense factor, the opponent's offense factor for a team's defense factor):

  rates : solve  sum_i w_i [s_i - n_i sigmoid(c + o + lam d_i)] + kn [p0 - sigmoid(c + o)] = 0   for o (Newton)
  yards : o = log( [sum_i w_i y_i + kn lg e^pr] / [lg (sum_i w_i n_i e^{lam d_i} + kn)] )

With lam = 0 (or every d_i = 0) this is the existing closed form. proe has no defense factor and is not adjusted.

mode "seq":   d_i is the opponent's pre-game factor at game i (the value stored when that week was predicted).
mode "joint": d_i is the opponent's factor as of now; all teams are re-estimated together until the largest change is under 1e-6 (60 passes at most).
placebo:      the opponent's factor is replaced by that of another team that played in the same week (seeded permutation, never the team or its true opponent).
"""
from __future__ import annotations

import math

import numpy as np
import polars as pl

from . import teams as TM

RATE_F = list(TM.RATES)             # sack, scr, int, comp
YARD_F = list(TM.YARDS)             # ypc, ypr
RATE_A = [TM.RATES[f] for f in RATE_F]
YARD_A = [TM.YARDS[f] for f in YARD_F]
OPP_COLS = ("sack", "db", "scr", "nsdb", "int", "att", "comp", "natt", "comp_y", "run", "run_y")
NEWTON_TOL, NEWTON_MAX = 1e-9, 30
JOINT_TOL, JOINT_MAX = 1e-6, 60
PLACEBO_SEED = 11


def _sig(z):
    return 1.0 / (1.0 + np.exp(-z))


def _lo(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


class _Team:
    """Per team within a season: one row per game played so far."""
    __slots__ = ("RS", "RN", "YS", "YN", "PA", "opp", "week", "n")

    def __init__(self):
        self.RS, self.RN, self.YS, self.YN, self.PA, self.opp, self.week = [], [], [], [], [], [], []
        self.n = 0

    def add(self, row):
        rs = [row[a] for a, _ in RATE_A] + [row["d_" + a] for a, _ in RATE_A]
        rn = [row[b] for _, b in RATE_A] + [row["d_" + b] for _, b in RATE_A]
        ys = [row[a] for a, _ in YARD_A] + [row["d_" + a] for a, _ in YARD_A]
        yn = [row[b] for _, b in YARD_A] + [row["d_" + b] for _, b in YARD_A]
        self.RS.append(rs), self.RN.append(rn), self.YS.append(ys), self.YN.append(yn)
        self.PA.append((_lo(row["p_obs"] / row["p_n"]) - _lo(row["p_exp"] / row["p_n"])) if row["p_n"] else 0.0)
        self.opp.append(row["opp"]), self.week.append(row["week"])
        self.n += 1

    def arrays(self):
        f = lambda a: np.asarray(a, dtype=float).reshape(len(a), -1)
        return f(self.RS), f(self.RN), f(self.YS), f(self.YN), np.asarray(self.PA, dtype=float)


def _est(team: _Team, lg, h, k, r_pr, lam_r, lam_y, adj_r, adj_y, cs):
    """Pre-game factor vectors for one team. adj_r (G,8) and adj_y (G,4) are the opponents' factor values (before lam). Returns (x_r (8,), x_y (4,), proe_o)."""
    c_r, kn_r, c_y, kn_y, lgy = cs
    G = team.n
    RS, RN, YS, YN, PA = team.arrays() if G else (np.zeros((0, 8)), np.zeros((0, 8)), np.zeros((0, 4)), np.zeros((0, 4)), np.zeros(0))
    w = np.array([0.5 ** ((G - 1 - i) / h) for i in range(G)]) if G else np.zeros(0)
    pr_r, pr_y, pr_proe = r_pr
    p0 = _sig(c_r + pr_r)
    # rates: start from the unadjusted closed form, then Newton
    num, den = (w[:, None] * RS).sum(0), (w[:, None] * RN).sum(0)
    x = _lo((num + kn_r * p0) / (den + kn_r)) - c_r
    if G and np.any(lam_r != 0):
        L = lam_r[None, :] * adj_r
        for _ in range(NEWTON_MAX):
            s = _sig(c_r + x)
            z = _sig(c_r[None, :] + x[None, :] + L)
            F = (w[:, None] * (RS - RN * z)).sum(0) + kn_r * (p0 - s)
            dF = -(w[:, None] * RN * z * (1 - z)).sum(0) - kn_r * s * (1 - s)
            step = np.clip(F / dF, -3, 3)
            x = x - step
            if np.max(np.abs(step)) < NEWTON_TOL:
                break
    # yards
    e = np.exp(lam_y[None, :] * adj_y) if G else np.ones((0, 4))
    y = np.log((((w[:, None] * YS).sum(0)) + kn_y * lgy * np.exp(pr_y)) / (lgy * ((w[:, None] * YN * e).sum(0) + kn_y)))
    po = ((w * PA).sum() + k * pr_proe) / (w.sum() + k)
    return x, y, po


def _consts(lg, k):
    c_r = np.array([math.log(lg[f] / (1 - lg[f])) for f in RATE_F] * 2)
    kn_r = np.array([k * lg[f + "_n"] for f in RATE_F] * 2)
    lgy = np.array([lg[f] for f in YARD_F] * 2)
    kn_y = np.array([k * lg[f + "_n"] for f in YARD_F] * 2)
    return c_r, kn_r, np.log(lgy), kn_y, lgy


def _vec_to_names(x, y, po):
    d = {}
    for i, f in enumerate(RATE_F):
        d["o" + f], d["d" + f] = float(x[i]), float(x[4 + i])
    for i, f in enumerate(YARD_F):
        d["o" + f], d["d" + f] = float(y[i]), float(y[2 + i])
    d["oproe"], d["dproe"] = float(po), 0.0
    return d


def _adj_from_opps(team, opp_vecs):
    """opp_vecs: list over the team's games of (x_r, x_y) of that game's opponent. Returns adj_r (G,8), adj_y (G,4): own offense side sees the opponent's defense."""
    if not opp_vecs:
        return np.zeros((0, 8)), np.zeros((0, 4))
    ar = np.array([np.concatenate([xr[4:8], xr[0:4]]) for xr, _ in opp_vecs])
    ay = np.array([np.concatenate([xy[2:4], xy[0:2]]) for _, xy in opp_vecs])
    return ar, ay


def _placebo_week(teams_opp: dict, season: int, week: int) -> dict:
    """team -> another team that played this week, not itself and not its true opponent (seeded permutation)."""
    ts = sorted(teams_opp)
    rng = np.random.default_rng((PLACEBO_SEED, season, week))
    for _ in range(5000):
        p = rng.permutation(len(ts))
        if all(ts[p[i]] != ts[i] and ts[p[i]] != teams_opp[ts[i]] for i in range(len(ts))):
            return {ts[i]: ts[p[i]] for i in range(len(ts))}
    raise RuntimeError("no placebo permutation found")


def factors_adj(gs: pl.DataFrame, lg: dict, h: float, k: float, r: float, lam: dict | float, mode: str = "seq", placebo: bool = False,
                stats: dict | None = None, prior_by_season: dict | None = None) -> pl.DataFrame:
    """Pre-game opponent-adjusted factors for every team-game in gs (same columns and rows as teams.factors). lam: one value or {target: value}.
    prior_by_season {season: {team: {key: value}}} replaces the carried prior (r x last season's final factor) of that season, as in
    wintotal.factors_with_prior. stats, if given, also receives "raw" {season: {team: end-of-season factors before r}}."""
    assert mode in ("seq", "joint")
    names = RATE_F + YARD_F
    lamd = {t: float(lam) for t in names} if not isinstance(lam, dict) else {t: float(lam.get(t, 0.0)) for t in names}
    lam_r = np.array([lamd[f] for f in RATE_F] * 2)
    lam_y = np.array([lamd[f] for f in YARD_F] * 2)
    cs = _consts(lg, k)
    opp = gs.select(*TM.KEYS, pl.col("team").alias("opp"), *[pl.col(c).alias("d_" + c) for c in OPP_COLS])
    x = gs.join(opp, on=[*TM.KEYS, "opp"], how="left")
    rows, prior, passes, raw = [], {}, [], {}
    zr, zy = np.zeros(8), np.zeros(4)
    for season in sorted(x["season"].unique().to_list()):
        s = x.filter(pl.col("season") == season)
        hist: dict[str, _Team] = {}
        for t, v in (prior_by_season or {}).get(season, {}).items():
            prior[t] = dict(v)
        pregame: dict = {}       # (week, team) -> (x_r, x_y) at that game's prediction time (seq)

        def prior_of(t):
            pr = prior.get(t, {})
            return (np.array([pr.get("o" + f, 0.0) for f in RATE_F] + [pr.get("d" + f, 0.0) for f in RATE_F]),
                    np.array([pr.get("o" + f, 0.0) for f in YARD_F] + [pr.get("d" + f, 0.0) for f in YARD_F]),
                    pr.get("oproe", 0.0))

        def est_t(t, adjs):
            tm = hist.get(t) or _Team()
            ar, ay = adjs
            return _est(tm, lg, h, k, prior_of(t), lam_r, lam_y, ar, ay, cs)

        def seq_adj(t, week_of_pred):
            tm = hist.get(t)
            if tm is None:
                return np.zeros((0, 8)), np.zeros((0, 4))
            vecs = []
            for i in range(tm.n):
                o = tm.opp[i]
                if placebo:
                    o = pl_map[(tm.week[i], t)]
                vecs.append(pregame[(tm.week[i], o)])
            return _adj_from_opps(tm, vecs)

        def joint_solve(team_set):
            cur = {t: est_t(t, (np.zeros(((hist.get(t) or _Team()).n, 8)), np.zeros(((hist.get(t) or _Team()).n, 4)))) for t in team_set}
            n_pass = 0
            for n_pass in range(1, JOINT_MAX + 1):
                new, delta = {}, 0.0
                for t in team_set:
                    tm = hist.get(t)
                    vecs = []
                    if tm is not None:
                        for i in range(tm.n):
                            o = tm.opp[i]
                            if placebo:
                                o = pl_map[(tm.week[i], t)]
                            vecs.append((cur[o][0], cur[o][1]))
                    new[t] = est_t(t, _adj_from_opps(tm, vecs))
                    delta = max(delta, float(np.max(np.abs(new[t][0] - cur[t][0]))), float(np.max(np.abs(new[t][1] - cur[t][1]))))
                cur = new
                if delta < JOINT_TOL:
                    break
            passes.append((n_pass, delta))
            return cur

        pl_map: dict = {}
        if placebo:       # (week, team) -> placebo team, for every game of the season
            for wk in sorted(s["week"].unique().to_list()):
                g = s.filter(pl.col("week") == wk)
                m = _placebo_week(dict(zip(g["team"].to_list(), g["opp"].to_list())), season, wk)
                for t, o in m.items():
                    pl_map[(wk, t)] = o
        for week in sorted(s["week"].unique().to_list()):
            g = s.filter(pl.col("week") == week)
            teams = g["team"].to_list()
            if mode == "seq":
                pre = {t: est_t(t, seq_adj(t, week)) for t in teams}
                for t in teams:
                    pregame[(week, t)] = (pre[t][0], pre[t][1])
            else:
                pre = joint_solve(sorted(set(hist) | set(teams)))
            for row in g.iter_rows(named=True):
                rows.append({"season": season, "week": week, "game_id": row["game_id"], "team": row["team"], **_vec_to_names(*pre[row["team"]])})
            for row in g.iter_rows(named=True):
                hist.setdefault(row["team"], _Team()).add(row)
        # end of season: the estimate with all games becomes next season's prior
        if mode == "seq":
            end = {}
            for t in hist:
                tm = hist[t]
                vecs = [pregame[(tm.week[i], pl_map[(tm.week[i], t)] if placebo else tm.opp[i])] for i in range(tm.n)]
                end[t] = est_t(t, _adj_from_opps(tm, vecs))
        else:
            end = joint_solve(sorted(hist))
        raw[int(season)] = {t: _vec_to_names(*end[t]) for t in hist}
        prior = {t: {kk: r * v for kk, v in e.items()} for t, e in raw[int(season)].items()}
    if stats is not None:
        stats["joint_passes"], stats["raw"] = passes, raw
    return pl.DataFrame(rows)


# ------------------------------------------------------------------ statistics (6 adjustable targets; proe has no defense factor)
TARGETS6 = ["sack", "scr", "int", "comp", "ypc", "ypr"]
LAMBDA_GRID = [0.0, 0.25, 0.5, 0.75, 1.0]


def cluster_pct_interval6(new: pl.DataFrame, base: pl.DataFrame, seasons, tail: float, weeks=(2, 18), reps: int = 4000, seed: int = 7):
    """inputs_test.cluster_pct_interval restricted to the 6 adjustable targets: mean over targets of the percent change in loss (negative = new is better)."""
    keep = (new["season"].is_in(list(seasons)) & (new["week"] >= weeks[0]) & (new["week"] <= weeks[1])).to_numpy()
    cl = new["season"].to_numpy()[keep] * 100 + new["week"].to_numpy()[keep]
    ucl, inv = np.unique(cl, return_inverse=True)
    sn = np.stack([np.bincount(inv, weights=np.nan_to_num(new[t].to_numpy()[keep]), minlength=len(ucl)) for t in TARGETS6])
    sb = np.stack([np.bincount(inv, weights=np.nan_to_num(base[t].to_numpy()[keep]), minlength=len(ucl)) for t in TARGETS6])

    def pct(a, b):
        return 100.0 * (np.divide(a, b, out=np.ones_like(a, dtype=float), where=b > 0) - 1.0)

    pe = pct(sn.sum(1), sb.sum(1))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(ucl), (reps, len(ucl)))
    est = np.array([pct(sn[:, i].sum(1), sb[:, i].sum(1)) for i in idx])
    m = est.mean(1)
    return {"per_target": dict(zip(TARGETS6, pe.tolist())), "mean": float(pe.mean()), "interval": [float(np.quantile(m, tail)), float(np.quantile(m, 1 - tail))],
            "boot_se": float(m.std()),
            "p_two_sided": float(min(1.0, 2 * (min(int((m >= 0).sum()), int((m <= 0).sum())) + 1) / (reps + 1))),
            "per_target_interval": {t: [float(np.quantile(est[:, j], tail)), float(np.quantile(est[:, j], 1 - tail))] for j, t in enumerate(TARGETS6)}}

"""The starter's own numbers in the named-player game simulators (docs/qb_rates_preregistration.md). Research only.

Every version is an addition to the simulators' existing offense shift {(game_id, team): {rate: value}}, so no engine
code changes. Nothing live imports this.
"""
from __future__ import annotations

import math
from bisect import bisect_left

import numpy as np
import polars as pl

from . import league as L
from . import teams as TM

QB_RATES = {"int": ("int", "att"), "comp": ("comp", "natt"), "ypc": ("comp_y", "comp"), "sack": ("sack", "db"), "scr": ("scr", "nsdb")}
YARDS = ("ypc",)
GRID = (math.inf, 3200.0, 1600.0, 800.0, 400.0, 200.0, 100.0)          # strongest pull first (ties go to it)
MIX = (0.25, 0.5, 0.75)
IW_PULL, IW_MIN, LOW = 1600.0, 5000, 100
COUNTS = ("db", "sack", "scr", "int", "comp", "att", "natt", "nsdb", "comp_y", "comp_y2")


def lo(p: float) -> float:
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def sig(x: float) -> float:
    return 1 / (1 + math.exp(-x))


def link(f: str, v: float) -> float:
    return math.log(v) if f in YARDS else lo(v)


def passer_games(pbp: pl.DataFrame) -> pl.DataFrame:
    """One row per passer per team-game, counted as teams.game_stats counts them (a dropback's passer, else its runner)."""
    s = L.scrimmage(pbp).filter(~pl.col("is_pen")).filter(pl.col("is_db"))
    s = s.with_columns(pl.col("posteam").replace(TM.FRANCHISE).alias("team"),
                       pl.coalesce("passer_player_id", "rusher_player_id").alias("qb")).filter(pl.col("qb").is_not_null())
    sk = pl.col("sack").fill_null(0) == 1
    sc = (pl.col("qb_scramble").fill_null(0) == 1) & ~sk
    it = (pl.col("interception").fill_null(0) == 1) & ~sk & ~sc
    cp = (pl.col("complete_pass").fill_null(0) == 1) & ~sk & ~sc & ~it
    s = s.with_columns(sk.alias("sk"), sc.alias("sc"), it.alias("it"), cp.alias("cp"))
    g = s.group_by("season", "week", "game_id", "team", "qb").agg(
        pl.len().alias("db"), pl.col("sk").sum().alias("sack"), pl.col("sc").sum().alias("scr"), pl.col("it").sum().alias("int"),
        pl.col("cp").sum().alias("comp"), (~pl.col("sk") & ~pl.col("sc")).sum().alias("att"),
        pl.col("yards_gained").filter(pl.col("cp")).sum().alias("comp_y"),
        (pl.col("yards_gained").filter(pl.col("cp")) ** 2).sum().alias("comp_y2"))
    g = g.with_columns((pl.col("att") - pl.col("int")).alias("natt"), (pl.col("db") - pl.col("sack")).alias("nsdb"))
    return g.with_columns([pl.col(c).cast(pl.Float64) for c in COUNTS]).sort("season", "week", "game_id", "team", "qb")


def iw_games(pbp: pl.DataFrame, ftn: pl.DataFrame) -> pl.DataFrame:
    """Per passer per game: charted pass attempts and those marked interception-worthy."""
    s = L.scrimmage(pbp).filter(~pl.col("is_pen")).filter(
        pl.col("is_db"), pl.col("sack").fill_null(0) != 1, pl.col("qb_scramble").fill_null(0) != 1)
    f = ftn.select(pl.col("nflverse_game_id").alias("game_id"), pl.col("nflverse_play_id").cast(pl.Int64).alias("play_id"),
                   pl.col("is_interception_worthy").cast(pl.Float64).alias("iw"))
    s = s.with_columns(pl.col("play_id").cast(pl.Int64), pl.coalesce("passer_player_id", "rusher_player_id").alias("qb")) \
        .join(f, on=["game_id", "play_id"], how="inner").filter(pl.col("qb").is_not_null(), pl.col("iw").is_not_null())
    return s.group_by("season", "week", "game_id", "qb").agg(pl.col("iw").sum().alias("xw"), pl.len().cast(pl.Float64).alias("nw"))


class Passers:
    """Each passer's record strictly before a week (sw = season * 100 + week)."""

    def __init__(self, pg: pl.DataFrame, iw: pl.DataFrame | None, lg: dict, low_seasons=(2018, 2019, 2020, 2021)):
        self.lg = lg
        self.by: dict = {}
        for q, grp in pg.sort("season", "week").group_by("qb", maintain_order=True):
            sws = (grp["season"] * 100 + grp["week"]).to_list()
            cum = {c: np.r_[0.0, np.cumsum(grp[c].to_numpy())] for c in COUNTS}
            self.by[q[0]] = (sws, cum)
        # what passers with fewer than LOW earlier throws did, in the seasons before any scored one
        tot = {f: [0.0, 0.0] for f in QB_RATES}
        for r in pg.filter(pl.col("season").is_in(list(low_seasons))).iter_rows(named=True):
            if self.before(r["qb"], r["season"] * 100 + r["week"], "att") < LOW:
                for f, (a, b) in QB_RATES.items():
                    tot[f][0] += r[a]
                    tot[f][1] += r[b]
        self.low = {f: (tot[f][0] / tot[f][1] if tot[f][1] else lg[f]) for f in QB_RATES}
        self.iw_by: dict = {}
        self.iw_sw, self.iw_x, self.iw_n = [], np.zeros(1), np.zeros(1)
        if iw is not None and iw.height:
            iw = iw.with_columns((pl.col("season") * 100 + pl.col("week")).alias("sw")).sort("sw")
            for q, grp in iw.group_by("qb", maintain_order=True):
                self.iw_by[q[0]] = (grp["sw"].to_list(), np.r_[0.0, np.cumsum(grp["xw"].to_numpy())],
                                    np.r_[0.0, np.cumsum(grp["nw"].to_numpy())])
            self.iw_sw = iw["sw"].to_list()
            self.iw_x = np.r_[0.0, np.cumsum(iw["xw"].to_numpy())]
            self.iw_n = np.r_[0.0, np.cumsum(iw["nw"].to_numpy())]

    def before(self, q: str, sw: int, col: str) -> float:
        if q not in self.by:
            return 0.0
        sws, cum = self.by[q]
        return float(cum[col][bisect_left(sws, sw)])

    def rate(self, q: str, sw: int, f: str, m: float) -> float:
        a, b = QB_RATES[f]
        p0 = self.lg[f] if self.before(q, sw, "att") >= LOW else self.low[f]
        if math.isinf(m):
            return p0
        return (self.before(q, sw, a) + m * p0) / (self.before(q, sw, b) + m)

    def iw_rate(self, q: str, sw: int) -> float:
        """Interception chance from his interception-worthy rate; the league's rate until enough is charted."""
        i = bisect_left(self.iw_sw, sw)
        if self.iw_n[i] < IW_MIN:
            return self.lg["int"]
        lamw = self.iw_x[i] / self.iw_n[i]
        x = n = 0.0
        if q in self.iw_by:
            sws, cx, cn = self.iw_by[q]
            j = bisect_left(sws, sw)
            x, n = cx[j], cn[j]
        return self.lg["int"] * ((x + IW_PULL * lamw) / (n + IW_PULL)) / lamw


def compose(gs: pl.DataFrame, pg: pl.DataFrame, lg: dict, h: float, k: float, r: float) -> dict:
    """teams.factors rebuilt for the five rates, keeping who threw.

    {(game_id, team): {f: (U as a rate, T tries behind U, {passer: weight})}}. U matches teams.factors exactly. The weights are
    the throws inside U: this season's by recency, plus last season's passers in the carried-over part (k x r tries)."""
    who: dict = {}
    for row in pg.iter_rows(named=True):
        who.setdefault((row["game_id"], row["team"]), []).append(row)
    out: dict = {}
    prior: dict = {}
    for season in sorted(gs["season"].unique().to_list()):
        s = gs.filter(pl.col("season") == season)
        hist: dict = {}

        def est(team):
            pr = prior.get(team, {})
            xs = hist.get(team, [])
            n = len(xs)
            w = [0.5 ** ((n - 1 - i) / h) for i in range(n)]
            res = {}
            for f, (a, b) in QB_RATES.items():
                prior_o, prior_comp = pr.get(f, (0.0, {}))
                num = sum(wi * g[a] for wi, g in zip(w, xs))
                den = sum(wi * g[b] for wi, g in zip(w, xs))
                kn = k * lg[f + "_n"]
                if f in YARDS:
                    u = (num + kn * lg[f] * math.exp(prior_o)) / (den + kn)
                else:
                    u = (num + kn * sig(lo(lg[f]) + prior_o)) / (den + kn)
                comp: dict = {}
                for wi, g in zip(w, xs):
                    for p in who.get((g["game_id"], team), []):
                        if p[b]:
                            comp[p["qb"]] = comp.get(p["qb"], 0.0) + wi * p[b]
                tot = sum(prior_comp.values())
                if tot:
                    for q, v in prior_comp.items():
                        comp[q] = comp.get(q, 0.0) + kn * r * v / tot
                res[f] = (u, den + kn, comp)
            return res

        for week in sorted(s["week"].unique().to_list()):
            g = s.filter(pl.col("week") == week)
            pre = {t: est(t) for t in g["team"].to_list()}
            for row in g.iter_rows(named=True):
                out[(row["game_id"], row["team"])] = pre[row["team"]]
            for row in g.iter_rows(named=True):
                hist.setdefault(row["team"], []).append(row)
        ends = {t: est(t) for t in hist}                  # every season-end number reads last season's, so finish them first
        prior = {t: {f: (r * (link(f, end[f][0]) - link(f, lg[f])), end[f][2]) for f in QB_RATES} for t, end in ends.items()}
    return out


def mean_of(comp: dict, value) -> float | None:
    tot = sum(comp.values())
    return sum(w * value(q) for q, w in comp.items()) / tot if tot else None


def choices(f: str) -> list[dict]:
    """Every choice for a rate, in tie-break order."""
    out = [{"form": "leave"}]
    for m in GRID:
        out.append({"form": "own", "m": m})
        out.append({"form": "corr", "m": m})
        out += [{"form": "mix", "m": m, "w": w} for w in MIX]
    if f == "int":
        out += [{"form": "iw_own"}, {"form": "iw_corr"}] + [{"form": "iw_mix", "w": w} for w in MIX]
    return out


def delta(c: dict, f: str, ps: Passers, sw: int, starter: str, cell: tuple) -> float:
    """What the choice adds to the offense shift (log-odds; log yards for ypc)."""
    u, _, comp = cell
    form = c["form"]
    if form == "leave":
        return 0.0
    iw = form.startswith("iw")
    value = (lambda q: ps.iw_rate(q, sw)) if iw else (lambda q: ps.rate(q, sw, f, c["m"]))
    mine = link(f, value(starter))
    if form.endswith("corr"):
        base = mean_of(comp, value)
        return 0.0 if base is None else mine - link(f, base)
    return c.get("w", 1.0) * (mine - link(f, u))


def pulled_delta(m: float, f: str, lg: dict, cell: tuple) -> float:
    u, t, _ = cell
    if m == 0:
        return 0.0
    v = lg[f] if math.isinf(m) else (u * t + m * lg[f]) / (t + m)
    return link(f, v) - link(f, u)


def shift_for(base: dict, qbd: dict, coefs: dict, adds: dict, drop: set) -> dict:
    """base personnel shift, with the quarterback term removed for rates in `drop`, plus adds {(game, team): {rate: value}}."""
    out = {key: dict(v) for key, v in base.items()}
    for key, row in adds.items():
        if key not in out:
            continue
        for f, v in row.items():
            q = coefs.get(f, {}).get("qb_delta", 0.0) * qbd[key] if f in drop else 0.0
            out[key][f] = out[key].get(f, 0.0) - q + v
    return out


def play_loss(f: str, eta: float, row: dict) -> float:
    """Summed error over one passer-game: log loss for a rate, squared yards error over completions for ypc."""
    a, b = QB_RATES[f]
    n, x = row[b], row[a]
    if f in YARDS:
        mu = math.exp(eta)
        return row["comp_y2"] - 2 * mu * x + n * mu * mu
    p = min(max(sig(eta), 1e-9), 1 - 1e-9)
    return -(x * math.log(p) + (n - x) * math.log(1 - p))


def crps(samples: np.ndarray, y: float) -> float:
    """E|X - y| - E|X - X'| / 2 for the empirical distribution of samples."""
    s = np.sort(np.asarray(samples, float))
    n = len(s)
    return float(np.abs(s - y).mean() - ((2 * np.arange(n) - n + 1) * s).sum() / (n * n))


def int_log_loss(samples: np.ndarray, y: float) -> float:
    """Log loss of the chance of at least one interception, kept half a simulation from 0 and 1."""
    n = len(samples)
    p = min(max(float((samples >= 1).mean()), 0.5 / n), 1 - 0.5 / n)
    return -math.log(p if y >= 1 else 1 - p)

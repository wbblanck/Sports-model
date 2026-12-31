"""Coverage groups for the game simulator (docs/gamesim_shells_preregistration.md, Amendment 1).

Piece P moves target shares, catch rates and yards per catch between a team's receivers; piece T moves the offense's completion,
sack and interception odds and its yards per completion. Both are input changes: the engine and every frozen setting are untouched.

Every split is counts against what was expected in the same down-and-distance situations, scaled to the player's or offense's own
rate in the same game, so the situation, the quarterback and the opponent drop out. Only games before the one simulated count.
"""
from __future__ import annotations

import math

import numpy as np
import polars as pl

from . import league as L
from .teams import FRANCHISE

TYPES = ("COVER_0", "COVER_1", "2_MAN", "COVER_2", "COVER_3", "COVER_4", "COVER_6")
TABLE_COLS = ("cov0", "cov1", "cov2man", "cov2", "cov3", "cov4", "cov6")        # Will's table, in the order of TYPES
T, S = len(TYPES), 5                                         # types; down-and-distance situations
GROUPS = {"man_zone": (0, 0, 0, 1, 1, 1, 1), "closed_open": (0, 0, 1, 1, 0, 1, 1), "three": (0, 0, 0, 2, 1, 2, 2)}
H, R, KG = 8.0, 0.7, 8.0                                     # half-life in games, weight per season back, prior games for a defense
N_GAMES = 16                                                 # receiver window
K_POS = 50.0                                                 # expected targets that pull a position's ratio toward 1
STATS = ("comp", "sack", "int", "ypc")
P0 = {"comp": 0.655, "sack": 0.061, "int": 0.023}            # league rates of gamesim_constants.json, to turn a ratio into log-odds


def grouping(name: str) -> np.ndarray:
    """(T, groups) indicator matrix."""
    g = np.array(GROUPS[name])
    return (g[:, None] == np.arange(g.max() + 1)[None]).astype(float)


def labeled(pbp: pl.DataFrame, part: pl.DataFrame) -> pl.DataFrame:
    """Dropbacks (no penalty plays) labeled with one of the seven types: `cov` = its index, `sit` = down and distance."""
    d = L.scrimmage(pbp).filter(~pl.col("is_pen"), pl.col("is_db")).with_columns(
        pl.col("posteam").replace(FRANCHISE), pl.col("defteam").replace(FRANCHISE))
    p = part.select(pl.col("nflverse_game_id").alias("game_id"), pl.col("play_id").cast(d["play_id"].dtype),
                    pl.col("defense_coverage_type").replace_strict({t: i for i, t in enumerate(TYPES)}, default=None,
                                                                  return_dtype=pl.Int64).alias("cov"))
    d = d.join(p, on=["game_id", "play_id"], how="left").filter(pl.col("cov").is_not_null())
    return outcomes(d)


def outcomes(d: pl.DataFrame) -> pl.DataFrame:
    """Outcome flags on dropbacks, defined as the simulator counts them (teams.game_stats)."""
    sk = pl.col("sack").fill_null(0) == 1
    sc = (pl.col("qb_scramble").fill_null(0) == 1) & ~sk
    it = (pl.col("interception").fill_null(0) == 1) & ~sk & ~sc
    cp = (pl.col("complete_pass").fill_null(0) == 1) & ~sk & ~sc & ~it
    late, togo = pl.col("down") >= 3, pl.col("ydstogo")
    sit = pl.when(~late & (togo <= 6)).then(0).when(~late).then(1).when(togo <= 3).then(2).when(togo <= 6).then(3).otherwise(4)
    return d.with_columns(sk.alias("sk"), sc.alias("sc"), it.alias("it"), cp.alias("cp"), sit.alias("sit")).with_columns(
        (~pl.col("sk") & ~pl.col("sc")).alias("att"), (~pl.col("sk") & ~pl.col("sc") & ~pl.col("it")).alias("natt"),
        pl.lit(True).alias("db"), pl.when(pl.col("cp")).then(pl.col("yards_gained")).otherwise(0.0).alias("cy"))


def _grid(sit, cov, w=None) -> np.ndarray:
    return np.bincount(sit * T + cov, weights=w, minlength=S * T).reshape(S, T).astype(float)


def _expected(trials: np.ndarray, by_sit: np.ndarray, total: float) -> np.ndarray:
    """Expected successes by type when only the situation matters, scaled to the game's own total."""
    e = (trials * by_sit[:, None]).sum(0)
    return e * total / e.sum() if e.sum() > 0 else np.zeros(T)


def _rate(num: np.ndarray, den: np.ndarray) -> np.ndarray:
    return (num + 1e-9) / (den + 1e-6)


def ledger(lab: pl.DataFrame, pos: dict) -> dict:
    """Observed and expected counts by type, game by game. League situation rates are the season's to date, that week included.
    {"weeks": [...], (season, week): {"def": {team: (O, E)}, "off": {(team): {stat: (O, E)}}, "rec": {pid: {"t","c","y": (O, E)}},
    "league": type shares to date}}."""
    d = lab.select("season", "week", "game_id", "posteam", "defteam", "receiver_player_id", "sit", "cov", "sk", "it", "cp", "att",
                   "natt", "cy").sort("season", "week", "game_id", maintain_order=True)
    out: dict = {"weeks": []}
    run, season_now = {}, None
    for (season, week), w in d.group_by(["season", "week"], maintain_order=True):
        if season != season_now:
            run = {k: np.zeros((S, T)) for k in ("db", "sk", "it", "cp", "att", "natt", "cy")} | {"pos": {}}
            season_now = season
        a = {c: w[c].to_numpy() for c in ("sit", "cov")}
        f = {c: w[c].to_numpy().astype(float) for c in ("sk", "it", "cp", "att", "natt", "cy")}
        for c in f:
            run[c] += _grid(a["sit"], a["cov"], f[c])
        run["db"] += _grid(a["sit"], a["cov"])
        tg = w.filter(pl.col("att"), pl.col("receiver_player_id").is_not_null()).with_columns(
            pl.col("receiver_player_id").replace_strict(pos, default="WR", return_dtype=pl.Utf8).alias("pos"))
        for (p,), x in tg.group_by("pos"):
            run["pos"].setdefault(p, np.zeros(S))
            run["pos"][p] += np.bincount(x["sit"].to_numpy(), minlength=S)
        bys = {c: run[c].sum(1) for c in ("db", "sk", "it", "cp", "att", "natt", "cy")}
        rates = {"comp": _rate(bys["cp"], bys["natt"]), "sack": _rate(bys["sk"], bys["db"]), "int": _rate(bys["it"], bys["att"]),
                 "ypc": _rate(bys["cy"], bys["cp"])}
        type_by_sit = run["db"] / np.maximum(run["db"].sum(1, keepdims=True), 1)
        all_t = sum(run["pos"].values())
        pos_sit = {p: _rate(v / v.sum(), all_t / all_t.sum()) for p, v in run["pos"].items()}
        cell = {"def": {}, "off": {}, "rec": {}, "league": run["db"].sum(0) / run["db"].sum()}
        for (off, dfn), x in w.group_by(["posteam", "defteam"]):
            sit, cov = x["sit"].to_numpy(), x["cov"].to_numpy()
            g = {c: _grid(sit, cov, x[c].to_numpy().astype(float)) for c in ("sk", "it", "cp", "att", "natt", "cy")} | {"db": _grid(sit, cov)}
            cell["def"][dfn] = (g["db"].sum(0), (g["db"].sum(1)[:, None] * type_by_sit).sum(0))
            cell["off"][off] = {s: (g[n].sum(0), _expected(g[t], rates[s], g[n].sum()))
                                for s, n, t in (("comp", "cp", "natt"), ("sack", "sk", "db"), ("int", "it", "att"), ("ypc", "cy", "cp"))}
        for (off,), x in tg.group_by("posteam"):
            team = _grid(x["sit"].to_numpy(), x["cov"].to_numpy())
            for (pid, p), z in x.group_by(["receiver_player_id", "pos"]):
                sit, cov = z["sit"].to_numpy(), z["cov"].to_numpy()
                t, c, y = _grid(sit, cov), _grid(sit, cov, z["cp"].to_numpy().astype(float)), _grid(sit, cov, z["cy"].to_numpy().astype(float))
                cell["rec"][pid] = {"team": off, "pos": p, "t": (t.sum(0), _expected(team, pos_sit[p], t.sum())),
                                    "c": (c.sum(0), _expected(t, rates["comp"], c.sum())), "y": (y.sum(0), _expected(c, rates["ypc"], y.sum()))}
        out["weeks"].append((season, week))
        out[(season, week)] = cell
    return out


def states(led: dict, targets: list[tuple]) -> dict:
    """What was known before each (season, week) in `targets`: weighted defense and offense sums, receiver sums over their last
    N_GAMES games, position sums, and the league's type shares (the season's to date, else last season's)."""
    out = {}
    hd: dict = {}
    ho: dict = {}
    hr: dict = {}
    ps: dict = {}
    league = np.full(T, 1 / T)
    for sw in sorted(set(led["weeks"]) | set(targets)):
        if sw in targets:
            season = sw[0]

            def wsum(h, i):
                n = len(h)
                w = [0.5 ** ((n - 1 - j) / H) * R ** (season - h[j][0]) for j in range(n)]
                return sum(wj * x[1][i] for wj, x in zip(w, h))
            db = [o.sum() for h in hd.values() for _, (o, _e) in h[-4:]]
            out[sw] = {"league": league.copy(), "mean_db": float(np.mean(db)) if db else 1.0,
                       "def": {t: (wsum(h, 0), wsum(h, 1)) for t, h in hd.items()},
                       "off": {t: {s: tuple(wsum([(y, v[s]) for y, v in h], i) for i in (0, 1)) for s in STATS} for t, h in ho.items()},
                       "rec": {p: {"pos": h[-1]["pos"], **{k: tuple(sum(x[k][i] for x in h[-N_GAMES:]) for i in (0, 1)) for k in "tcy"}} for p, h in hr.items()},
                       "pos": {p: {k: (v[k][0].copy(), v[k][1].copy()) for k in "tcy"} for p, v in ps.items()}}
        if sw in led:
            c = led[sw]
            league = c["league"]
            for t, v in c["def"].items():
                hd.setdefault(t, []).append((sw[0], v))
            for t, v in c["off"].items():
                ho.setdefault(t, []).append((sw[0], v))
            for p, v in c["rec"].items():
                hr.setdefault(p, []).append(v)
                q = ps.setdefault(v["pos"], {k: (np.zeros(T), np.zeros(T)) for k in "tcy"})
                for k in "tcy":
                    q[k][0][:] += v[k][0]
                    q[k][1][:] += v[k][1]
    return out


def mixes(st: dict, G: np.ndarray) -> tuple[dict, np.ndarray]:
    """({defense: expected share of each group}, the mean over all defenses)."""
    lg = st["league"] @ G
    pull = KG * st["mean_db"] * lg
    m = {}
    for t, (o, e) in st["def"].items():
        v = lg * (o @ G + pull) / (e @ G + pull)
        m[t] = v / v.sum()
    return m, (np.mean(list(m.values()), axis=0) if m else lg)


def _ratio(o, e, pull, center):
    return (o + pull * center) / (e + pull)


def receiver_ratios(st: dict, pid: str, G: np.ndarray, k, use_pos: bool = True, pos: str | None = None) -> dict:
    """{"t","c","y": ratio by group} for a receiver: his own counts pulled toward his position's ratio with k expected events
    spread over the groups (k = inf: position only; a dict gives one k for each of t, c, y). Yards are pulled in units of k
    catches' yards."""
    ks = k if isinstance(k, dict) else dict.fromkeys("tcy", k)
    lg = st["league"] @ G
    r = st["rec"].get(pid)
    pos = r["pos"] if r else pos
    out = {}
    for x, unit in (("t", 1.0), ("c", 1.0), ("y", 11.3)):
        center = np.ones(G.shape[1])
        if use_pos and pos in st["pos"]:
            o, e = st["pos"][pos][x]
            center = _ratio(o @ G, e @ G, K_POS * unit * lg, 1.0)
        out[x] = center if r is None or math.isinf(ks[x]) else _ratio(r[x][0] @ G, r[x][1] @ G, ks[x] * unit * lg, center)
    return out


def multipliers(m: np.ndarray, lg: np.ndarray, r: dict) -> tuple[float, float, float]:
    """Target share, catch rate and yards per catch against mix m relative to the league's mix."""
    def chain(q):
        a = q * r["t"]
        b = a * r["c"]
        return a.sum(), b.sum() / a.sum(), (b * r["y"]).sum() / b.sum()
    x, y = chain(m), chain(lg)
    return tuple(p / q for p, q in zip(x, y))


def team_shift(st: dict, off: str, m: np.ndarray, lg_mix: np.ndarray, G: np.ndarray, k: float) -> dict:
    """Piece T: {stat: shift} for the simulator's inputs. k = pseudo-dropbacks spread over the groups."""
    h = st["off"].get(off)
    if h is None:
        return dict.fromkeys(STATS, 0.0)
    lg = st["league"] @ G
    per_db = {"comp": 0.58, "sack": P0["sack"], "int": 0.021, "ypc": 6.5}       # expected events per dropback, for the pull only
    out = {}
    for s in STATS:
        r = _ratio(h[s][0] @ G, h[s][1] @ G, k * per_db[s] * lg, 1.0)
        v = math.log((m * r).sum() / (lg_mix * r).sum())
        out[s] = v if s == "ypc" else v / (1 - P0[s])
    return out


def move_roster(r: dict, mult: dict, catches: bool, yards: bool) -> dict:
    """A player-engine roster with each receiver's multipliers applied; the team's completion rate and yards per completion stay."""
    m = np.array([mult.get(p, (1.0, 1.0, 1.0)) for p in r["rec_ids"]])
    ts = r["ts"] * m[:, 0]
    ts = ts / ts.sum()
    p = 1 / (1 + np.exp(-(r["cshift"] + math.log(P0["comp"] / (1 - P0["comp"])))))
    cs = r["cshift"] + (np.log(m[:, 1]) / (1 - p) if catches else 0.0)
    cs = cs - (ts * cs).sum()
    p2 = 1 / (1 + np.exp(-(cs + math.log(P0["comp"] / (1 - P0["comp"])))))
    ys = r["yscale"] * (m[:, 2] if yards else 1.0)
    before = (r["ts"] * p * r["yscale"]).sum() / (r["ts"] * p).sum()
    return dict(r, ts=ts, cshift=cs, yscale=ys * before / ((ts * p2 * ys).sum() / (ts * p2).sum()))


def table_mix(rows: pl.DataFrame, G: np.ndarray) -> tuple[dict, np.ndarray]:
    """Will's table (one window): each defense's listed shares scaled to sum to 1 and grouped, and the 32-team mean."""
    m = {}
    for r in rows.iter_rows(named=True):
        v = np.array([r[c] for c in TABLE_COLS], float)
        m[r["team"]] = v / v.sum() @ G
    return m, np.mean(list(m.values()), axis=0)

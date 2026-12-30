"""Seven coverage types for the game simulator (docs/gamesim_shells_preregistration.md).

The layer is an input shift, so the engine and every frozen configuration are untouched:
    shift of an offense in a game = sum over types s of (m(s) - league m(s)) * d(s)
m = the defense's mix of the types, d = the offense's result against type s minus its overall result. Receivers get a target
share and a yards multiplier from the same mix. Only games before the one simulated count.
"""
from __future__ import annotations

import math

import numpy as np
import polars as pl

from . import league as L
from .teams import FRANCHISE

TYPES = ("COVER_0", "COVER_1", "2_MAN", "COVER_2", "COVER_3", "COVER_4", "COVER_6")
TABLE_COLS = ("cov0", "cov1", "cov2man", "cov2", "cov3", "cov4", "cov6")        # Will's table, in the order of TYPES
T = len(TYPES)
H, R, KG = 8.0, 0.7, 8.0                                     # half-life in games, weight per season back, prior games
RATES = {"comp": ("cp", "natt"), "int": ("it", "att"), "sack": ("sk", "db"), "ypc": ("cy", "cp")}
COUNTS = ("cp", "natt", "it", "att", "sk", "db", "cy")


def labeled(pbp: pl.DataFrame, part: pl.DataFrame) -> pl.DataFrame:
    """Dropbacks (no penalty plays) labeled with one of the seven types: one row per play, column `cov` = its index."""
    d = L.scrimmage(pbp).filter(~pl.col("is_pen"), pl.col("is_db")).with_columns(
        pl.col("posteam").replace(FRANCHISE), pl.col("defteam").replace(FRANCHISE))
    p = part.select(pl.col("nflverse_game_id").alias("game_id"), pl.col("play_id").cast(d["play_id"].dtype),
                    pl.col("defense_coverage_type").replace_strict({t: i for i, t in enumerate(TYPES)}, default=None,
                                                                  return_dtype=pl.Int64).alias("cov"))
    d = d.join(p, on=["game_id", "play_id"], how="left").filter(pl.col("cov").is_not_null())
    sk = pl.col("sack").fill_null(0) == 1
    sc = (pl.col("qb_scramble").fill_null(0) == 1) & ~sk
    it = (pl.col("interception").fill_null(0) == 1) & ~sk & ~sc
    cp = (pl.col("complete_pass").fill_null(0) == 1) & ~sk & ~sc & ~it
    return d.with_columns(sk.alias("sk"), sc.alias("sc"), it.alias("it"), cp.alias("cp")).with_columns(
        (~pl.col("sk") & ~pl.col("sc")).alias("att"), (~pl.col("sk") & ~pl.col("sc") & ~pl.col("it")).alias("natt"),
        pl.lit(True).alias("db"), pl.when(pl.col("cp")).then(pl.col("yards_gained")).otherwise(0.0).alias("cy"))


def team_games(lab: pl.DataFrame) -> pl.DataFrame:
    """Per team-game (offense rows): each count for each type, columns like cp_0 .. cy_6."""
    agg = [pl.col(c).cast(pl.Float64).filter(pl.col("cov") == i).sum().alias(f"{c}_{i}") for c in COUNTS for i in range(T)]
    return lab.group_by("season", "week", "game_id", "posteam", "defteam").agg(*agg).sort("season", "week", "game_id", "posteam")


def _w(seasons_back: np.ndarray, games_ago: np.ndarray) -> np.ndarray:
    return 0.5 ** (games_ago / H) * R ** seasons_back


def _lo(p: float) -> float:
    p = min(max(p, 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


def _arr(rows: list[dict]) -> dict:
    return {c: np.array([[r[f"{c}_{i}"] for i in range(T)] for r in rows], float) for c in COUNTS} | {
        "season": np.array([r["season"] for r in rows], float)}


def _weighted(h: dict, season: int) -> dict:
    """Recency-weighted sum of a team's earlier games (oldest first): {count: array (T,)}."""
    n = len(h["season"])
    w = _w(season - h["season"], np.arange(n)[::-1].astype(float))
    return {c: (w[:, None] * h[c]).sum(0) for c in COUNTS}


def mix(history: dict | None, season: int, prior: np.ndarray, mean_db: float) -> np.ndarray:
    """A defense's share of each type: its weighted dropbacks plus KG games at the prior mix."""
    num = _weighted(history, season)["db"] if history else np.zeros(T)
    m = num + KG * mean_db * prior
    return m / m.sum()


def splits(history: dict | None, season: int, k: float, per_db: dict) -> dict:
    """An offense's deviation on each rate against each type, shrunk with k pseudo-dropbacks to its own overall rate."""
    out = {f: np.zeros(T) for f in RATES}
    if not history:
        return out
    s = _weighted(history, season)
    for f, (a, b) in RATES.items():
        num, den = s[a], s[b]
        if den.sum() <= 0:
            continue
        ov = num.sum() / den.sum()
        rate = (num + k * per_db[f] * ov) / (den + k * per_db[f])
        for i in range(T):
            out[f][i] = math.log(max(rate[i], 1e-3) / max(ov, 1e-3)) if f == "ypc" else _lo(rate[i]) - _lo(ov)
    return out


def shift_of(m: np.ndarray, league: np.ndarray, d: dict) -> dict:
    return {f: float(((m - league) * d[f]).sum()) for f in RATES}


def _per_db(rows: list[dict]) -> tuple[float, dict]:
    tot = {c: sum(r[f"{c}_{i}"] for r in rows for i in range(T)) for c in COUNTS}
    db = tot["db"]
    return db / len(rows), {"comp": tot["att"] / db, "int": tot["att"] / db, "sack": 1.0, "ypc": tot["cp"] / db}


def history_before(tg: pl.DataFrame, season: int) -> tuple[dict, dict]:
    """(offense, defense) histories from every game of seasons before `season`."""
    ho, hd = {}, {}
    for r in tg.filter(pl.col("season") < season).to_dicts():
        ho.setdefault(r["posteam"], []).append(r)
        hd.setdefault(r["defteam"], []).append(r)
    return {t: _arr(v) for t, v in ho.items()}, {t: _arr(v) for t, v in hd.items()}


def pregame(tg: pl.DataFrame, ks: list[float], upcoming: list[tuple] | None = None) -> dict:
    """Pre-game defense mix, league mix and offense splits for every team-game in tg (and `upcoming`:
    (season, week, game_id, offense, defense)). Returns
    {"mix": {(game_id, offense): (m, league m)}, "shift": {k: {(game_id, offense): {rate: value}}}}."""
    rows = tg.to_dicts()
    todo = {}
    for r in rows:
        todo.setdefault((r["season"], r["week"]), {"played": [], "games": []})["played"].append(r)
        todo[(r["season"], r["week"])]["games"].append((r["game_id"], r["posteam"], r["defteam"]))
    for s, w, gid, off, dfn in upcoming or []:
        cell = todo.setdefault((s, w), {"played": [], "games": []})
        if (gid, off, dfn) not in cell["games"]:
            cell["games"].append((gid, off, dfn))
    teams = sorted({r["defteam"] for r in rows})
    first = min(s for s, _ in todo)
    by_season = {}
    for r in rows:
        by_season.setdefault(r["season"], np.zeros(T))
        by_season[r["season"]] += [r[f"db_{i}"] for i in range(T)]
    seen = np.zeros(T)                  # the first labeled season only: league mix from its earlier weeks
    ho, hd = {}, {}
    past: list[dict] = []               # games of earlier weeks: the only source of the dropbacks-per-game constants
    out_m, out_s = {}, {k: {} for k in ks}
    for season, week in sorted(todo):
        mean_db, per_db = _per_db(past) if past else (1.0, dict.fromkeys(RATES, 1.0))   # no history: nothing to shrink
        if season == first:
            prior = seen / seen.sum() if seen.sum() else np.full(T, 1 / T)
        else:
            tot = sum(v for s, v in by_season.items() if s < season)
            prior = tot / tot.sum()
        arr_d = {t: _arr(hd[t]) if t in hd else None for t in teams}
        mixes = {t: mix(arr_d[t], season, prior, mean_db) for t in teams}
        league = np.mean(list(mixes.values()), axis=0)
        cache = {}
        for gid, off, dfn in todo[(season, week)]["games"]:
            m = mixes.get(dfn, prior)
            out_m[(gid, off)] = (m, league)
            if off not in cache:
                h = _arr(ho[off]) if off in ho else None
                cache[off] = {k: splits(h, season, k, per_db) for k in ks}
            for k in ks:
                out_s[k][(gid, off)] = shift_of(m, league, cache[off][k])
        for r in todo[(season, week)]["played"]:
            ho.setdefault(r["posteam"], []).append(r)
            hd.setdefault(r["defteam"], []).append(r)
            if season == first:
                seen += [r[f"db_{i}"] for i in range(T)]
        past += todo[(season, week)]["played"]
    return {"mix": out_m, "shift": out_s}


def table_mix(rows: pl.DataFrame) -> tuple[dict, np.ndarray]:
    """Will's table (one window): each defense's listed shares scaled to sum to 1, and the 32-team mean."""
    m = {}
    for r in rows.iter_rows(named=True):
        v = np.array([r[c] for c in TABLE_COLS], float)
        m[r["team"]] = v / v.sum()
    return m, np.mean(list(m.values()), axis=0)


def from_table(tg: pl.DataFrame, season: int, k: float, table: pl.DataFrame, games: list[tuple]) -> dict:
    """As `pregame` for `games` ((game_id, offense, defense)) of `season`, with the defense mix from Will's table and
    offense splits from all labeled games of earlier seasons."""
    _, per_db = _per_db(tg.filter(pl.col("season") < season).to_dicts())
    ho, _ = history_before(tg, season)
    m, league = table_mix(table)
    out_m, out_s = {}, {}
    for gid, off, dfn in games:
        out_m[(gid, off)] = (m[dfn], league)
        out_s[(gid, off)] = shift_of(m[dfn], league, splits(ho.get(off), season, k, per_db))
    return {"mix": out_m, "shift": {k: out_s}}


# --------------------------------------------------------------------------------------------- receivers

def receiver_games(lab: pl.DataFrame) -> pl.DataFrame:
    """Per player-game on labeled targeted passes: targets, catches, yards and team targets for each type."""
    t = lab.filter(pl.col("receiver_player_id").is_not_null(), pl.col("att"))
    team = t.group_by("game_id", "posteam").agg(*[(pl.col("cov") == i).sum().alias(f"tt_{i}") for i in range(T)])
    pg = t.group_by("season", "week", "game_id", "posteam", pl.col("receiver_player_id").alias("player_id")).agg(
        *[(pl.col("cov") == i).sum().alias(f"t_{i}") for i in range(T)],
        *[(pl.col("cp") & (pl.col("cov") == i)).sum().alias(f"c_{i}") for i in range(T)],
        *[pl.col("cy").filter(pl.col("cov") == i).sum().alias(f"y_{i}") for i in range(T)])
    return pg.join(team, on=["game_id", "posteam"], how="left").sort("season", "week", "game_id", "player_id")


def _ratios(h: list[dict], k: float) -> tuple[float, np.ndarray, np.ndarray] | None:
    """(overall target share, share ratio by type, yards-per-catch ratio by type) from a player's earlier games."""
    t, tt, c, y = (np.array([sum(x[f"{p}_{i}"] for x in h) for i in range(T)], float) for p in ("t", "tt", "c", "y"))
    if tt.sum() <= 0 or t.sum() <= 0:
        return None
    s = t.sum() / tt.sum()
    share = (t + k * s) / (tt + k) / s
    catch = c.sum() / t.sum()
    ypr = y.sum() / max(c.sum(), 1)
    if c.sum() <= 0 or ypr <= 0:
        return s, share, np.ones(T)
    kc = k * catch
    return s, share, np.maximum((y + kc * ypr) / (c + kc), 0.5) / ypr


def receiver_ratios(rg: pl.DataFrame, ks: list[float], weeks: list[tuple] | None = None, n_games: int = 16) -> dict:
    """{k: {(season, week): {player_id: (team of his last game, share, share ratios, yards ratios)}}} from each player's
    previous n_games games, for every week in rg (and in `weeks`, which may have no labels)."""
    by_week = {}
    for r in rg.to_dicts():
        by_week.setdefault((r["season"], r["week"]), []).append(r)
    out = {k: {} for k in ks}
    hist, team = {}, {}
    for sw in sorted(set(by_week) | set(weeks or [])):
        for k in ks:
            cell = out[k][sw] = {}
            for pid, h in hist.items():
                v = _ratios(h[-n_games:], k)
                if v:
                    cell[pid] = (team[pid], *v)
        for r in by_week.get(sw, []):
            hist.setdefault(r["player_id"], []).append(r)
            team[r["player_id"]] = r["posteam"]
    return out


def multiplier(m: np.ndarray, league: np.ndarray, ratio: np.ndarray) -> float:
    return float((m * ratio).sum() / (league * ratio).sum())


def rosters(ros: dict, rr: dict, mixes: dict, opp_game: dict) -> dict:
    """Copy of the player-engine rosters with target shares and catch yards moved by the defense's mix.
    rr = receiver_ratios(...)[k]; mixes = pregame(...)["mix"]; opp_game = {(season, week, team): game_id}.
    Shares are renormalized, and yards are rescaled so the team's mean yards per catch stays where it was
    (the team-level change is already in the shift)."""
    out = {}
    for (s, w, t), r in ros.items():
        key = (opp_game.get((s, w, t)), t)
        if key not in mixes:
            out[(s, w, t)] = r
            continue
        m, league = mixes[key]
        tm, ym = np.ones(len(r["rec_ids"])), np.ones(len(r["rec_ids"]))
        for i, pid in enumerate(r["rec_ids"]):
            v = rr.get((s, w), {}).get(pid)
            if v:
                tm[i], ym[i] = multiplier(m, league, v[2]), multiplier(m, league, v[3])
        catch = 1 / (1 + np.exp(-r["cshift"]))       # relative catch weight, only used to hold the team's mean
        ts = r["ts"] * tm
        ts = ts / ts.sum()
        ys = r["yscale"] * ym
        before = (r["ts"] * catch * r["yscale"]).sum() / (r["ts"] * catch).sum()
        after = (ts * catch * ys).sum() / (ts * catch).sum()
        out[(s, w, t)] = dict(r, ts=ts, yscale=ys * before / after)
    return out

"""Team special-teams numbers for the simulator (docs/gamesim_special_teams_preregistration.md).

Three targets, two roles each (six numbers per team):
  FG    own kicks (fg_k, logit shift) and kicks against the team (fg_d)
  PUNT  own punts (pt_k, yards) and punts against the team (pt_r)
  KO    the team as receiver (ko_r, yards) and as kicker (ko_k)
Each number is built from the team's earlier games only (recency weights 0.5^((n-1-i)/h), prior worth k team-games equal to r x last
season's final value). Nothing here edits teams.py or inputs_test.py; the engine takes the numbers through an opt-in `st` argument.
"""
from __future__ import annotations

import math

import numpy as np
import polars as pl

from . import league as L
from .teams import FRANCHISE

TARGETS = ["FG", "PUNT", "KO"]
NUMS = {"FG": ("fg_k", "fg_d"), "PUNT": ("pt_k", "pt_r"), "KO": ("ko_r", "ko_k")}
ALL_NUMS = [n for t in TARGETS for n in NUMS[t]]
H_GRID = [2, 4, 8, 16, 32]
R_GRID = [0.3, 0.5, 0.7, 0.85, 1.0]
K_GRID = [4, 8, 16]
BASE = (8.0, 8.0, 0.7)
KEYS = ["season", "week", "game_id"]


def _team(c):
    return pl.col(c).replace(FRANCHISE)


# ------------------------------------------------------------------ events
def events(pbp: pl.DataFrame) -> dict:
    """Event tables per target. Columns: season, week, game_id, own (team in the own role), opp (team in the other role), x (outcome),
    plus pid (kicker / punter id; null for KO) and, for PUNT, bucket (punt field-position bucket) and, for FG, dist."""
    r = pbp.filter(pl.col("season_type") == "REG")
    fg = r.filter(pl.col("play_type") == "field_goal", pl.col("kick_distance").is_not_null(), pl.col("posteam").is_not_null()).select(
        "season", "week", "game_id", _team("posteam").alias("own"), _team("defteam").alias("opp"),
        (pl.col("field_goal_result") == "made").cast(pl.Float64).alias("x"), pl.col("kick_distance").cast(pl.Float64).alias("dist"),
        pl.col("kicker_player_id").alias("pid"))
    pu = r.filter(pl.col("play_type") == "punt", pl.col("yardline_100").is_not_null(), pl.col("posteam").is_not_null(),
                  pl.col("return_touchdown").fill_null(0) == 0)
    py = pu["yardline_100"].to_numpy().astype(float)
    tb = pu["touchback"].fill_null(0).to_numpy() == 1
    land = py - pu["kick_distance"].fill_null(40).to_numpy() + pu["return_yards"].fill_null(0).to_numpy()
    recv = np.clip(np.where(tb, 80, 100 - land), 1, 99)
    pu = pu.select("season", "week", "game_id", _team("posteam").alias("own"), _team("defteam").alias("opp"),
                   pl.col("punter_player_id").alias("pid")).with_columns(
        pl.Series("x", recv), pl.Series("bucket", np.searchsorted(L.PUNTYL, py)), pl.Series("py", py))
    # kickoffs: the engine's selection (league.kick_start); the receiving team is the kickoff row's posteam (checked by counts in step 0)
    p = r.sort("game_id", "play_id").with_columns(pl.col("yardline_100").shift(-1).over("game_id").alias("y1"),
                                                 pl.col("posteam").shift(-1).over("game_id").alias("pt1"),
                                                 pl.col("down").shift(-1).over("game_id").alias("d1"))
    ko = p.filter(pl.col("play_type") == "kickoff", pl.col("return_touchdown").fill_null(0) == 0, pl.col("d1") == 1,
                  pl.col("pt1") == pl.col("posteam"), pl.col("y1").is_not_null()).select(
        "season", "week", "game_id", _team("posteam").alias("own"), _team("defteam").alias("opp"), pl.col("y1").cast(pl.Float64).alias("x"))
    return {"FG": fg, "PUNT": pu, "KO": ko}


def expectation(ev: pl.DataFrame, kind: str, ref: pl.DataFrame | None = None) -> np.ndarray:
    """Per-event league expectation. ref = the events whose league means are used (default: the same season, i.e. ev itself);
    the expectation of an event is computed from ref rows of the same season (FG: smoothed make rate of its 3-yard bin;
    PUNT: mean outcome of its field-position bucket; KO: mean outcome)."""
    ref = ev if ref is None else ref
    out = np.zeros(ev.height)
    seasons = ev["season"].to_numpy()
    for s in np.unique(seasons):
        m = seasons == s
        rf = ref.filter(pl.col("season") == s)
        if kind == "FG":
            nb = len(L.FGD) + 1
            bi = lambda d: np.clip(np.searchsorted(L.FGD, d), 0, nb - 1)  # noqa: E731
            mm, nn = np.zeros(nb), np.zeros(nb)
            np.add.at(mm, bi(rf["dist"].to_numpy()), rf["x"].to_numpy())
            np.add.at(nn, bi(rf["dist"].to_numpy()), 1.0)
            q = (mm + 1) / (nn + 2)
            out[m] = q[bi(ev["dist"].to_numpy()[m])]
        elif kind == "PUNT":
            nb = len(L.PUNTYL) + 1
            mm, nn = np.zeros(nb), np.zeros(nb)
            np.add.at(mm, rf["bucket"].to_numpy(), rf["x"].to_numpy())
            np.add.at(nn, rf["bucket"].to_numpy(), 1.0)
            mean = np.where(nn > 0, mm / np.maximum(nn, 1), 0.0)
            out[m] = mean[ev["bucket"].to_numpy()[m]]
        else:
            out[m] = float(rf["x"].mean())
    return out


def with_expectation(ev: pl.DataFrame, kind: str) -> pl.DataFrame:
    e = expectation(ev, kind)
    ev = ev.with_columns(pl.Series("e", e))
    if kind == "FG":
        ev = ev.with_columns((pl.col("x") - pl.col("e")).alias("res"), (pl.col("e") * (1 - pl.col("e"))).alias("var"))
    else:
        ev = ev.with_columns((pl.col("x") - pl.col("e")).alias("res"))
    return ev


def constants(ev: pl.DataFrame, kind: str, games: pl.DataFrame, seasons=range(2016, 2022)) -> dict:
    """Fixed constants from 2016-2021: mean events per team-game (per role) and, for FG, the mean q(1-q) per attempt."""
    g = games.filter(pl.col("season").is_in(list(seasons))).height
    e = ev.filter(pl.col("season").is_in(list(seasons)))
    out = {"nbar": e.height / g}
    if kind == "FG":
        out["vbar"] = float(e["var"].mean())
    return out


# ------------------------------------------------------------------ factors
def _stats(ev: pl.DataFrame, kind: str, role: str, key: str | None = None) -> dict:
    """{(game_id, team): (n, s, v)}; role 'own' groups by own team, 'opp' by the other team. key overrides the entity column
    (e.g. 'pid' for player-level numbers)."""
    col = key or role
    cols = [pl.len().alias("n"), pl.col("res").sum().alias("s")] + ([pl.col("var").sum().alias("v")] if kind == "FG" else [])
    g = ev.group_by(["game_id", col]).agg(*cols)
    out = {}
    for row in g.iter_rows(named=True):
        out[(row["game_id"], row[col])] = (row["n"], row["s"], row.get("v", 0.0))
    return out


def estimate(hist: list, kind: str, h: float, k: float, p0: float, const: dict) -> float:
    n = len(hist)
    if kind == "FG":
        kn = k * const["nbar"] * const["vbar"]
        if n == 0:
            return (kn * p0) / kn
        w = 0.5 ** ((n - 1 - np.arange(n)) / h)
        num = float(np.dot(w, [x[1] for x in hist]))
        den = float(np.dot(w, [x[2] for x in hist]))
        return (num + kn * p0) / (den + kn)
    kn = k * const["nbar"]
    if n == 0:
        return p0
    w = 0.5 ** ((n - 1 - np.arange(n)) / h)
    num = float(np.dot(w, [x[1] for x in hist]))
    den = float(np.dot(w, [x[0] for x in hist]))
    return (num + kn * p0) / (den + kn)


def factors(games: pl.DataFrame, ev: pl.DataFrame, kind: str, h: float, k: float, r: float, const: dict) -> pl.DataFrame:
    """Pre-game own-role and opp-role numbers for every team-game in games (columns season, week, game_id, team, opp).
    Output columns: season, week, game_id, team, own, opp_role (the team's number as the other role)."""
    st = {"own": _stats(ev, kind, "own"), "opp": _stats(ev, kind, "opp")}
    rows = []
    prior = {"own": {}, "opp": {}}
    for season in sorted(games["season"].unique().to_list()):
        g_s = games.filter(pl.col("season") == season)
        hist = {"own": {}, "opp": {}}
        for week in sorted(g_s["week"].unique().to_list()):
            gw = g_s.filter(pl.col("week") == week)
            pre = []
            for row in gw.iter_rows(named=True):
                t = row["team"]
                pre.append((row, {ro: estimate(hist[ro].get(t, []), kind, h, k, prior[ro].get(t, 0.0), const) for ro in ("own", "opp")}))
            for row, e in pre:
                rows.append({"season": season, "week": week, "game_id": row["game_id"], "team": row["team"], "own": e["own"], "opp_role": e["opp"]})
            for row in gw.iter_rows(named=True):
                for ro in ("own", "opp"):
                    hist[ro].setdefault(row["team"], []).append(st[ro].get((row["game_id"], row["team"]), (0, 0.0, 0.0)))
        prior = {ro: {t: r * estimate(hist[ro][t], kind, h, k, prior[ro].get(t, 0.0), const) for t in hist[ro]} for ro in ("own", "opp")}
    return pl.DataFrame(rows)


# ------------------------------------------------------------------ loss
def _logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def event_numbers(ev: pl.DataFrame, fac: pl.DataFrame):
    """(own-role number, opp-role number) of every event, from factors() output (0 where the team-game is missing)."""
    f = fac.select("game_id", "team", "own", "opp_role")
    j = ev.select("game_id", "own", "opp").join(f.rename({"team": "own", "own": "n_own"}).select("game_id", "own", "n_own"), on=["game_id", "own"], how="left")
    j = j.join(f.rename({"team": "opp", "opp_role": "n_opp"}).select("game_id", "opp", "n_opp"), on=["game_id", "opp"], how="left")
    return j["n_own"].fill_null(0.0).to_numpy(), j["n_opp"].fill_null(0.0).to_numpy()


def loss_c(ev: pl.DataFrame, kind: str, c: np.ndarray) -> np.ndarray:
    """Per-event loss given the summed shift c of each event. FG: binomial deviance; PUNT / KO: squared error."""
    if kind == "FG":
        p = 1 / (1 + np.exp(-(_logit(ev["e"].to_numpy()) + c)))
        p = np.clip(p, 1e-9, 1 - 1e-9)
        y = ev["x"].to_numpy()
        return -(y * np.log(p) + (1 - y) * np.log(1 - p))
    return (ev["res"].to_numpy() - c) ** 2


def event_loss(ev: pl.DataFrame, kind: str, fac: pl.DataFrame | None, own_only=False, opp_only=False) -> np.ndarray:
    """Per-event loss. fac = factors() output (None = league expectation only)."""
    if fac is None:
        return loss_c(ev, kind, np.zeros(ev.height))
    a, b = event_numbers(ev, fac)
    return loss_c(ev, kind, (0.0 if opp_only else a) + (0.0 if own_only else b))


def player_numbers(ev: pl.DataFrame, kind: str, h: float, k: float, r: float, const: dict, team_fac: pl.DataFrame) -> np.ndarray:
    """Own-role number per event estimated per kicker / punter (descriptive arm). A player's history is the games in which he had an
    event; a player with no earlier games and no carried prior uses his team's number for that game."""
    e = ev.filter(pl.col("pid").is_not_null())
    games_p = e.select("season", "week", "game_id", pl.col("pid").alias("team")).unique()
    ep = e.with_columns(pl.col("pid").alias("own"))
    fp = factors(games_p.with_columns(pl.lit("").alias("opp")), ep, kind, h, k, r, const)
    # a player-game row exists only for games with an event; "has history" = the player appeared in an earlier game of this or last season
    seen = games_p.sort("season", "week", "game_id").with_columns(pl.int_range(pl.len()).over("team").alias("i"), pl.col("season").alias("s0"))
    first = seen.group_by("team").agg(pl.col("season").min().alias("first_season"), pl.col("week").min().alias("fw"))
    est = ev.select("game_id", "own", "pid").join(fp.select("game_id", pl.col("team").alias("pid"), pl.col("own").alias("n_pl")), on=["game_id", "pid"], how="left")
    tm = ev.select("game_id", "own").join(team_fac.select("game_id", pl.col("team").alias("own"), pl.col("own").alias("n_tm")), on=["game_id", "own"], how="left")
    ev_i = ev.select("game_id", "season", "week", "pid").join(first.rename({"team": "pid"}), on="pid", how="left")
    no_hist = ((ev_i["season"] == ev_i["first_season"]) & (ev_i["week"] == ev_i["fw"])).fill_null(True).to_numpy()
    return np.where(no_hist | est["n_pl"].is_null().to_numpy(), tm["n_tm"].fill_null(0.0).to_numpy(), est["n_pl"].fill_null(0.0).to_numpy())


def expectation_walk(ev: pl.DataFrame, kind: str, min_bin: int = 20, min_ko: int = 100) -> np.ndarray:
    """Look-ahead sensitivity: the league expectation of an event from earlier weeks of its own season only; where an FG bin or punt bucket has
    fewer than min_bin earlier events (KO: fewer than min_ko), the previous season's full-season value is used."""
    out = np.zeros(ev.height)
    se, wk = ev["season"].to_numpy(), ev["week"].to_numpy()
    for s in np.unique(se):
        prev = ev.filter(pl.col("season") == s - 1)
        for w in np.unique(wk[se == s]):
            m = (se == s) & (wk == w)
            cur = ev.filter(pl.col("season") == s, pl.col("week") < w)
            sub = ev.filter(pl.col("season") == s, pl.col("week") == w)
            if kind == "KO":
                src = cur if cur.height >= min_ko else prev
                out[m] = float(src["x"].mean()) if src.height else float(sub["x"].mean())
                continue
            tabs = []
            for src in (cur, prev):
                if kind == "FG":
                    nb = len(L.FGD) + 1
                    bi = np.clip(np.searchsorted(L.FGD, src["dist"].to_numpy()), 0, nb - 1)
                    xs = src["x"].to_numpy()
                    nn = np.bincount(bi, minlength=nb).astype(float)
                    mm = np.bincount(bi, weights=xs, minlength=nb)
                    tabs.append((nn, (mm + 1) / (nn + 2)))
                else:
                    nb = len(L.PUNTYL) + 1
                    bi = src["bucket"].to_numpy()
                    nn = np.bincount(bi, minlength=nb).astype(float)
                    mm = np.bincount(bi, weights=src["x"].to_numpy(), minlength=nb)
                    tabs.append((nn, np.where(nn > 0, mm / np.maximum(nn, 1), 0.0)))
            val = np.where(tabs[0][0] >= min_bin, tabs[0][1], tabs[1][1])
            if kind == "FG":
                b_ = np.clip(np.searchsorted(L.FGD, sub["dist"].to_numpy()), 0, len(L.FGD))
            else:
                b_ = sub["bucket"].to_numpy()
            out[m] = val[b_]
    return out


def pct_change(ev: pl.DataFrame, new: np.ndarray, base: np.ndarray, seasons, weeks=(2, 18), reps=4000, seed=7, tail=0.025) -> dict:
    """Percent change in total loss (new vs base) with a season-week cluster bootstrap. Negative = improvement."""
    m = (ev["season"].is_in(list(seasons)) & (ev["week"] >= weeks[0]) & (ev["week"] <= weeks[1])).to_numpy()
    cl = (ev["season"].to_numpy() * 100 + ev["week"].to_numpy())[m]
    u, inv = np.unique(cl, return_inverse=True)
    sn, sb = np.bincount(inv, weights=new[m], minlength=len(u)), np.bincount(inv, weights=base[m], minlength=len(u))
    idx = np.random.default_rng(seed).integers(0, len(u), (reps, len(u)))
    bs = 100 * (sn[idx].sum(1) - sb[idx].sum(1)) / sb[idx].sum(1)
    pct = 100 * (sn.sum() - sb.sum()) / sb.sum()
    return {"pct": float(pct), "interval": [float(np.quantile(bs, tail)), float(np.quantile(bs, 1 - tail))],
            "p_one_sided": float(max(np.mean(bs >= 0), 1 / reps)), "boot_sd": float(bs.std()), "n_events": int(m.sum()),
            "n_clusters": int(len(u)), "loss_new": float(sn.sum()), "loss_base": float(sb.sum())}


def select_settings(ev: pl.DataFrame, kind: str, games: pl.DataFrame, const: dict, seasons, cache: dict | None = None) -> dict:
    """The A4 procedure on `seasons` (explore): h at (k=8, r=0.7), then (r, k) at that h; ties go to the setting closest to the base."""
    cache = {} if cache is None else cache

    def loss(h, k, r):
        key = (h, k, r)
        if key not in cache:
            f = factors(games, ev, kind, float(h), float(k), float(r), const)
            la = event_loss(ev, kind, f)
            m = (ev["season"].is_in(list(seasons)) & (ev["week"] >= 2) & (ev["week"] <= 18)).to_numpy()
            cache[key] = float(la[m].sum())
        return cache[key]

    def best(cands, dist):
        return min(cands, key=lambda c: (loss(*c), dist(c)))

    h_pick = best([(h, 8, 0.7) for h in H_GRID], lambda c: abs(math.log2(c[0] / 8)))[0]
    pick = best([(h_pick, k, r) for k in K_GRID for r in R_GRID], lambda c: (abs(math.log2(c[1] / 8)), abs(c[2] - 0.7)))
    return {"h": h_pick, "k": pick[1], "r": pick[2], "loss": loss(*pick), "grid": {str(k): v for k, v in cache.items()}}


# ------------------------------------------------------------------ Part B statistics
def _boot_idx(cl, reps, seed):
    u, inv = np.unique(cl, return_inverse=True)
    groups = [np.where(inv == i)[0] for i in range(len(u))]
    rng = np.random.default_rng(seed)
    return groups, [rng.integers(0, len(u), len(u)) for _ in range(reps)]


def mae_difference(actual, base_fair, new_fair, cl, reps=4000, seed=7, tail=0.025) -> dict:
    """Mean over games of |new - actual| - |base - actual| (negative = the new fair margin is closer), season-week cluster bootstrap."""
    d = np.abs(np.asarray(new_fair) - actual) - np.abs(np.asarray(base_fair) - actual)
    u, inv = np.unique(cl, return_inverse=True)
    s, n = np.bincount(inv, weights=d, minlength=len(u)), np.bincount(inv, minlength=len(u)).astype(float)
    idx = np.random.default_rng(seed).integers(0, len(u), (reps, len(u)))
    bs = s[idx].sum(1) / n[idx].sum(1)
    return {"diff": float(d.mean()), "interval": [float(np.quantile(bs, tail)), float(np.quantile(bs, 1 - tail))],
            "p_one_sided": float(max(np.mean(bs >= 0), 1 / reps)), "boot_sd": float(bs.std()), "n_games": int(len(d)), "n_clusters": int(len(u))}


def slope(actual, base_fair, new_fair, cl, reps=4000, seed=7, tail=0.025) -> dict:
    """b in (actual - base) = a + b x D, D = new - base, season-week cluster bootstrap; one-sided p for b > 0."""
    y = np.asarray(actual, float) - np.asarray(base_fair, float)
    D = np.asarray(new_fair, float) - np.asarray(base_fair, float)
    X = np.c_[np.ones_like(D), D]
    full = float(np.linalg.lstsq(X, y, rcond=None)[0][1])
    groups, draws = _boot_idx(cl, reps, seed)
    est = np.empty(reps)
    for r, ix in enumerate(draws):
        i = np.concatenate([groups[j] for j in ix])
        est[r] = np.linalg.lstsq(X[i], y[i], rcond=None)[0][1]
    return {"b": full, "interval": [float(np.quantile(est, tail)), float(np.quantile(est, 1 - tail))],
            "p_one_sided": float(max(np.mean(est <= 0), 1 / reps)), "boot_sd": float(est.std()), "sd_D": float(D.std()),
            "mean_abs_D": float(np.abs(D).mean()), "max_abs_D": float(np.abs(D).max()), "n_games": int(len(y))}

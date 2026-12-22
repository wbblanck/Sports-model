"""nfelohfa replicated out of time (docs/nfelohfa_walkforward_preregistration.md).

Pure functions: frame building (Elo-based rating margin, flags), the three home-field arms (C constant, L ridge, R
re-implemented nfelohfa) and the tests. Every fit takes a training frame and returns plain numbers; nothing here reads
a season on its own. No nfelo code or file is used: the method is re-implemented from its written description.
"""
from __future__ import annotations

import numpy as np
import polars as pl
from scipy.optimize import minimize

from nflbet.ats import elo as E

FLAGS = ["home_bye", "away_bye", "home_time_advantage", "dif_surface", "div_game", "week_1"]
PUB_WEIGHTS = {"home_bye": 0.408, "away_bye": -1.0, "home_time_advantage": 0.173, "dif_surface": 0.345,
               "div_game": -0.405, "week_1": -0.635}
PUB_BASE = {"level": 2.45, "level_weeks": 3, "reg_weeks": 276, "kick_in": 1.0}
C_POS, C_NEG = 2.0, 1.0
SEED = 20261217
ZONE = {t: 0 for t in "BUF MIA NE NYJ NYG PHI WAS BAL PIT CLE CIN DET IND JAX TB CAR ATL".split()}
ZONE.update({t: 1 for t in "CHI GB MIN KC DAL HOU TEN NO".split()})
ZONE.update({t: 2 for t in "DEN ARI".split()})
ZONE.update({t: 3 for t in "SF SEA LV LAC".split()})
NATURAL, ARTIFICIAL = {"grass", "dessograss"}, {"fieldturf", "astroturf", "sportturf", "a_turf", "matrixturf", "astroplay"}
GRID = {"kick_in": [0.25, 0.5, 0.75, 1.0], "level": [round(2.15 + 0.05 * i, 2) for i in range(10)],
        "level_weeks": list(range(1, 21)), "reg_weeks": list(range(225, 300))}
LAMBDAS = [10, 30, 100, 300, 1000]


def zone(team: str, season: int) -> int:
    if team == "LA":
        return 1 if season <= 2015 else 3
    return ZONE[team]


def surface_class(s):
    if s is None:
        return None
    s = s.strip().lower()
    if s == "":
        return None
    if s in NATURAL:
        return "natural"
    if s in ARTIFICIAL:
        return "artificial"
    raise ValueError(f"surface value outside the pre-registered list: {s!r}")


# ---------------------------------------------------------------- frame
def flags(sched: pl.DataFrame) -> pl.DataFrame:
    """Six flags for every regular-season game (all known before kickoff). Team codes mapped to franchises."""
    s = sched.filter(pl.col("game_type") == "REG").with_columns(
        pl.col("home_team").replace(E.FRANCHISE), pl.col("away_team").replace(E.FRANCHISE)).sort("season", "week", "game_id")
    rows = list(s.iter_rows(named=True))
    # bye: week > team's previous game week in the same season + 1 (first game of a season: 0)
    last: dict = {}
    byes = {}
    for r in rows:
        for side, t in (("home", r["home_team"]), ("away", r["away_team"])):
            prev = last.get((r["season"], t))
            byes[(r["game_id"], side)] = int(prev is not None and r["week"] > prev + 1)
            last[(r["season"], t)] = r["week"]
    # usual surface: most-played home surface that season; tie -> earliest game; none -> previous season's
    cnt: dict = {}
    first: dict = {}
    for r in rows:
        c = surface_class(r["surface"])
        if c is None:
            continue
        key = (r["season"], r["home_team"])
        cnt.setdefault(key, {}).setdefault(c, 0)
        cnt[key][c] += 1
        first.setdefault(key, c)
    usual: dict = {}
    for season in sorted({r["season"] for r in rows}):
        for t in {r["home_team"] for r in rows if r["season"] == season} | {r["away_team"] for r in rows if r["season"] == season}:
            d = cnt.get((season, t))
            if d:
                top = max(d.values())
                cands = [k for k, v in d.items() if v == top]
                usual[(season, t)] = cands[0] if len(cands) == 1 else first[(season, t)]
            else:
                usual[(season, t)] = usual.get((season - 1, t))
    out = []
    for r in rows:
        ht, at, se = r["home_team"], r["away_team"], r["season"]
        gt = r["gametime"]
        if gt:
            hh, mm = gt.split(":")[:2]
            k = int(hh) + int(mm) / 60
            adv = float(np.rint(abs(k - (14 + zone(at, se))) - abs(k - (14 + zone(ht, se)))))
        else:
            adv = 0.0
        gs, uh, ua = surface_class(r["surface"]), usual.get((se, ht)), usual.get((se, at))
        ds = int(gs is not None and uh is not None and ua is not None and uh != ua and gs == uh)
        out.append({"game_id": r["game_id"], "home_bye": byes[(r["game_id"], "home")], "away_bye": byes[(r["game_id"], "away")],
                    "home_time_advantage": adv, "dif_surface": ds, "div_game": int(r["div_game"] or 0),
                    "week_1": int(r["week"] == 1)})
    return pl.DataFrame(out)


def elo_margin(sched: pl.DataFrame, k: float, h: float, c: float, b: float) -> pl.DataFrame:
    """Per game rating-based fair home margin m (H = 0, so no home-field term) from the frozen Elo + score model."""
    games = E.prep(sched)
    r = E.run(games, k, h, c).join(E.scoring_level(games), on="game_id")
    mh, ma = E.means(r["r_home"] - r["r_away"], r["level"], b)
    return r.select("game_id", "r_home", "r_away").with_columns(pl.Series("m", mh - ma))


def frame(sched: pl.DataFrame, consts: dict, first: int = 2005, last: int = 2025) -> pl.DataFrame:
    """Scoring frame: regular season, non-neutral, played, 2020 dropped, seasons first..last, with m, e, flags."""
    f = flags(sched.filter(pl.col("season") <= last))
    m = elo_margin(sched.filter(pl.col("season") <= last), consts["k"], consts["h"], consts["c"], consts["b"])
    s = E.prep(sched.filter(pl.col("season") <= last)).select(
        "game_id", "season", "week", "game_type", "home_team", "away_team", "result", "neutral", "spread_line")
    x = s.join(m, on="game_id").join(f, on="game_id").filter(
        (pl.col("game_type") == "REG") & ~pl.col("neutral") & (pl.col("season") != 2020)
        & pl.col("season").is_between(first, last))
    x = x.with_columns((pl.col("result") - pl.col("m")).alias("e"), (pl.col("season") * 100 + pl.col("week")).alias("cl"))
    return x.sort("season", "week", "game_id")


# ---------------------------------------------------------------- arm C
def c_value(train: pl.DataFrame, S: int) -> float:
    seasons = sorted(s for s in train["season"].unique().to_list() if s < S)[-5:]
    return float(train.filter(pl.col("season").is_in(seasons))["e"].mean())


# ---------------------------------------------------------------- arm L
def l_fit(train: pl.DataFrame, lam: float) -> dict:
    X = train.select(FLAGS).to_numpy().astype(float)
    y = train["e"].to_numpy().astype(float)
    mu, sd = X.mean(0), X.std(0)
    sd = np.where(sd > 0, sd, 1.0)
    Z = (X - mu) / sd
    lam_eff = lam * len(y) / 1000.0
    ybar = y.mean()
    w = np.linalg.solve(Z.T @ Z + lam_eff * np.eye(len(FLAGS)), Z.T @ (y - ybar))
    return {"h0": float(ybar), "mu": mu.tolist(), "sd": sd.tolist(), "w": w.tolist(), "lam": lam, "lam_eff": lam_eff}


def l_predict(p: dict, df: pl.DataFrame) -> np.ndarray:
    Z = (df.select(FLAGS).to_numpy().astype(float) - np.array(p["mu"])) / np.array(p["sd"])
    return p["h0"] + Z @ np.array(p["w"])


def choose_lambda(frame_: pl.DataFrame, seasons=range(2016, 2021)) -> tuple[float, dict]:
    """Rolling origin: fit on seasons < S, squared error on S, summed over the explore seasons."""
    tot = {}
    for lam in LAMBDAS:
        s = 0.0
        for S in seasons:
            tr, te = frame_.filter(pl.col("season") < S), frame_.filter(pl.col("season") == S)
            s += float(((te["e"].to_numpy() - l_predict(l_fit(tr, lam), te)) ** 2).sum())
        tot[lam] = s
    best = min(tot.values())
    return max(l for l, v in tot.items() if v == best), tot   # ties -> larger lambda


# ---------------------------------------------------------------- arm R
def week_series(df: pl.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Weekly mean of e over the (season, week) list in df; returns (y, week index of every row of df)."""
    key = df["cl"].to_numpy()
    uniq, inv = np.unique(key, return_inverse=True)
    sums = np.bincount(inv, weights=df["e"].to_numpy())
    cnt = np.bincount(inv)
    return sums / cnt, inv


def window_fit(y: np.ndarray, rw: int) -> np.ndarray:
    """OLS trend of the previous rw weekly means (current week excluded), value at the last window week."""
    W = len(y)
    f = np.full(W, np.nan)
    for i in range(W):
        w = y[max(i - rw, 0):i]
        m = len(w)
        if m >= 2:
            x = np.arange(m) - (m - 1) / 2
            f[i] = w.mean() + (x * (w - w.mean())).sum() / (x ** 2).sum() * x[-1]
        elif m == 1:
            f[i] = w[0]
    return f


def base_path(y: np.ndarray, level: float, lw: int, rw: int, ki: float) -> np.ndarray:
    """Rolling base HFA used for each week of y: depends only on weeks before it. Slow reference version."""
    W, f, a = len(y), window_fit(y, rw), 2.0 / (lw + 1)
    lev = np.empty(W)
    prev = level
    for i in range(W):
        if i >= ki * rw and i >= lw:
            a_ = a * min(i / rw, 1.0)
            prev = a_ * f[i] + (1 - a_) * prev
        else:
            prev = level
        lev[i] = prev
    roll = np.empty(W)
    roll[0] = level
    roll[1:] = lev[:-1]
    return roll


def grid_fit(train: pl.DataFrame) -> dict:
    """Brute-force base-parameter grid, objective MAE of m + base against the result on the training frame."""
    y, wi = week_series(train)
    e = train["e"].to_numpy().astype(float)
    W = len(y)
    kis, levs, lws = np.array(GRID["kick_in"]), np.array(GRID["level"]), np.array(GRID["level_weeks"])
    KI, LW, LV = np.meshgrid(kis, lws, levs, indexing="ij")          # (4, 20, 10)
    KI, LW, LV = KI.ravel(), LW.ravel(), LV.ravel()
    a = 2.0 / (LW + 1)
    best = (np.inf, None)
    for rw in GRID["reg_weeks"]:
        f = window_fit(y, rw)
        prev = LV.copy()
        lev = np.empty((W, len(LV)))
        for i in range(W):
            act = (i >= KI * rw) & (i >= LW)
            a_ = a * min(i / rw, 1.0)
            fi = f[i] if not np.isnan(f[i]) else 0.0
            prev = np.where(act, a_ * fi + (1 - a_) * prev, LV)
            lev[i] = prev
        roll = np.empty_like(lev)
        roll[0] = LV
        roll[1:] = lev[:-1]
        mae = np.abs(e[:, None] - roll[wi]).mean(0)
        j = int(np.argmin(mae))                                      # first minimum in (kick_in, lw, level) order
        if mae[j] < best[0]:
            best = (float(mae[j]), {"kick_in": float(KI[j]), "level_weeks": int(LW[j]), "level": float(LV[j]), "reg_weeks": int(rw)})
    return {**best[1], "mae": best[0]}


def bliss(F: np.ndarray, w: np.ndarray) -> np.ndarray:
    c = F * w
    pos = np.minimum(np.clip(c, 0, None) / C_POS, 1.0)
    neg = np.minimum(np.clip(-c, 0, None) / C_NEG, 1.0)
    return 1.0 + C_POS * (1 - np.prod(1 - pos, axis=1)) - C_NEG * (1 - np.prod(1 - neg, axis=1))


def r_weights(F: np.ndarray, base: np.ndarray, e: np.ndarray, n_splits: int = 200, seed: int = SEED, single: bool = False) -> np.ndarray:
    """RMSE-minimising weights in [-1, 1] by SLSQP from 0. Median over n_splits random 60% subsets (or one fit on all)."""
    def fit(idx):
        Fi, bi, ei = F[idx], base[idx], e[idx]
        res = minimize(lambda w: np.sqrt(np.mean((ei - bi * bliss(Fi, w)) ** 2)), np.zeros(F.shape[1]),
                       method="SLSQP", bounds=[(-1, 1)] * F.shape[1], options={"ftol": 1e-9, "maxiter": 500})
        return res.x
    n = len(e)
    if single:
        return fit(np.arange(n))
    rng = np.random.default_rng(seed)
    k = int(round(0.6 * n))
    return np.median([fit(rng.choice(n, k, replace=False)) for _ in range(n_splits)], axis=0)


def r_fit(train: pl.DataFrame, n_splits: int = 200, single: bool = False) -> dict:
    p = grid_fit(train)
    y, wi = week_series(train)
    roll = base_path(y, p["level"], p["level_weeks"], p["reg_weeks"], p["kick_in"])[wi]
    w = r_weights(train.select(FLAGS).to_numpy().astype(float), roll, train["e"].to_numpy().astype(float), n_splits, single=single)
    return {"params": p, "w": w.tolist()}


def r_predict(p: dict, hist: pl.DataFrame, score: pl.DataFrame) -> np.ndarray:
    """HFA of the rows of `score` (sorted, later than hist); the base path runs over hist + score, point in time."""
    both = pl.concat([hist.with_columns(pl.lit(False).alias("_s")), score.with_columns(pl.lit(True).alias("_s"))]).sort("season", "week", "game_id")
    y, wi = week_series(both)
    pr = p["params"]
    roll = base_path(y, pr["level"], pr["level_weeks"], pr["reg_weeks"], pr["kick_in"])[wi]
    mask = both["_s"].to_numpy()
    assert (both.filter(pl.col("_s"))["game_id"].to_numpy() == score["game_id"].to_numpy()).all()
    return roll[mask] * bliss(score.select(FLAGS).to_numpy().astype(float), np.array(p["w"]))


# ---------------------------------------------------------------- tests
def boot_means(diff: np.ndarray, cluster: np.ndarray, n: int = 10_000, seed: int = SEED) -> np.ndarray:
    ids, inv = np.unique(cluster, return_inverse=True)
    sums, counts = np.bincount(inv, weights=diff), np.bincount(inv).astype(float)
    pick = np.random.default_rng(seed).integers(0, len(ids), size=(n, len(ids)))
    return sums[pick].sum(axis=1) / counts[pick].sum(axis=1)


def hm_test(se_c: np.ndarray, se_x: np.ndarray, cluster: np.ndarray, n: int = 10_000, seed: int = SEED) -> dict:
    """d = se_c - se_x (positive = X better). One-sided p = share of resamples with mean <= 0."""
    d = se_c - se_x
    m = boot_means(d, cluster, n, seed)
    return {"mean": float(d.mean()), "p": float((m <= 0).mean()), "lo95": float(np.quantile(m, .025)), "hi95": float(np.quantile(m, .975)),
            "lo_holm1": float(np.quantile(m, .0125)), "n": int(len(d))}


def hq_test(y: np.ndarray, delta: np.ndarray, cluster: np.ndarray, n: int = 10_000, seed: int = SEED) -> dict:
    """OLS slope of y on delta (with intercept); cluster bootstrap of the slope. One-sided p = share of slopes <= 0."""
    ids, inv = np.unique(cluster, return_inverse=True)
    st = np.stack([np.bincount(inv), np.bincount(inv, weights=delta), np.bincount(inv, weights=y),
                   np.bincount(inv, weights=delta * delta), np.bincount(inv, weights=delta * y)], 1)
    def slope(s):
        N, sd, sy, sdd, sdy = s
        v = sdd - sd * sd / N
        return (sdy - sd * sy / N) / v if v > 0 else np.nan
    pick = np.random.default_rng(seed).integers(0, len(ids), size=(n, len(ids)))
    b = np.array([slope(st[p].sum(0)) for p in pick])
    b = b[~np.isnan(b)]
    return {"slope": float(slope(st.sum(0))), "p": float((b <= 0).mean()), "lo95": float(np.quantile(b, .025)),
            "hi95": float(np.quantile(b, .975)), "lo_holm1": float(np.quantile(b, .0125)), "n": int(len(y)), "sd_delta": float(delta.std())}

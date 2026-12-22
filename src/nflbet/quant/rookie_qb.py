"""Starting value for first-time starting quarterbacks (docs/rookie_qb_preregistration.md, amendment 1).

Pure functions on polars frames and numpy arrays; no network, no files. Frames and their columns:
  db      one row per quarterback dropback: qb, team, game_id, season, week, play_id, epa (raw qb_epa)
  starts  one row per team-game: game_id, season, week, team, qb (the recorded or fallback starter)
  draft   one row per drafted player: gsis_id, season (draft year), pick (overall), position
  table   one row per first-time starter: qb, pick, lnpick, season, team, t, t_missing, n, y, w, ss (within-qb sum of squares)
"""
from __future__ import annotations

from statistics import NormalDist

import numpy as np
import polars as pl

HORIZON = 100        # starter dropbacks counted in the outcome
MIN_N = 20           # fewer starter dropbacks than this and the quarterback is dropped
MIN_VERDICT_N = 30   # held-out quarterbacks needed for a verdict
NULL_SHARE = 0.02    # starter-id null share above which a season takes the fallback
ARMS = {"R": [], "D": ["lnpick"], "T": ["t"], "DT": ["lnpick", "t"]}


def center(db: pl.DataFrame) -> pl.DataFrame:
    """Subtract each season's league mean EPA per dropback from every dropback (column `epa` -> `ec`)."""
    return db.with_columns((pl.col("epa") - pl.col("epa").mean().over("season")).alias("ec"))


def starters(sched: pl.DataFrame, db: pl.DataFrame) -> tuple[pl.DataFrame, dict]:
    """Recorded starters from schedule ids; a season with more than NULL_SHARE of games missing an id takes, for that
    season only, the quarterback with the most dropbacks in the team-game. Returns (starts, {season: null share})."""
    s = sched.filter(pl.col("game_type") == "REG")
    rows = pl.concat([
        s.select("game_id", "season", "week", pl.col("home_team").alias("team"), pl.col("home_qb_id").alias("qb")),
        s.select("game_id", "season", "week", pl.col("away_team").alias("team"), pl.col("away_qb_id").alias("qb"))])
    share = {int(k): float(v) for k, v in rows.group_by("season").agg(pl.col("qb").is_null().mean()).iter_rows()}
    bad = [k for k, v in share.items() if v > NULL_SHARE]
    most = (db.group_by("game_id", "team", "qb").agg(pl.len().alias("k"))
            .sort("k", descending=True).group_by("game_id", "team", maintain_order=True).first().select("game_id", "team", "qb"))
    fb = rows.filter(pl.col("season").is_in(bad)).drop("qb").join(most, on=["game_id", "team"], how="left")
    ok = rows.filter(~pl.col("season").is_in(bad), pl.col("qb").is_not_null())
    return pl.concat([ok, fb.select(ok.columns).drop_nulls("qb")]), {k: v for k, v in share.items() if v > NULL_SHARE}


def first_dropback_disagreement(db: pl.DataFrame, starts: pl.DataFrame) -> pl.DataFrame:
    """Team-games where the schedule starter is not the quarterback of the team's first dropback of the game."""
    first = db.sort("season", "week", "game_id", "play_id").group_by("game_id", "team", maintain_order=True).first() \
        .select("game_id", "team", pl.col("qb").alias("first_qb"))
    j = starts.join(first, on=["game_id", "team"], how="inner")
    return j.filter(pl.col("qb") != pl.col("first_qb"))


def team_levels(db_c: pl.DataFrame) -> pl.DataFrame:
    """Season, team, mean centred EPA per dropback of all that team's quarterbacks."""
    return db_c.group_by("season", "team").agg(pl.col("ec").mean().alias("level"))


def first_time_starters(db_c: pl.DataFrame, starts: pl.DataFrame, draft: pl.DataFrame, lo: int, hi: int,
                        horizon: int = HORIZON, min_n: int = MIN_N, drafted_only: bool = True) -> tuple[pl.DataFrame, dict]:
    """The population of the pre-registration for first starts in seasons lo..hi. Returns (table, counts)."""
    st = starts.with_columns((pl.col("season") * 100 + pl.col("week")).alias("key")).sort("key")
    first = st.group_by("qb", maintain_order=True).first().select("qb", "game_id", "season", "week", "team", "key") \
        .rename({"game_id": "g0", "season": "s0", "week": "w0", "team": "team0", "key": "k0"})
    first = first.filter(pl.col("s0").is_between(lo, hi))
    plays = db_c.join(st.select("game_id", "team", "qb"), on=["game_id", "team", "qb"], how="inner") \
        .join(first, on="qb", how="inner") \
        .with_columns((pl.col("season") * 100 + pl.col("week")).alias("pk")).filter(pl.col("pk") >= pl.col("k0")) \
        .sort("qb", "pk", "game_id", "play_id").with_columns(pl.int_range(pl.len()).over("qb").alias("i")) \
        .filter(pl.col("i") < horizon)
    agg = plays.group_by("qb").agg(pl.len().alias("n"), pl.col("ec").mean().alias("y"),
                                   ((pl.col("ec") - pl.col("ec").mean()) ** 2).sum().alias("ss"))
    t = first.join(agg, on="qb", how="left").with_columns(pl.col("n").fill_null(0))
    counts = {"first_time_starters": t.height, "below_min_n": int((t["n"] < min_n).sum())}
    t = t.filter(pl.col("n") >= min_n)
    counts["below_horizon"] = int((t["n"] < horizon).sum())
    d = draft.filter(pl.col("position") == "QB", pl.col("season") >= 1999, pl.col("gsis_id").is_not_null()) \
        .group_by("gsis_id").agg(pl.col("pick").min().alias("pick"), pl.col("season").min().alias("draft_season"))
    t = t.join(d, left_on="qb", right_on="gsis_id", how="left")
    counts["no_draft_row"] = int(t["pick"].is_null().sum())
    counts["no_draft_names"] = t.filter(pl.col("pick").is_null())["qb"].head(20).to_list()
    lv = team_levels(db_c).with_columns((pl.col("season") + 1).alias("s0")).rename({"team": "team0", "level": "t"})
    t = t.join(lv.select("s0", "team0", "t"), on=["s0", "team0"], how="left")
    counts["team_level_missing"] = int(t["t"].is_null().sum())
    t = t.with_columns(pl.col("t").is_null().alias("t_missing"), pl.col("t").fill_null(0.0))
    if drafted_only:
        t = t.filter(pl.col("pick").is_not_null())
    t = t.with_columns(
        pl.col("pick").log().fill_null(0.0).alias("lnpick"), pl.col("n").cast(pl.Float64).alias("w"),
        pl.col("s0").alias("season"), pl.col("team0").alias("team")).select(
        "qb", "pick", "lnpick", "season", "team", "t", "t_missing", "n", "y", "w", "ss", "draft_season")
    counts["in_primary"] = t.height
    return t, counts


def wls(table: pl.DataFrame, arm: str) -> np.ndarray:
    X = _design(table, arm)
    sw = np.sqrt(table["w"].to_numpy())
    coef, *_ = np.linalg.lstsq(X * sw[:, None], table["y"].to_numpy() * sw, rcond=None)
    return coef


def _design(table: pl.DataFrame, arm: str) -> np.ndarray:
    cols = [np.ones(table.height)] + [table[c].to_numpy() for c in ARMS[arm]]
    return np.column_stack(cols)


def predict(table: pl.DataFrame, arm: str, coef: np.ndarray) -> np.ndarray:
    return _design(table, arm) @ np.asarray(coef)


def fit_all(table: pl.DataFrame) -> dict:
    return {a: wls(table, a).tolist() for a in ARMS}


def sq_err(table: pl.DataFrame, frozen: dict) -> dict:
    y = table["y"].to_numpy()
    return {a: (y - predict(table, a, np.array(frozen[a]))) ** 2 for a in ARMS}


def wmean(d: np.ndarray, w: np.ndarray) -> float:
    return float((w * d).sum() / w.sum())


def sign_flip_p(d: np.ndarray, w: np.ndarray, n_exact_max: int = 20, flips: int = 100_000, seed: int = 7) -> float:
    """One-sided p: share of random sign patterns whose weighted mean is at least the observed one (exact when n is small)."""
    d, w = np.asarray(d, float), np.asarray(w, float)
    n, obs, tol = len(d), wmean(d, w), 1e-12
    if n <= n_exact_max:
        bits = ((np.arange(2 ** n)[:, None] >> np.arange(n)) & 1) * 2 - 1
        stat = (bits * (w * d)).sum(axis=1) / w.sum()
        return float((stat >= obs - tol).mean())
    rng = np.random.default_rng(seed)
    hit = 0
    for _ in range(0, flips, 10_000):
        b = rng.integers(0, 2, size=(10_000, n)) * 2 - 1
        hit += int((((b * (w * d)).sum(axis=1) / w.sum()) >= obs - tol).sum())
    return hit / flips


def boot_interval(d: np.ndarray, w: np.ndarray, level: float, draws: int = 10_000, seed: int = 11) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    d, w = np.asarray(d, float), np.asarray(w, float)
    ix = rng.integers(0, len(d), size=(draws, len(d)))
    stat = (w[ix] * d[ix]).sum(axis=1) / w[ix].sum(axis=1)
    return float(np.quantile(stat, level)), float(np.quantile(stat, 1 - level))


def holm_family(held: pl.DataFrame, frozen: dict, draws: int = 10_000, flips: int = 100_000) -> dict:
    """The four registered tests on the held-out table with frozen coefficients. Returns per-test dict and the verdict."""
    from .stats import holm_levels
    e, w = sq_err(held, frozen), held["w"].to_numpy()
    tests = {"H1_D_beats_R": ("R", "D"), "H2_T_beats_R": ("R", "T"),
             "H3_DT_beats_T": ("T", "DT"), "H4_DT_beats_D": ("D", "DT")}
    out = {k: {"d": wmean(e[a] - e[b], w), "p": sign_flip_p(e[a] - e[b], w, flips=flips)} for k, (a, b) in tests.items()}
    if held.height < MIN_VERDICT_N:
        return {"verdict": "not evaluable (fewer than 30 held-out quarterbacks)", "n": held.height, "tests": out}
    lev = holm_levels({k: v["p"] for k, v in out.items()})
    for k, (a, b) in tests.items():
        out[k]["level"], out[k]["pass"] = lev[k]
        out[k]["interval"] = boot_interval(e[a] - e[b], w, lev[k][0], draws)
    desc = e["T"] - e["D"]
    return {"verdict": "evaluated", "n": held.height, "tests": out,
            "D_vs_T_descriptive": {"d": wmean(desc, w), "p": sign_flip_p(desc, w, flips=flips)}}


def noise_ceiling(table: pl.DataFrame) -> dict:
    """Within-quarterback sd of centred EPA per dropback (pooled), mean sampling variance of y and its share of var(y)."""
    n, ss, w, y = table["n"].to_numpy().astype(float), table["ss"].to_numpy(), table["w"].to_numpy(), table["y"].to_numpy()
    sigma2 = float(ss.sum() / (n.sum() - len(n)))
    mu = wmean(y, w)
    var_y = wmean((y - mu) ** 2, w)
    samp = wmean(sigma2 / n, w)
    return {"sigma": sigma2 ** 0.5, "var_y": var_y, "mean_sampling_var": samp, "noise_share": samp / var_y if var_y else float("nan")}


def loso_pair_sd(table: pl.DataFrame, pairs=(("R", "D"), ("R", "T"), ("T", "DT"), ("D", "DT"))) -> dict:
    """Weighted sd of the paired squared-error differences under leave-one-season-out, pooled over the fit seasons."""
    errs = {a: [] for a in ARMS}
    ws = []
    for s in sorted(set(table["season"].to_list())):
        tr, te = table.filter(pl.col("season") != s), table.filter(pl.col("season") == s)
        if te.height == 0 or tr.height < 5:
            continue
        e = sq_err(te, fit_all(tr))
        for a in ARMS:
            errs[a].append(e[a])
        ws.append(te["w"].to_numpy())
    w = np.concatenate(ws)
    out = {}
    for a, b in pairs:
        d = np.concatenate(errs[a]) - np.concatenate(errs[b])
        m = wmean(d, w)
        out[f"{a}-{b}"] = float((w * (d - m) ** 2).sum() / w.sum()) ** 0.5
    return out


def min_detectable(sd: float, w: np.ndarray, level: float = 0.0125, power: float = 0.80) -> float:
    nd = NormalDist()
    n_eff = float(w.sum() ** 2 / (w ** 2).sum())
    return (nd.inv_cdf(1 - level) + nd.inv_cdf(power)) * sd / n_eff ** 0.5

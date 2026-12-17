"""Simulator by game state (docs/gamesim_state_preregistration.md, with Amendment 1).

State extraction from play-by-play, the scoring rules, the reference models and the paired-bootstrap helpers. The
engine side is `engine.simulate(..., start=...)` (scripts/gamesim_state_start.patch).
"""
from __future__ import annotations

import numpy as np
import polars as pl

from . import rules as RU
from ..props import pressure as PR

MARKS = {2700: 2, 1800: 3, 900: 4, 600: 4, 300: 4, 180: 4, 120: 4}     # mark (game seconds left) -> required quarter
LATE = (300, 180, 120)
WINDOW = 90          # a state counts for a mark only if m - 90 < seconds left <= m
CLOSE = 8            # close-game states: |home - away| <= 8 at the state row (Amendment 1, A2)
EPS = 0.0005


def prep(pbp: pl.DataFrame) -> pl.DataFrame:
    """Regular-season play rows with pre-snap timeouts left (recounted) and the previous play's flags."""
    p = RU._prep(pbp)
    over = lambda e: e.over("game_id")  # noqa: E731
    return p.with_columns(*[over(pl.col(c).fill_null(0).shift(1)).alias("p_" + c)
                            for c in ("out_of_bounds", "incomplete_pass", "touchdown", "penalty")])


def states(pbp: pl.DataFrame) -> pl.DataFrame:
    """One row per (game, mark): the first play row with a down inside the mark's quarter at or below the mark, kept only
    if it lies within WINDOW seconds of the mark. Every play type counts (kneels and spikes are not selected out)."""
    p = prep(pbp)
    ko = (p.filter(pl.col("play_type") == "kickoff").sort("game_id", "play_id").group_by("game_id", maintain_order=True)
          .first().select("game_id", (pl.col("posteam") != pl.col("home_team")).cast(pl.Int8).alias("recv1")))
    base = p.filter(pl.col("down").is_not_null(), pl.col("qtr") <= 4, pl.col("game_seconds_remaining") >= 1, pl.col("posteam").is_not_null())
    outs = []
    for m, q in MARKS.items():
        s = (base.filter(pl.col("qtr") == q, pl.col("game_seconds_remaining") <= m).sort("game_id", "play_id")
             .group_by("game_id", maintain_order=True).first()
             .filter(pl.col("game_seconds_remaining") > m - WINDOW).with_columns(pl.lit(m).alias("mark")))
        outs.append(s)
    s = pl.concat(outs).join(ko, on="game_id", how="left")
    s = s.with_columns(
        (pl.col("posteam") != pl.col("home_team")).cast(pl.Int8).alias("pos"),
        pl.col("total_home_score").fill_null(0).alias("sc_h"), pl.col("total_away_score").fill_null(0).alias("sc_a"),
        (pl.col("qtr") >= 3).alias("half2"),
        pl.col("game_seconds_remaining").alias("sec"), pl.col("yardline_100").alias("yl"), pl.col("ydstogo").alias("togo"),
        ((pl.col("prev_type").is_in(["pass", "run"])) & (pl.col("prev_to") == 0) & (pl.col("prev_pos") == pl.col("posteam"))
         & (pl.col("p_incomplete_pass") == 0) & (pl.col("p_touchdown") == 0) & (pl.col("p_penalty") == 0)
         & (pl.col("p_out_of_bounds") == 0)).fill_null(False).alias("rc"))
    s = s.with_columns(pl.when(pl.col("pos") == 0).then(pl.col("tl_pos")).otherwise(pl.col("tl_def")).alias("tos_h"),
                       pl.when(pl.col("pos") == 0).then(pl.col("tl_def")).otherwise(pl.col("tl_pos")).alias("tos_a"))
    return s.select("game_id", "season", "week", "play_id", "mark", "qtr", "sec", "pos", "recv1", "half2", "yl", "down", "togo",
                    "sc_h", "sc_a", "tos_h", "tos_a", "rc", "home_team", "away_team", "result", "spread_line", "home_wp",
                    "vegas_home_wp", "posteam_timeouts_remaining", "defteam_timeouts_remaining", "nto", "nto_team", "posteam") \
            .sort("game_id", "mark")


def drop_incomplete(s: pl.DataFrame) -> tuple[pl.DataFrame, int]:
    ok = s.drop_nulls(["recv1", "yl", "down", "togo", "result", "tos_h", "tos_a"])
    return ok, s.height - ok.height


def timeout_tieout(s: pl.DataFrame) -> dict:
    """Amendment 1, A5(a), with the convention clarified in Amendment 2: the recount against nflverse's own timeouts-remaining
    columns. The file's convention for a timeout in the very next row differs between rows (some columns already include it,
    some do not), so a state agrees if the recount equals the column either as it stands or with that timeout taken out."""
    t = s.drop_nulls(["posteam_timeouts_remaining", "defteam_timeouts_remaining"]).with_columns(
        pl.when(pl.col("pos") == 0).then(pl.col("tos_h")).otherwise(pl.col("tos_a")).alias("mine_pos"),
        pl.when(pl.col("pos") == 0).then(pl.col("tos_a")).otherwise(pl.col("tos_h")).alias("mine_def"),
        ((pl.col("nto") == 1) & (pl.col("nto_team") == pl.col("posteam"))).cast(pl.Int8).alias("adj_pos"),
        ((pl.col("nto") == 1) & (pl.col("nto_team") != pl.col("posteam")) & pl.col("nto_team").is_not_null()).cast(pl.Int8).alias("adj_def"))
    raw = (t["mine_pos"] == t["posteam_timeouts_remaining"]) & (t["mine_def"] == t["defteam_timeouts_remaining"])
    adj = (t["mine_pos"] == t["posteam_timeouts_remaining"] + t["adj_pos"]) & (t["mine_def"] == t["defteam_timeouts_remaining"] + t["adj_def"])
    ok = raw | adj
    return {"states": t.height, "agree_as_is": int(raw.sum()), "agree_with_next_row_timeout_added": int((adj & ~raw).sum()),
            "neither": int((~ok).sum()), "share_neither": float(1 - ok.mean()) if t.height else None}


def tieout_flags(s: pl.DataFrame) -> np.ndarray:
    """True for states whose recount agrees with nflverse's timeout columns under neither convention (Amendment 2)."""
    mp = pl.when(pl.col("pos") == 0).then(pl.col("tos_h")).otherwise(pl.col("tos_a"))
    md = pl.when(pl.col("pos") == 0).then(pl.col("tos_a")).otherwise(pl.col("tos_h"))
    ap = ((pl.col("nto") == 1) & (pl.col("nto_team") == pl.col("posteam"))).cast(pl.Int8)
    ad = ((pl.col("nto") == 1) & (pl.col("nto_team") != pl.col("posteam")) & pl.col("nto_team").is_not_null()).cast(pl.Int8)
    raw = (mp == pl.col("posteam_timeouts_remaining")) & (md == pl.col("defteam_timeouts_remaining"))
    adj = (mp == pl.col("posteam_timeouts_remaining") + ap) & (md == pl.col("defteam_timeouts_remaining") + ad)
    out = s.select((~(raw | adj)).fill_null(False).alias("n"))["n"]
    return out.to_numpy()


def real_behavior(pbp: pl.DataFrame, s: pl.DataFrame) -> pl.DataFrame:
    """Real events from each state row to the end of the game (overtime included): kneels, spikes, timeouts (by the
    trailing team A, offense if tied, and the other team B) and onside kickoffs. Amendment 1, A1."""
    p = prep(pbp)
    sd = (pl.col("total_home_score").fill_null(0) - pl.col("total_away_score").fill_null(0))
    trailing = pl.when(sd < 0).then(pl.col("home_team")).when(sd > 0).then(pl.col("away_team")).otherwise(pl.col("posteam"))
    to = (pl.col("timeout").fill_null(0) == 1) & (pl.col("play_type") == "no_play")
    e = p.select("game_id", "play_id",
                 (pl.col("play_type") == "qb_kneel").cast(pl.Int32).alias("kneel"),
                 (pl.col("play_type") == "qb_spike").cast(pl.Int32).alias("spike"),
                 (to & (pl.col("timeout_team") == trailing)).cast(pl.Int32).alias("toA"),
                 (to & (pl.col("timeout_team") != trailing)).cast(pl.Int32).alias("toB"),
                 ((pl.col("play_type") == "kickoff") & pl.col("desc").str.contains("(?i)kicks onside")).cast(pl.Int32).alias("ons"))
    j = s.select("game_id", "mark", pl.col("play_id").alias("p0")).join(e, on="game_id").filter(pl.col("play_id") >= pl.col("p0"))
    return j.group_by("game_id", "mark").agg(*[pl.col(c).sum().alias("r_" + c) for c in ("kneel", "spike", "toA", "toB", "ons")])


# ---------------------------------------------------------------- scoring
def clip(p):
    return np.clip(np.asarray(p, float), EPS, 1 - EPS)


def log_loss(p, y):
    p = clip(p)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def brier(p, y):
    return (clip(p) - y) ** 2


def win_outcome(result):
    r = np.asarray(result, float)
    return np.where(r > 0, 1.0, np.where(r < 0, 0.0, 0.5))


def cover_outcome(result, spread):
    """1 home covers, 0 home does not, NaN push (dropped)."""
    d = np.asarray(result, float) - np.asarray(spread, float)
    return np.where(d > 0, 1.0, np.where(d < 0, 0.0, np.nan))


def sim_probs(home, away, spread):
    """home, away: (S, n) final points per state and run. Returns p_win and p_cover per state (Amendment: pushes dropped)."""
    n = home.shape[1]
    m = home.astype(float) - away
    w = (m > 0).sum(1) + 0.5 * (m == 0).sum(1)
    c = (m > spread[:, None]).sum(1)
    u = (m < spread[:, None]).sum(1)
    return (w + 0.5) / (n + 1), (c + 0.5) / (c + u + 1)


# ---------------------------------------------------------------- reference models (fit on 2016-2018 states)
def _tau(sec):
    return (np.asarray(sec, float) + 30.0) / 3600.0


def feats_win(s: pl.DataFrame) -> np.ndarray:
    r = np.sqrt(_tau(s["sec"].to_numpy()))
    d = (s["sc_h"] - s["sc_a"]).to_numpy().astype(float)
    poss = np.where(s["pos"].to_numpy() == 0, 1.0, -1.0)
    fp = poss * (50 - s["yl"].to_numpy().astype(float)) / 50
    return np.c_[np.ones(s.height), d / r, s["spread_line"].to_numpy().astype(float) * r, poss / r, fp / r]


def feats_cover(s: pl.DataFrame) -> np.ndarray:
    r = np.sqrt(_tau(s["sec"].to_numpy()))
    d = (s["sc_h"] - s["sc_a"]).to_numpy().astype(float)
    poss = np.where(s["pos"].to_numpy() == 0, 1.0, -1.0)
    fp = poss * (50 - s["yl"].to_numpy().astype(float)) / 50
    return np.c_[np.ones(s.height), (d - s["spread_line"].to_numpy().astype(float)) / r, poss / r, fp / r]


def fit_logit(X: np.ndarray, y: np.ndarray, iters: int = 100, tol: float = 1e-10) -> np.ndarray:
    """Unpenalized logistic regression by Newton steps; y may be fractional (0.5 for ties)."""
    b = np.zeros(X.shape[1])
    for _ in range(iters):
        p = 1 / (1 + np.exp(-X @ b))
        g = X.T @ (y - p)
        H = (X * (p * (1 - p))[:, None]).T @ X + 1e-9 * np.eye(len(b))
        step = np.linalg.solve(H, g)
        b += step
        if np.abs(step).max() < tol:
            break
    return b


def predict(X: np.ndarray, b: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-X @ b))


# ---------------------------------------------------------------- paired comparison and power
def paired(diff: np.ndarray, cl: np.ndarray, reps: int = 4000, seed: int = 7) -> dict:
    """Mean paired difference, 95% cluster-bootstrap interval, two-sided p, bootstrap standard error."""
    bs = PR.cluster_boot(diff, cl, reps, seed)
    return {"mean": float(diff.mean()), "lo": float(np.quantile(bs, 0.025)), "hi": float(np.quantile(bs, 0.975)),
            "p": PR.boot_p(bs), "se": float(bs.std()), "n": int(len(diff)), "clusters": int(len(np.unique(cl)))}


def mde(se: float, z1: float = 2.58, z2: float = 0.84) -> float:
    """Minimum detectable difference at 80% power at the first Holm step of five tests (alpha 0.01 two-sided)."""
    return (z1 + z2) * se


def holm(p: dict, alpha: float = 0.05) -> dict:
    return PR.holm(p, alpha)

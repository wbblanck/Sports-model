"""Rule extensions for the game simulator: timeouts, spikes, rule-based kneel-downs, onside kicks
(docs/gamesim_rules_preregistration.md). Rates are fitted from nflverse play-by-play of the fit seasons only
(2025 plus 2026 to date); the engine uses them only when `simulate(..., ext=Ext(...))` is given.

Time buckets (TB): quarters 2 and 4 by half seconds left, edges 60/120/180/300/600 -> 0..5; quarters 1 and 3 -> 6; overtime -> 7.
"""
from __future__ import annotations

import numpy as np
import polars as pl

from .league import scrimmage

TB_EDGES = np.array([60, 120, 180, 300, 600])
ONS_T_EDGES = np.array([120, 300, 600, 900])     # fourth quarter only, by game seconds left; everything else = 4
W = 20.0


def b_tb(qtr, half_sec, ot=None):
    qtr, hs = np.asarray(qtr), np.asarray(half_sec)
    t = np.searchsorted(TB_EDGES, hs, side="left")
    t = np.where((qtr == 2) | (qtr == 4), t, 6)
    if ot is not None:
        t = np.where(ot, 7, t)
    return np.where(qtr >= 5, 7, t)


def b_mb(x):
    """Kicking team's deficit -> 0 not trailing, 1 trails 1-8, 2 trails 9-16, 3 trails 17+."""
    x = np.asarray(x)
    return np.where(x <= 0, 0, np.where(x <= 8, 1, np.where(x <= 16, 2, 3)))


def b_ons_t(qtr, game_sec):
    qtr, g = np.asarray(qtr), np.asarray(game_sec)
    return np.where(qtr == 4, np.searchsorted(ONS_T_EDGES, g, side="left"), 4)


def kneel_ok(game_sec, down, opp_timeouts):
    """Rule-based victory formation: the kneel-downs left (this down through 3rd) can run the clock out given the
    defense's timeouts (40 s per kneel, 3 s when the defense takes a timeout after it). With no defensive timeouts this
    is the old "2:00 left" rule."""
    k = 4 - np.asarray(down)
    used = np.minimum(np.asarray(opp_timeouts), k)
    return np.asarray(game_sec) <= 40.0 * (k - used) + 3.0 * used


def _smooth(num, den, base, w=W):
    return (num + w * base) / (den + w)


def _timeouts_left(p: pl.DataFrame):
    """Timeouts each side has left before every row, counted from the timeout rows themselves (the file's own
    remaining-timeouts columns already include a timeout taken right after the row). Three per half, two in overtime."""
    gid, qtr = p["game_id"].to_list(), p["qtr"].to_list()
    to, tt = p["timeout"].fill_null(0).to_list(), p["timeout_team"].to_list()
    po, de = p["posteam"].to_list(), p["defteam"].to_list()
    lp, ld = [], []
    used, cur = {}, None
    for g, q, t, team, a, b in zip(gid, qtr, to, tt, po, de):
        h = 1 if q <= 2 else (2 if q <= 4 else 3)
        if (g, h) != cur:
            cur, used = (g, h), {}
        cap = 2 if h == 3 else 3
        lp.append(cap - used.get(a, 0) if a else cap)
        ld.append(cap - used.get(b, 0) if b else cap)
        if t == 1 and team:
            used[team] = used.get(team, 0) + 1
    return pl.Series("tl_pos", lp), pl.Series("tl_def", ld)


def _prep(pbp: pl.DataFrame) -> pl.DataFrame:
    p = pbp.filter(pl.col("season_type") == "REG", pl.col("play_type").is_not_null()).sort("game_id", "play_id")
    p = p.with_columns(*_timeouts_left(p))
    over = lambda e: e.over("game_id")  # noqa: E731
    return p.with_columns(
        over(pl.col("timeout").fill_null(0).shift(-1)).alias("nto"),
        over(pl.col("timeout_team").shift(-1)).alias("nto_team"),
        over(pl.col("game_seconds_remaining").shift(-1)).alias("g_next"),
        over(pl.col("qtr").shift(-1)).alias("q_next"),
        over(pl.col("play_type").shift(1)).alias("prev_type"),
        over(pl.col("timeout").fill_null(0).shift(1)).alias("prev_to"),
        over(pl.col("posteam").shift(1)).alias("prev_pos"))


def _stop(p: pl.DataFrame):
    return ((p["incomplete_pass"].fill_null(0) == 1) | (p["touchdown"].fill_null(0) == 1) | (p["interception"].fill_null(0) == 1)
            | (p["fumble_lost"].fill_null(0) == 1) | (p["penalty"].fill_null(0) == 1)).to_numpy()


def fit(pbp: pl.DataFrame) -> dict:
    p = _prep(pbp)
    T: dict = {}
    snap = p.filter(pl.col("play_type").is_in(["pass", "run"]) | ((pl.col("play_type") == "no_play") & (pl.col("penalty").fill_null(0) == 1)
                                                                   & (pl.col("timeout").fill_null(0) == 0)))
    stop = _stop(snap)
    nto = snap["nto"].to_numpy() == 1
    g, hs, q, sd = (snap[c].to_numpy().astype(float) for c in ("game_seconds_remaining", "half_seconds_remaining", "qtr", "score_differential"))
    sd = np.nan_to_num(sd)
    # ---- seconds per snap: clock running / stopped / running play followed by a timeout, by situation
    sit = np.where((q == 2) & (hs <= 120), 3, np.where((q >= 4) & (g <= 300), np.where(sd < 0, 1, 2), 0))
    dt = snap["game_seconds_remaining"].to_numpy() - snap["g_next"].to_numpy()
    ok = (snap["q_next"].to_numpy() == snap["qtr"].to_numpy()) & (dt >= 0) & (dt <= 60)
    cls = np.where(stop, 1, np.where(nto, 2, 0))
    secs = np.full((3, 4), 30.0)
    for a in range(3):
        for b in range(4):
            m = ok & (cls == a) & (sit == b)
            if m.sum() >= 5:
                secs[a, b] = float(dt[m].mean())
    T["secs_ext"] = secs.tolist()
    # ---- timeout calls after a scrimmage snap that did not end in a score or turnover. Team A = trailing team
    # (offense if tied), B = the other. First index: 0 clock kept running, 1 clock already stopped (incompletion, penalty)
    run = snap.filter((pl.col("touchdown").fill_null(0) == 0) & (pl.col("interception").fill_null(0) == 0)
                      & (pl.col("fumble_lost").fill_null(0) == 0))
    sc_ = (run["incomplete_pass"].fill_null(0) == 1).to_numpy() | (run["penalty"].fill_null(0) == 1).to_numpy()
    sdr = np.nan_to_num(run["score_differential"].to_numpy().astype(float))
    pos, dfn = run["posteam"].to_list(), run["defteam"].to_list()
    A = np.array([d if s_ > 0 else o for o, d, s_ in zip(pos, dfn, sdr)])
    Bt = np.array([o if s_ > 0 else d for o, d, s_ in zip(pos, dfn, sdr)])
    tos_o, tos_d = run["tl_pos"].to_numpy().astype(int), run["tl_def"].to_numpy().astype(int)
    tA = np.where(sdr > 0, tos_d, tos_o)
    tB = np.where(sdr > 0, tos_o, tos_d)
    c = np.where(sdr < 0, 0, np.where(sdr > 0, 1, 2))
    tb = b_tb(run["qtr"].to_numpy().astype(float), run["half_seconds_remaining"].to_numpy().astype(float))
    nt = run["nto"].to_numpy() == 1
    team = np.array(run["nto_team"].fill_null("").to_list())
    for name, who, tt in (("to_A", A, tA), ("to_B", Bt, tB)):
        num, den = np.zeros((2, 8, 3, 4)), np.zeros((2, 8, 3, 4))
        called = nt & (team == who)
        t = np.clip(tt, 0, 3)
        np.add.at(num, (sc_.astype(int), tb, c, t), called)
        np.add.at(den, (sc_.astype(int), tb, c, t), 1)
        base = np.array([[num[k, i, :, 1:].sum() / max(den[k, i, :, 1:].sum(), 1) for i in range(8)] for k in range(2)])[:, :, None, None]
        tab = _smooth(num, den, base)
        tab[:, :, :, 0] = 0.0
        T[name] = tab.tolist()
    T["to_per_game_real"] = float(p.filter(pl.col("timeout") == 1, pl.col("play_type") == "no_play").height / p["game_id"].n_unique())
    # ---- spikes: after a clock-running snap by the same offense, offense not leading, downs 1-3
    # the previous snap must have left the clock running: previous row not an incompletion, touchdown or penalty
    prev = p.with_columns(pl.col("incomplete_pass").shift(1).over("game_id").fill_null(0).alias("p_inc"),
                          pl.col("touchdown").shift(1).over("game_id").fill_null(0).alias("p_td"),
                          pl.col("penalty").shift(1).over("game_id").fill_null(0).alias("p_pen"))
    sp = prev.filter(pl.col("play_type").is_in(["pass", "run", "qb_spike"]), (pl.col("down") <= 3),
                     pl.col("prev_type").is_in(["pass", "run"]), pl.col("prev_to") == 0, pl.col("prev_pos") == pl.col("posteam"),
                     pl.col("p_inc") == 0, pl.col("p_td") == 0, pl.col("p_pen") == 0,
                     pl.col("score_differential").fill_null(0) <= 0)
    tbs = b_tb(sp["qtr"].to_numpy().astype(float), sp["half_seconds_remaining"].to_numpy().astype(float))
    dn = sp["down"].to_numpy().astype(int) - 1
    tf = (sp["tl_pos"].to_numpy() > 0).astype(int)
    isp = (sp["play_type"] == "qb_spike").to_numpy().astype(float)
    num, den = np.zeros((8, 3, 2)), np.zeros((8, 3, 2))
    np.add.at(num, (tbs, dn, tf), isp)
    np.add.at(den, (tbs, dn, tf), 1)
    base = np.array([num[i].sum() / max(den[i].sum(), 1) for i in range(8)])[:, None, None]
    T["spike"] = _smooth(num, den, base, 10.0).tolist()
    spk = p.filter(pl.col("play_type") == "qb_spike")
    dts = (spk["game_seconds_remaining"] - spk["g_next"]).to_numpy()
    dts = dts[(spk["q_next"].to_numpy() == spk["qtr"].to_numpy()) & (dts >= 0) & (dts <= 60)]
    T["spike_secs"] = float(dts.mean())
    # ---- onside kicks (kickoff rows: posteam is the receiving team)
    nx = p.with_columns(pl.col("yardline_100").shift(-1).over("game_id").alias("y1"),
                        pl.col("posteam").shift(-1).over("game_id").alias("pt1"))
    nx = nx.with_columns(pl.col("y1").fill_null(strategy="backward").over("game_id"),
                         pl.col("pt1").fill_null(strategy="backward").over("game_id"))
    ko = nx.filter(pl.col("play_type") == "kickoff").with_columns(pl.col("desc").str.contains("(?i)kicks onside").alias("ons"))
    x = np.nan_to_num(ko["score_differential"].to_numpy().astype(float))
    mb = b_mb(x)
    tbo = b_ons_t(ko["qtr"].to_numpy().astype(float), ko["game_seconds_remaining"].to_numpy().astype(float))
    ons = ko["ons"].fill_null(False).to_numpy().astype(float)
    num, den = np.zeros((4, 5)), np.zeros((4, 5))
    np.add.at(num, (mb, tbo), ons)
    np.add.at(den, (mb, tbo), 1)
    base = np.array([num[i].sum() / max(den[i].sum(), 1) for i in range(4)])[:, None]
    tab = _smooth(num, den, base, 5.0)
    tab[0, :] = 0.0
    tab[:, 4] = 0.0     # only the fourth quarter
    T["ons_p"] = tab.tolist()
    oks = ko.filter(pl.col("ons"), pl.col("y1").is_not_null())
    rec = (oks["own_kickoff_recovery"].fill_null(0) == 1).to_numpy()
    T["ons_succ"] = float(rec.mean()) if len(rec) else 0.1
    T["ons_succ_pool"] = oks["y1"].to_numpy()[rec].astype(float).tolist()      # kicking team's yardline_100 after recovery
    T["ons_fail_pool"] = oks["y1"].to_numpy()[~rec].astype(float).tolist()     # receiving team's yardline_100 after a failed try
    T["ons_n"] = int(len(rec))
    return T


class Ext:
    """Fitted rule tables as numpy arrays for the engine."""

    def __init__(self, T: dict, fix=None, to_late: float = 1.0):
        self.to_late = float(to_late)          # multiplier on both timeout chances in the last 5:00 of Q4 (docs/gamesim_five_piece_preregistration.md); 1 = off
        self.fix = fix                         # nflbet.gamesim.fix.Fix or None (docs/gamesim_fix_preregistration.md)
        self.secs = np.array(T["secs_ext"])
        self.clock_mult = float(T.get("clock_mult", 1.0))
        self.to_a, self.to_b = np.array(T["to_A"]), np.array(T["to_B"])
        self.spike, self.spike_secs = np.array(T["spike"]), float(T["spike_secs"])
        self.ons_p, self.ons_succ = np.array(T["ons_p"]), float(T["ons_succ"])
        self.ons_succ_pool = np.array(T["ons_succ_pool"], float)
        self.ons_fail_pool = np.array(T["ons_fail_pool"], float)

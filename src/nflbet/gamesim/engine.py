"""Vectorized snap-by-snap game engine (docs/gamesim_preregistration.md).

Simulates many games at once: every array has one entry per (game, simulation). Team factors arrive as arrays
indexed [element, side] with side 0 = home, 1 = away. Timeouts are not tracked one by one; their average effect on
the clock is inside the league seconds-per-snap table (disclosed in the report).
"""
from __future__ import annotations

import numpy as np

from . import league as L
from . import fix as FX
from . import rules as RU

FACTORS = ("sack", "scr", "int", "comp", "ypc", "ypr", "proe")


def _logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def _sig(x):
    return 1 / (1 + np.exp(-x))


class Tables:
    """League tables as numpy arrays, plus per-season kickoff start positions and extra-point rates."""

    def __init__(self, T: dict):
        self.pass_prob = np.array(T["pass_prob"])
        self.pass_yl = np.array(T["pass_yl_shift"])
        self.db = np.array(T["db_outcome"])
        self.comp_y = [np.array(x, float) for x in T["comp_yards"]]
        self.scr_y = [np.array(x, float) for x in T["scr_yards"]]
        self.run_y = [np.array(x, float) for x in T["run_yards"]]
        self.sack_y = np.array(T["sack_yards"], float)
        self.int_net = np.array(T["int_net"], float)
        self.int_td, self.fum = T["int_td"], (T["fumble_comp"], T["fumble_sack"], T["fumble_run"])
        self.fum_td, self.kick_td = T["fumble_td"], T["kick_td"]
        self.pen = (T["pen_rate"], T["pen_def_share"], T["pen_def_first"])
        self.pen_def_y, self.pen_off_y = np.array(T["pen_def_yards"], float), np.array(T["pen_off_yards"], float)
        self.fourth = np.array(T["fourth"])
        self.fg = np.array(T["fg_make"])
        self.punt = [np.array(x, float) for x in T["punt_recv"]]
        self.punt_td = T["punt_td"]
        self.two_go, self.two_ok = np.array(T["two_go"]), T["two_success"]
        self.secs = np.array(T["secs"])


def _draw(rng, pools, bucket):
    """One value per element from pools[bucket[i]]."""
    out = np.empty(len(bucket))
    for b in np.unique(bucket):
        m = bucket == b
        pool = pools[b]
        out[m] = pool[rng.integers(0, len(pool), m.sum())]
    return out


# yard-line bins for the localization counters: 1, 2, 3, 4-5, 6-10, 11-20, 21-30, ..., 91-99 (docs/gamesim_td_localize_preregistration.md)
LOC_EDGES = np.array([1, 2, 3, 4, 6, 11, 21, 31, 41, 51, 61, 71, 81, 91, 100])


def simulate(tb: Tables, off: dict, dfn: dict, kick: tuple, xp: np.ndarray, season: np.ndarray, hfa: float,
             seed: int = 0, clock_mult: float = 1.0, max_steps: int = 600, stats: dict | None = None,
             counts: dict | None = None, roster: dict | None = None,
             cover: dict | None = None, ext=None, stm: dict | None = None, tempo: np.ndarray | None = None,
             start: dict | None = None, trace: list | None = None, plays: list | None = None):
    """off[f] / dfn[f]: arrays (N, 2) of log-odds shifts (sack, scr, int, comp, proe) or log yard scales (ypc, ypr)
    for each element's home (0) and away (1) team. kick: (pools, ids): kickoff start pools (yardline_100 of the
    receiving team) and each element's pool index; xp: (N,) extra-point rate. Returns home and away points, arrays (N,).

    roster (optional, docs/gamesim_players_preregistration.md): per element and side,
      tcum (N, 2, K) cumulative target shares, cshift (N, 2, K) catch log-odds shift, yscale (N, 2, K) catch-yard scale,
      rcum (N, 2, Kc) cumulative designed-run shares (slot 0 = the passer), rscale (N, 2, Kc) run-yard scale.
    Every throw is credited to a receiver slot and every designed run to a rusher slot; scrambles and kneels go to
    slot 0. Player stats are returned in roster['out']. With `cover`, roster may also carry tcum_m / tcum_z (cumulative
    shares on man / zone dropbacks) and ymul (N, 2, K, 2) yard multipliers by coverage.

    cover (optional, docs/gamesim_coverage_preregistration.md): m (N, 2) man rate of each side's defense, and
      sp (N, 2, 2, 4) each side's offense deviations [coverage man/zone][comp, int, sack, ypc]. Each dropback draws
      man with the defense's rate and shifts the offense's pass factors by its split.

    ext (optional, docs/gamesim_rules_preregistration.md, an `nflbet.gamesim.rules.Ext`): timeouts (3 per half, 2 in
      overtime), spikes, rule-based kneel-downs, onside kicks, and no try after a game-ending overtime touchdown.
      With ext=None the engine is exactly as before.

    stm (optional, docs/gamesim_special_teams_preregistration.md): arrays (N, 2) for each element's home (0) and away (1) team:
      fg_k, fg_d (logit shifts on the make probability: kicker's own number plus the defending team's), pt_k, pt_r (yards added to the
      receiving team's start after a punt), ko_r, ko_k (yards added to the receiver's kickoff start). Applied only where the shift is
      not zero and with no extra random draws, so stm=None or all zeros is bit-identical to the engine without it.

    tempo (optional, docs/gamesim_tempo_preregistration.md): (N, 2) log multipliers on the seconds of every scrimmage snap,
      by the side on offense (column 0 = home, 1 = away), applied before the clock scalar. None = engine unchanged. With counts,
      counts['snaps'] (N,) holds each element's scrimmage snap count (pass, run, accepted-penalty snaps; no kneels or spikes).

    start (optional, docs/gamesim_state_preregistration.md): begin from a real mid-game state in regulation instead of the opening
      kickoff: score, sec, pos, recv1, half2, yl, down, togo, tos and rc (clock running after the previous snap). None = engine unchanged.

    plays (optional, record only, no random draw): receives every step of every game, see nflbet.gamesim.replays.PLAY_COLS."""
    rng = np.random.default_rng(seed)
    N = len(xp)
    ar = np.arange(N)
    score = np.zeros((N, 2))
    sec = np.full(N, 3600.0)
    recv1 = rng.integers(0, 2, N)
    pos = recv1.copy()
    half2 = np.zeros(N, bool)
    ot = np.zeros(N, bool)
    ot_poss = np.zeros(N, int)
    done = np.zeros(N, bool)
    kpools, kid = [np.asarray(k, float) for k in kick[0]], np.asarray(kick[1])
    kmax = np.array([k.max() for k in kpools])
    yl = _draw(rng, kpools, kid)
    down = np.ones(N, int)
    togo = np.full(N, 10.0)
    ot_len = np.where(season <= 2016, 900.0, 600.0)
    both_poss = season >= 2025
    tos = np.full((N, 2), 3)                 # timeouts left per side (used only with ext)
    rc = np.zeros(N, bool)                   # the last snap left the clock running (spikes need it)
    rc_team = np.zeros(N, int)
    xc = {"to": 0.0, "spike": 0.0, "kneel": 0.0, "ons": 0.0, "ons_rec": 0.0, "tos_min": 3, "tos_max": 3}
    dg = {}                                  # diagnostic counters (only filled when stats is passed; no effect on the simulation)
    dgb = {}                                 # binned diagnostic counters
    zf = np.zeros(N, bool)                   # drive has entered the zone (ball 1-10 out); zone counters only, docs/gamesim_in10_preregistration.md
    zb = np.zeros(N, int)                    # entry yard-line bin: 0 = 1-3, 1 = 4-6, 2 = 7-10
    zin = np.zeros(N, bool)
    dmin = np.full(N, 1000.0)                # closest the ball has been to the goal at a state start in this drive (progress counters, docs/gamesim_progress_preregistration.md)
    zfs = np.zeros(N, bool)                  # drive-level: the drive has entered the zone (outcome counters; amendment 1 of docs/gamesim_in10_preregistration.md)

    def acc(k, v):
        if stats is not None:
            dg[k] = dg.get(k, 0.0) + float(v)

    def dg_arr(k, two_d):          # binned counters by pre-snap yard line (and down), see LOC_EDGES
        if k not in dgb:
            dgb[k] = np.zeros((len(LOC_EDGES) - 1, 4) if two_d else len(LOC_EDGES) - 1)
        return dgb[k]

    ret_td = np.zeros(N, bool)
    npos = np.zeros(1)
    rz = np.zeros(N, bool)
    rzc = np.zeros(2)

    def kickoff(m, to):            # elements m: team `to` receives; a return TD is scored at the next step
        pos[m] = to[m] if isinstance(to, np.ndarray) else to
        yl[m] = _draw(rng, kpools, kid)[m]
        if stm is not None:
            rcv_i = np.asarray(to) if np.ndim(to) else np.full(N, to)
            sh = stm["ko_r"][ar, rcv_i] + stm["ko_k"][ar, 1 - rcv_i]
            mm = m & (sh != 0)
            if mm.any():
                yl[mm] = np.clip(yl[mm] + sh[mm], 1, np.maximum(kmax[kid][mm], yl[mm]))
        down[m] = 1
        togo[m] = 10.0
        ret_td[m] = rng.random(m.sum()) < tb.kick_td
        npos[0] += m.sum(); rz[m] = False; zf[m] = False; dmin[m] = 1000.0
        if ext is not None:                # a trailing kicking team may try an onside kick (fourth quarter only)
            rcv = np.asarray(to) if np.ndim(to) else np.full(N, to)
            kicker = 1 - rcv
            lead_r = score[ar, rcv] - score[ar, kicker]
            tbo = RU.b_ons_t(np.where(~ot & (sec <= 900), 4, 1), sec)
            go = m & ~ot & (rng.random(N) < ext.ons_p[RU.b_mb(lead_r), tbo])
            if go.any():
                rec = go & (rng.random(N) < ext.ons_succ)
                fail = go & ~rec
                xc["ons"] += go.sum(); xc["ons_rec"] += rec.sum()
                ret_td[go] = False
                pos[rec] = kicker[rec]
                yl[rec] = ext.ons_succ_pool[rng.integers(0, len(ext.ons_succ_pool), N)][rec]
                yl[fail] = ext.ons_fail_pool[rng.integers(0, len(ext.ons_fail_pool), N)][fail]
        if stats is not None:
            ks = m & ~ret_td
            acc("start_ko_n", ks.sum()); acc("start_ko_y", yl[ks].sum())

    def change(m, new_yl, kind="to"):   # possession changes on elements m, new offense at new_yl
        pos[m] = 1 - pos[m]
        yl[m] = np.clip(new_yl[m], 1, 99)
        down[m] = 1
        togo[m] = np.minimum(10.0, yl[m])
        acc("start_" + kind + "_n", m.sum()); acc("start_" + kind + "_y", yl[m].sum())
        ot_poss[m & ot] += 1
        npos[0] += m.sum(); rz[m] = False; zf[m] = False; dmin[m] = 1000.0

    def ot_end(m, scorer, tdf):
        """Elements of m whose overtime ends given the current score, possession count and whether it was a touchdown."""
        lead = score[ar, scorer] > score[ar, 1 - scorer]
        first = ot_poss == 1
        return m & ((~first & (score[:, 0] != score[:, 1]) & ~both_poss)
                    | (first & ~both_poss & tdf)
                    | ((ot_poss == 2) & lead)
                    | ((ot_poss >= 3) & (score[:, 0] != score[:, 1])))

    def check_ot(m_score, scorer):
        """After a score on elements m_score in overtime: decide whether the game ends."""
        done[ot_end(m_score & ot & ~done, scorer, tdflag)] = True

    def check_ot_change(m):
        """Possession just changed on m in overtime: second team's possession over with a lead decided -> end."""
        mm = m & ot & ~done & (ot_poss >= 3) & (score[:, 0] != score[:, 1])
        done[mm] = True

    c_att = np.zeros((N, 2), np.int16)
    c_car = np.zeros((N, 2), np.int16)
    c_snap = np.zeros(N, np.int32)
    q_sc = np.zeros((N, 4, 2), np.int16)
    tdflag = np.zeros(N, bool)
    if roster is not None:
        K, Kc = roster["tcum"].shape[2], roster["rcum"].shape[2]
        P_ = {k: np.zeros((N, 2, K), np.int16) for k in ("tgt", "rec", "ryd")}
        P_.update({k: np.zeros((N, 2, Kc), np.int16) for k in ("car", "uyd")})
        P_.update({k: np.zeros((N, 2), np.int16) for k in ("cmp", "pyd")})
        # record only, from the same plays (no random number is drawn for them): touchdowns, interceptions, longest gains
        P_.update({k: np.zeros((N, 2, K), np.int16) for k in ("rtd", "rlng")})
        P_.update({k: np.zeros((N, 2, Kc), np.int16) for k in ("utd", "ulng")})
        P_.update({k: np.zeros((N, 2), np.int16) for k in ("ptd", "int", "clng")})
    st_ = {k: 0.0 for k in ('snap', 'd3', 'c3', 'yds', 'td', 'fg', 'fga', 'punt', 'int', 'fum', 'sack', 'comp', 'inc', 'run', 'scr', 'pen', 'tod')}
    if start is not None:
        score[:], sec[:], pos[:], recv1[:] = start["score"], start["sec"], start["pos"], start["recv1"]
        half2[:], yl[:], down[:], togo[:], tos[:] = start["half2"], start["yl"], start["down"], start["togo"], start["tos"]
        rc[:], rc_team[:] = start.get("rc", False), start["pos"]
    for _ in range(max_steps):
        act = ~done
        if not act.any():
            break
        # ---- period transitions
        h2 = act & ~ot & ~half2 & (sec <= 1800)
        if h2.any():
            half2[h2] = True
            tos[h2] = 3
            kickoff(h2, 1 - recv1)
        endreg = act & ~ot & (sec <= 0)
        if endreg.any():
            q_sc[endreg, 3] = score[endreg]
            fin = endreg & (score[:, 0] != score[:, 1])
            done[fin] = True
            st = endreg & ~fin
            ot[st] = True
            sec[st] = ot_len[st]
            ot_poss[st] = 1
            tos[st] = 2
            kickoff(st, rng.integers(0, 2, N))
        endot = act & ot & (sec <= 0)
        done[endot] = True
        act = ~done
        if not act.any():
            break
        p = pos                     # an alias: changes of possession later in the step change p too
        p_start = pos.copy()        # the team that had the ball when the step began
        p0 = pos.copy() if tempo is not None else None
        was = None if plays is None else (sec.copy(), yl.copy(), down.copy(), togo.copy(), score.copy())    # record only
        sdiff = score[ar, p] - score[ar, 1 - p]
        qtr = np.where(ot, 5, np.clip(4 - ((sec - 1) // 900).astype(int), 1, 4))
        half_sec = np.where(sec > 1800, sec - 1800, sec)
        gsec = np.where(ot, np.minimum(sec, 300), sec)
        tm = L.b_time(gsec, half_sec, np.minimum(qtr, 4))
        tdflag[:] = False
        o = {f: off[f][ar, p] + dfn[f][ar, 1 - p] for f in FACTORS}
        home_off = p == 0
        yscale = np.where(home_off, np.exp(hfa), np.exp(-hfa))
        # ---- choose the play
        is4 = act & (down == 4)
        ch = np.zeros(N, int)            # 0 scrimmage, 1 punt, 2 field goal
        t_fg, t_gave = np.zeros(N, bool), np.zeros(N, bool)    # record only (trace): made field goal; ball given away
        if is4.any():
            pr = tb.fourth[L.b_yl4(yl), L.b_togo(togo), L.b_sit4(sdiff, gsec, np.minimum(qtr, 4))]
            u = rng.random(N)
            ch = np.where(is4, np.where(u < pr[:, 0], 0, np.where(u < pr[:, 0] + pr[:, 1], 1, 2)), 0)
            ch = np.where(is4 & (yl > 60) & (ch == 2), 1, ch)       # no 78+ yard field goals
        # end of a half: kick a field goal on any down when in range and it matters
        last = act & (half_sec <= 20) & (yl <= 40) & (((qtr == 2) & ~ot) | ((qtr >= 4) & (sdiff >= -3) & (sdiff <= 0)))
        ch = np.where(last, 2, ch)
        # victory formation: leading in the last 2 minutes of the 4th quarter or overtime
        if ext is None:
            kneel = act & (qtr >= 4) & (gsec <= 120) & (sdiff > 0) & (down < 4) & ~last
        else:      # kneel when the downs left can run out the clock given the defense's timeouts
            kneel = act & ~ot & (qtr >= 4) & (sdiff > 0) & (down < 4) & ~last & RU.kneel_ok(gsec, down, tos[ar, 1 - p])
        stopped = np.zeros(N, bool)
        scored_td = np.zeros(N, bool)
        rtd = act & ret_td
        acc("td_kr", rtd.sum())
        ret_td[:] = False
        if rtd.any():
            scored_td |= rtd
            ch = np.where(rtd, -1, ch)
        if stats is not None:       # fourth-down decisions inside the 10
            d4 = act & (down == 4) & (yl <= 10) & ~rtd & ~kneel
            acc("d4_n", d4.sum()); acc("d4_go", (d4 & (ch == 0)).sum())
            acc("d4_punt", (d4 & (ch == 1)).sum()); acc("d4_fg", (d4 & (ch == 2)).sum())
        if kneel.any():
            ch = np.where(kneel, -2, ch)
            yl[kneel] += 1
            togo[kneel] += 1
            down[kneel] += 1
            if roster is not None:
                P_["car"][ar[kneel], p[kneel], 0] += 1
                P_["uyd"][ar[kneel], p[kneel], 0] -= 1
        spk = np.zeros(N, bool)
        if ext is not None:                # spike: clock running after the offense's last snap, offense not leading
            spk = (act & rc & (rc_team == p) & (down <= 3) & (sdiff <= 0) & (ch == 0) & ~kneel & ~last & ~rtd
                   & (rng.random(N) < ext.spike[RU.b_tb(qtr, half_sec, ot), np.clip(down - 1, 0, 2), (tos[ar, p] > 0).astype(int)]))
            if spk.any():
                ch = np.where(spk, -3, ch)
                down[spk] += 1
                xc["spike"] += spk.sum()
        zs = np.zeros(N, bool)
        if stats is not None:       # progress counters: drives reaching each 10-yard line
            sa = act & ~rtd & ~kneel & ~spk & (yl >= 1) & (yl <= 99)
            nmin = np.where(sa, np.minimum(dmin, yl), dmin)
            for ln in range(100, 0, -10):
                acc(f"p_r{ln}", (sa & (dmin > ln) & (nmin <= ln)).sum())
            dmin = nmin
        if stats is not None:       # zone states and entries (ball 1-10 out at the start of a pass, run, field goal, punt or penalty step)
            zs = act & (yl >= 1) & (yl <= 10) & ~rtd & ~kneel & ~spk
            newz = zs & ~zf
            zb[newz] = np.where(yl[newz] <= 3, 0, np.where(yl[newz] <= 6, 1, 2))
            zf |= zs
            zin = zf & zs
            zfs = zf.copy()
            acc("z_entries", newz.sum()); acc("z_states", zs.sum())
            for k in range(3):
                acc(f"z_e{k}", (newz & (zb == k)).sum())
        changed = np.zeros(N, bool)
        new_yl = yl.copy()
        # ---- field goals
        fgm = act & (ch == 2)
        if fgm.any():
            dist = yl + 18
            fgp = tb.fg[np.clip(np.searchsorted(L.FGD, dist), 0, len(tb.fg) - 1)]
            if stm is not None:
                sh = stm["fg_k"][ar, p] + stm["fg_d"][ar, 1 - p]
                fgp = np.where(sh != 0, 1 / (1 + np.exp(-(np.log(fgp / (1 - fgp)) + sh))), fgp)
            make = rng.random(N) < fgp
            good = fgm & make
            score[ar[good], p[good]] += 3
            stopped |= fgm
            tdflag[:] = False
            check_ot(good, p)
            kickoff(good & ~done, 1 - p)
            changed |= good
            ot_poss[good & ot & ~done] += 1
            miss = fgm & ~make
            t_fg |= good
            t_gave |= miss
            acc("fg_good", good.sum()); acc("fg_miss", miss.sum())
            acc("z_fg", (good & zfs).sum()); acc("z_fgmiss", (miss & zfs).sum()); acc("z_fgtry", (fgm & zin).sum())
            new_yl[miss] = np.minimum(80, 100 - (yl[miss] + 7))
            change(miss, new_yl, "miss")
            check_ot_change(miss)
            changed |= miss
        # ---- punts
        pm = act & (ch == 1)
        if pm.any():
            ptd = pm & (rng.random(N) < tb.punt_td)
            r = _draw(rng, tb.punt, np.searchsorted(L.PUNTYL, yl))
            normal = pm & ~ptd
            acc("punts", pm.sum()); acc("td_pr", ptd.sum())
            new_yl[normal] = r[normal]
            if stm is not None:
                sh = stm["pt_k"][ar, p] + stm["pt_r"][ar, 1 - p]
                adj = np.where(sh > 0, np.minimum(r + sh, np.maximum(80.0, r)), np.maximum(r + sh, 1.0))
                new_yl[normal] = np.where(sh != 0, adj, r)[normal]
            change(normal, new_yl, "punt")
            check_ot_change(normal)
            changed |= pm
            stopped |= pm
            t_gave |= pm
            if ptd.any():
                pos[ptd] = 1 - pos[ptd]
                ot_poss[ptd & ot] += 1
                scored_td |= ptd
        # ---- scrimmage snaps
        sm = act & (ch == 0)
        if counts is not None:
            c_snap += sm
        yards = np.zeros(N)
        turnover = np.zeros(N, bool)
        pen = sm & (rng.random(N) < tb.pen[0])
        if pen.any():
            dpen = pen & (rng.random(N) < tb.pen[1])
            opn = pen & ~dpen
            dy = _draw(rng, [tb.pen_def_y], np.zeros(N, int))
            dy = np.minimum(dy, np.ceil(yl / 2))
            auto = dpen & ((rng.random(N) < tb.pen[2]) | (dy >= togo))
            yl[dpen] -= dy[dpen]
            togo[dpen] -= dy[dpen]
            down[auto] = 1
            togo[auto] = np.minimum(10.0, yl[auto])
            oy = _draw(rng, [tb.pen_off_y], np.zeros(N, int))
            oy = np.minimum(oy, np.floor((100 - yl) / 2))
            yl[opn] += oy[opn]
            togo[opn] += oy[opn]
            stopped |= pen
        play = sm & ~pen
        if stats is not None:
            acc("z_pen", (pen & zin).sum())
            for k in range(3):
                acc(f"z_s{k}", (play & zin & (zb == k)).sum())
            acc("z_snaps", (play & zin).sum())
        down_pre, togo_pre = down.copy(), togo.copy()
        yl_pre = yl.copy()
        if play.any():
            dn = np.clip(down - 1, 0, 2)
            pp = tb.pass_prob[dn, L.b_togo(togo), L.b_sdiff(sdiff), tm]
            fx = None if ext is None else ext.fix
            ysh = tb.pass_yl[dn, L.b_yard(yl)]
            if fx is not None and fx.pshift_on:       # exact-yard-line residual shift inside the 10
                ysh = np.where(yl <= 10, fx.pshift[dn, np.clip(yl.astype(int) - 1, 0, 9)], ysh)
            isp = play & (rng.random(N) < _sig(_logit(pp) + ysh + o["proe"]))
            run = play & ~isp
            yb = L.b_yard(yl)
            base = tb.db[yb]
            dv = np.zeros((N, 4))
            if cover is not None:
                man = rng.random(N) < cover["m"][ar, 1 - p]
                cz = np.where(man, 0, 1)
                dv = cover["sp"][ar, p, cz]
            ps = _sig(_logit(base[:, 0]) + o["sack"] + dv[:, 2])
            rest = 1 - base[:, 0]
            pscr = _sig(_logit(base[:, 1] / rest) + o["scr"])
            att = (base[:, 2] + base[:, 3] + base[:, 4])
            pint = _sig(_logit(base[:, 2] / att) + o["int"] + dv[:, 1])
            pcomp = _sig(_logit(base[:, 3] / (base[:, 3] + base[:, 4])) + o["comp"] + dv[:, 0])
            if roster is not None:
                tc = roster["tcum"][ar, p]
                if cover is not None and "tcum_m" in roster:
                    tc = np.where(man[:, None], roster["tcum_m"][ar, p], roster["tcum_z"][ar, p])
                ri = np.minimum((rng.random(N)[:, None] > tc).sum(1), K - 1)
                ci = np.minimum((rng.random(N)[:, None] > roster["rcum"][ar, p]).sum(1), Kc - 1)
                pcomp = _sig(_logit(pcomp) + roster["cshift"][ar, p, ri])
            u1, u2, u3, u4 = rng.random((4, N))
            sack = isp & (u1 < ps)
            scr = isp & ~sack & (u2 < pscr)
            thr = isp & ~sack & ~scr
            intc = thr & (u3 < pint)
            comp = thr & ~intc & (u4 < pcomp)
            inc = thr & ~intc & ~comp
            c_att[ar[thr], p[thr]] += 1
            rs = run | scr
            c_car[ar[rs], p[rs]] += 1
            pb_ = L.b_pool(yl)
            cy = _draw(rng, tb.comp_y, pb_)
            sy = _draw(rng, tb.scr_y, pb_)
            ry = _draw(rng, tb.run_y, pb_)
            farm = np.zeros(N, bool)
            if fx is not None and fx.far:             # own-bin yard pools for snaps 21+ yards out
                farm = yl >= 21
                if farm.any():
                    fb = FX.far_bin(yl)
                    cy = np.where(farm, _draw(rng, fx.comp_far, fb), cy)
                    sy = np.where(farm, _draw(rng, fx.scr_far, fb), sy)
                    ry = np.where(farm, _draw(rng, fx.run_far, fb), ry)
            ky = _draw(rng, [tb.sack_y], np.zeros(N, int))
            sc_c = np.exp(o["ypc"] + dv[:, 3]) * yscale
            sc_r = np.exp(o["ypr"]) * yscale
            cellx = FX.cell_flat(down_pre, togo_pre, yl_pre)
            if fx is not None and fx.cell is not None:       # cell calibration: yard-scale multiplier by snap situation (off unless the Fix carries one)
                cm = fx.cell[cellx]
                sc_c = sc_c * cm
                sc_r = sc_r * cm
            sc_d = sc_r
            if roster is not None:
                sc_c = sc_c * roster["yscale"][ar, p, ri]
                if cover is not None and "ymul" in roster:
                    sc_c = sc_c * roster["ymul"][ar, p, ri, cz]
                sc_d = sc_r * roster["rscale"][ar, p, ci]
            coded = (comp & (cy == L.TD_CODE)) | (scr & (sy == L.TD_CODE)) | (run & (ry == L.TD_CODE))
            yards = np.where(comp, np.where(cy > 0, np.round(cy * sc_c), cy),
                     np.where(scr, np.where(sy > 0, np.round(sy * sc_r), sy),
                     np.where(run, np.where(ry > 0, np.round(ry * sc_d), ry),
                     np.where(sack, ky, 0.0))))
            yards = np.where(play & ~intc & ~inc, yards, 0.0)
            yards = np.where(coded, yl, np.where(((pb_ < 20) | farm) & (yards >= yl) & ~sack, yl - 1, yards))
            if stats is not None:       # cell counters (observation only): snaps, yards (capped at the goal line) and first downs by snap situation
                mc = play & ~sack
                for k_, v_ in (("cell_n", np.ones(N)), ("cell_y", np.minimum(yards, yl_pre)), ("cell_fd", (yards >= togo_pre).astype(float))):
                    if k_ not in dgb:
                        dgb[k_] = np.zeros(FX.NCELL)
                    dgb[k_] += np.bincount(cellx[mc], weights=v_[mc], minlength=FX.NCELL)
            if roster is not None:
                yi = yards.astype(np.int16)
                for m_, k_, slot in ((thr, "tgt", ri), (comp, "rec", ri)):
                    P_[k_][ar[m_], p_start[m_], slot[m_]] += 1     # p has already flipped on an interception
                P_["ryd"][ar[comp], p[comp], ri[comp]] += yi[comp]
                P_["cmp"][ar[comp], p[comp]] += 1
                P_["pyd"][ar[comp], p[comp]] += yi[comp]
                P_["car"][ar[run], p[run], ci[run]] += 1
                P_["uyd"][ar[run], p[run], ci[run]] += yi[run]
                P_["car"][ar[scr], p[scr], 0] += 1
                P_["uyd"][ar[scr], p[scr], 0] += yi[scr]
            # fumbles lost
            fum = (comp & (rng.random(N) < tb.fum[0])) | (sack & (rng.random(N) < tb.fum[1])) \
                | ((run | scr) & (rng.random(N) < tb.fum[2]))
            # interceptions
            if intc.any():
                pick6 = intc & (rng.random(N) < tb.int_td)
                net = _draw(rng, [tb.int_net], np.zeros(N, int))
                spot = yl - net
                ny = np.where(spot <= 0, 80.0, 100 - spot)
                normal = intc & ~pick6
                new_yl[normal] = ny[normal]
                change(normal, new_yl)
                check_ot_change(normal)
                acc("to_int", intc.sum()); acc("td_int", pick6.sum())
                if pick6.any():
                    pos[pick6] = 1 - pos[pick6]
                    ot_poss[pick6 & ot] += 1
                    scored_td |= pick6
                turnover |= intc
            td = play & ~intc & ~inc & (yards >= yl) & (~fum | (fx is not None and fx.fumble))
            if stats is not None:       # localization counters (docs/gamesim_td_localize_preregistration.md); observe only
                drawn = play & ~intc & ~inc & (yards >= yl)
                acc("td_drawn", drawn.sum()); acc("td_fum_cancel", (drawn & fum).sum())
                acc("z_td", (td & zfs).sum()); acc("z_toi", (intc & zfs).sum())
                for k in range(3):
                    acc(f"z_td{k}", (td & zfs & (zb == k)).sum())
                bi = np.searchsorted(LOC_EDGES, yl_pre, side="right") - 1
                vb = (yl_pre >= 1) & (yl_pre < 100)
                acc("n_out", (play & ~vb).sum()); acc("td_out", (td & ~vb).sum())     # snaps from a yard line outside 1-99
                rs_ = run | scr
                gn = play & vb & (comp | rs_)
                for k, m_ in (("n", play & vb), ("run", play & vb & rs_), ("td", td & vb), ("g20", gn & (np.minimum(yards, yl_pre) >= 20)), ("g40", gn & (np.minimum(yards, yl_pre) >= 40))):
                    dg_arr(k, 0)[:] += np.bincount(bi[m_], minlength=len(LOC_EDGES) - 1)
                dn_ = np.clip(down_pre.astype(int), 1, 4) - 1
                near = play & vb & (yl_pre <= 10)
                for k, m_ in (("dn_n", near), ("dn_run", near & rs_)):
                    np.add.at(dg_arr(k, 1), (bi[m_], dn_[m_]), 1)
            if roster is not None:
                for m_, k_lng, k_td, slot in ((comp, "rlng", "rtd", ri), (run, "ulng", "utd", ci), (scr, "ulng", "utd", np.zeros(N, int))):
                    a_, b_, c_ = ar[m_], p[m_], slot[m_]
                    P_[k_lng][a_, b_, c_] = np.maximum(P_[k_lng][a_, b_, c_], yi[m_])
                    P_[k_td][ar[m_ & td], p[m_ & td], slot[m_ & td]] += 1
                P_["clng"][ar[comp], p[comp]] = np.maximum(P_["clng"][ar[comp], p[comp]], yi[comp])
                P_["ptd"][ar[comp & td], p[comp & td]] += 1
                P_["int"][ar[intc], p_start[intc]] += 1
            safety = play & ~intc & (yl - yards >= 100)
            # fumble: other team at the spot
            fm = fum & ~td & ~safety
            if stats is not None:
                acc("z_tof", (fm & zfs).sum())
            if fm.any():
                spot = np.clip(yl - yards, 1, 99)
                new_yl[fm] = 100 - spot[fm]
                change(fm, new_yl)
                check_ot_change(fm)
                turnover |= fm
                ftd = fm & ~done & (rng.random(N) < tb.fum_td)
                scored_td |= ftd   # recovering team (now pos) returns it
                acc("to_fum", fm.sum()); acc("td_fum", ftd.sum())
            scored_td |= td
            if stats is not None:
                acc("td_scr", td.sum()); acc("safeties", safety.sum())
                for nm, lo, hi in (("g13", 1, 3), ("g46", 4, 6), ("g710", 7, 10), ("x1120", 11, 20), ("x2150", 21, 50), ("x5199", 51, 99)):
                    gm = play & (yl_pre >= lo) & (yl_pre <= hi)
                    acc(nm + "_n", gm.sum()); acc(nm + "_td", (gm & td).sum()); acc(nm + "_run", (gm & (run | scr)).sum())
            if safety.any():
                score[ar[safety], 1 - p[safety]] += 2
                tdflag[:] = False
                check_ot(safety, 1 - p)
                # free kick: the team that conceded kicks; approximate with a kickoff to the scoring team
                kickoff(safety & ~done, 1 - p)
                ot_poss[safety & ot & ~done] += 1
            reg = play & ~intc & ~td & ~safety & ~fm
            yl[reg] -= yards[reg]
            first = reg & (yards >= togo)
            down[first] = 1
            togo[first] = np.minimum(10.0, yl[first])
            nf = reg & ~first
            down[nf] += 1
            togo[nf] -= yards[nf]
            tod = nf & (down > 4)
            if tod.any():
                new_yl[tod] = 100 - yl[tod]
                acc("to_downs", tod.sum()); acc("z_downs", (tod & zfs).sum())
                change(tod, new_yl)
                check_ot_change(tod)
                turnover |= tod
            stopped |= inc | td | turnover | safety
            t_gave |= turnover | safety
        newrz = act & ~rz & (yl <= 20)
        rzc[0] += newrz.sum(); rz |= newrz
        rzc[1] += (scored_td & rz).sum()
        # ---- touchdowns and tries (offense = pos at this point for scored_td elements)
        if scored_td.any():
            s_team = pos
            score[ar[scored_td], s_team[scored_td]] += 6
            after = score[ar, s_team] - score[ar, 1 - s_team]
            q4 = (qtr >= 4).astype(int)
            go2 = rng.random(N) < tb.two_go[np.clip(after.astype(int), -15, 15) + 15, q4]
            ok = np.where(go2, rng.random(N) < tb.two_ok, rng.random(N) < xp)
            pts = np.where(go2, 2.0, 1.0) * ok
            if ext is not None:             # no try when the six points end the overtime
                tdflag[:] = scored_td
                pts = np.where(ot_end(scored_td & ot & ~done, s_team, tdflag), 0.0, pts)
            score[ar[scored_td], s_team[scored_td]] += pts[scored_td]
            tdflag[:] = scored_td
            check_ot(scored_td, s_team)
            nxt = scored_td & ~done
            kickoff(nxt, 1 - s_team)
            ot_poss[nxt & ot] += 1
            stopped |= scored_td
        if trace is not None:   # record only, no random draw: every step of the last 5:00 and of overtime (docs/gamesim_endings_declaration.md)
            i = np.flatnonzero(act & (ot | (sec <= 300)))
            trace.append((i, sec[i].copy(), qtr[i].copy(), p_start[i].copy(), sdiff[i].copy(), ch[i].copy(),
                          scored_td[i].copy(), t_fg[i].copy(), t_gave[i].copy()))
        if plays is not None:   # record only, no random draw (nflbet.gamesim.replays)
            i = np.flatnonzero(act)
            kind = np.where(pen, 10, ch)
            lost, who = np.zeros(N, bool), np.zeros(N, int)              # who: the roster slot a throw or a run is credited to
            if play.any():
                kind = np.where(play, np.select([run, scr, sack, comp, inc, intc], [3, 4, 5, 6, 7, 8], 0), kind)
                lost = fm
                if roster is not None:
                    who = np.where(thr, ri, np.where(run, ci, 0))
            gain = np.where(pen, was[1] - yl, yards)
            plays.append(np.c_[i, was[0][i], qtr[i], p_start[i], was[1][i], was[2][i], was[3][i], kind[i], gain[i], scored_td[i], lost[i],
                               t_fg[i], was[4][i], score[i], who[i]])
        # ---- clock
        if stats is not None:
            st_['d3'] += (play & (down_pre == 3)).sum() if play.any() else 0; st_['c3'] += (play & (down_pre == 3) & ((yards >= togo_pre) | td)).sum() if play.any() else 0; st_['yds'] += yards[play].sum() if play.any() else 0
            st_['snap'] += sm.sum(); st_['fga'] += fgm.sum(); st_['punt'] += pm.sum(); st_['td'] += scored_td.sum(); st_['pen'] += pen.sum()
            if fgm.any(): st_['fg'] += good.sum()
            if play.any():
                for k, v in (('int', intc), ('fum', fm), ('sack', sack), ('comp', comp), ('inc', inc), ('run', run), ('scr', scr), ('tod', nf & (down > 4))):
                    st_[k] += v.sum()
        cmv = clock_mult if tempo is None else clock_mult * np.where(sm, np.exp(tempo[ar, p0]), 1.0)
        sit = np.where((qtr == 2) & (half_sec <= 120), 3, np.where((qtr >= 4) & (gsec <= 300), np.where(sdiff < 0, 1, 2), 0))
        if ext is None:
            dt = tb.secs[stopped.astype(int), sit] * (0.75 + 0.5 * rng.random(N)) * cmv
            dt = np.where(kneel, 40.0, dt)
        else:
            stopped |= spk
            # a timeout may follow any scrimmage snap that did not end in a score or turnover: first by the trailing team
            # (offense if tied), then the other; after a snap that left the clock running it also stops the clock
            callm = act & sm & ~scored_td & ~turnover
            cc = np.where(sdiff < 0, 0, np.where(sdiff > 0, 1, 2))
            tA = np.where(sdiff > 0, 1 - p, p)
            tB = 1 - tA
            tbc, sc1 = RU.b_tb(qtr, half_sec, ot), stopped.astype(int)
            pa = ext.to_a[sc1, tbc, cc, tos[ar, tA]]
            pb = ext.to_b[sc1, tbc, cc, tos[ar, tB]]
            if ext.to_late != 1.0:         # timeout repair: last five minutes of the fourth quarter only
                late = (qtr == 4) & ~ot & (gsec <= 300)
                pa = np.where(late, np.minimum(pa * ext.to_late, 1.0), pa)
                pb = np.where(late, np.minimum(pb * ext.to_late, 1.0 - pa), pb)
            u = rng.random(N)
            callA = callm & (u < pa)
            callB = callm & ~callA & (u < pa + pb)
            tos[ar[callA], tA[callA]] -= 1
            tos[ar[callB], tB[callB]] -= 1
            called = callA | callB
            xc["to"] += called.sum()
            # record only: toA = trailing team (offense if tied), toB = the other team, toK = the defense after a kneel-down
            xc["toA"], xc["toB"] = xc.get("toA", 0.0) + callA.sum(), xc.get("toB", 0.0) + callB.sum()
            cls = np.where(called & ~stopped, 2, np.where(stopped, 1, 0))
            dt = ext.secs[cls, sit] * (0.75 + 0.5 * rng.random(N)) * cmv * ext.clock_mult
            dt = np.where(spk, ext.spike_secs, dt)
            if kneel.any():                # the defense takes a timeout after a kneel while it has one and time remains
                kto = kneel & (tos[ar, 1 - p] > 0) & (gsec > 3)
                tos[ar[kto], 1 - p[kto]] -= 1
                xc["kneel"] += kneel.sum()
                xc["toK"] = xc.get("toK", 0.0) + kto.sum()
                dt = np.where(kneel, np.where(kto, 3.0, 40.0), dt)
            for c_, nm in ((0, "0"), (1, "1"), (2, "2")):
                mm = act & play & (cls == c_)
                xc["n" + nm] = xc.get("n" + nm, 0.0) + mm.sum()
                xc["dt" + nm] = xc.get("dt" + nm, 0.0) + dt[mm].sum()
            xc["dt_other"] = xc.get("dt_other", 0.0) + dt[act & ~play].sum()
            rc = act & play & ~stopped & ~called
            rc_team = p.copy()
            xc["tos_min"], xc["tos_max"] = min(xc["tos_min"], int(tos.min())), max(xc["tos_max"], int(tos.max()))
        new = sec - np.where(act, dt, 0)
        for bnd, qi in ((2700.0, 0), (1800.0, 1), (900.0, 2)):
            qm = ~ot & (sec > bnd) & (new <= bnd)
            q_sc[qm, qi] = score[qm]
        b1 = ~ot & (sec > 1800) & (new < 1800)
        new = np.where(b1, 1800.0, new)
        for w in (1920.0, 120.0):                 # two-minute warnings
            new = np.where(~ot & (sec > w) & (new < w), w, new)
        sec = np.maximum(new, 0.0)
    if roster is not None:
        roster["out"] = P_
    if counts is not None:
        counts['att'], counts['car'], counts['qscore'] = c_att, c_car, q_sc
        counts['snaps'] = c_snap
    if stats is not None:
        stats.update({k: v / N for k, v in st_.items()}); stats['poss'] = npos[0] / N; stats['rz'] = rzc[0] / N; stats['rztd'] = rzc[1] / N
        stats['ot'] = ot.copy()
        stats['dg'] = {k: v / N for k, v in dg.items()}
        stats['dgb'] = {k: v / N for k, v in dgb.items()}
        stats['ext'] = {k: (v if k in ("tos_min", "tos_max") else v / N) for k, v in xc.items()}
    return score[:, 0], score[:, 1]

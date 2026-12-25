"""Simulator by game state (docs/gamesim_state_preregistration.md, Amendment 1).
  states <cache> <season> [<season> ...]   extract states + real behavior, tie-out -> data/backtests/gamesim_state_states_<season>.parquet
  refs <cache>                              fit Ref-1 (win, cover) on the 2016-2018 states -> data/backtests/gamesim_state_refs.json
  sim <cache> <arm R0|R1|R2> <season> [sims seed tag]   simulate every state of the season -> gamesim_state_sim_<arm>_<season><tag>.parquet
  report <season>                           scoring tables, hypotheses, power numbers, rule behavior -> data/backtests/gamesim_state_report_<season>.json
Usage: PYTHONPATH=src python scripts/gamesim_state_run.py <command> ..."""
import json
import os
import sys
from pathlib import Path

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import engine as E, fix as FX, rules as RU, run as R, state as ST, teams as TM

BT = config.ROOT / "data" / "backtests"
SIMS, SEED = 1000, 101
HFA_PER = 60                        # states per chunk when no per-state counters are needed


def _pbp(d, seasons):
    return pl.concat([pl.read_parquet(f"{d}/pbp_{s}.parquet") for s in seasons], how="diagonal_relaxed")


def cmd_states(d, seasons, limit=None):
    for s in seasons:
        pbp = _pbp(d, [s]).filter(pl.col("season_type") == "REG")
        st = ST.states(pbp).filter(pl.col("week") >= 2)
        if limit:
            keep = st["game_id"].unique().sort().head(limit)
            st = st.filter(pl.col("game_id").is_in(keep))
        n_all = st.height
        st, dropped = ST.drop_incomplete(st)
        sch = pl.read_parquet(f"{d}/schedules.parquet").filter(pl.col("season") == s).select("game_id", (pl.col("location") == "Neutral").alias("neutral"))
        st = st.join(sch, on="game_id", how="left").fill_null(False)
        beh = ST.real_behavior(pbp, st)
        st = st.join(beh, on=["game_id", "mark"], how="left")
        tie = ST.timeout_tieout(st)
        tag = "" if not limit else f"_limit{limit}"
        st.write_parquet(BT / f"gamesim_state_states_{s}{tag}.parquet")
        print(s, "states", st.height, "of", n_all, "dropped (missing fields)", dropped, "games", st["game_id"].n_unique(),
              "per mark", dict(st.group_by("mark").len().sort("mark").iter_rows()), "timeout tie-out", tie, flush=True)


def cmd_refs(d):
    st = pl.concat([pl.read_parquet(BT / f"gamesim_state_states_{s}.parquet") for s in (2016, 2017, 2018)])
    y = ST.win_outcome(st["result"].to_numpy())
    bw = ST.fit_logit(ST.feats_win(st), y)
    c = ST.cover_outcome(st["result"].to_numpy(), st["spread_line"].to_numpy())
    ok = ~np.isnan(c)
    bc = ST.fit_logit(ST.feats_cover(st)[ok], c[ok])
    (BT / "gamesim_state_refs.json").write_text(json.dumps({"win": bw.tolist(), "cover": bc.tolist(), "n_win": int(st.height), "n_cover": int(ok.sum())}, indent=1))
    print("refs", bw.round(4), bc.round(4), flush=True)


def _arm(arm):
    kk = json.loads((BT / "gamesim_constants.json").read_text())
    tb = E.Tables(json.loads((BT / "gamesim_league_2025_26_full.json").read_text()))
    rules = json.loads((BT / "gamesim_rules_2025_26_fix.json").read_text())
    if arm == "R0":
        return kk, tb, None, float(rules["clock_mult"])
    if arm == "R1":
        return kk, tb, RU.Ext(rules, fix=None), 1.0
    F = json.loads((BT / "gamesim_fix_2025_26.json").read_text())
    return kk, tb, RU.Ext(rules, fix=FX.Fix(F, far=True, pshift=False, fumble=False)), 1.0


def cmd_sim(d, arm, season, sims=SIMS, seed=SEED, tag=""):
    kk, tb, ext, cm = _arm(arm)
    pbp = _pbp(d, list(range(2015, season + 1)) + ([2025] if season < 2025 else []))
    T_orig = json.loads((BT / "gamesim_league.json").read_text())
    gs = TM.game_stats(pbp, T_orig)
    lg = TM.league_rates(gs.filter(pl.col("season") == 2025))                       # centered on the 2025 league (Amendment of the close-compare rows 7-8)
    fac = TM.factors(gs, lg, kk["h"], kk["k"], kk["r"])
    kicks, xps = R.kick_pools(pbp)
    st = pl.read_parquet(BT / f"gamesim_state_states_{season}{os.environ.get('STATE_SFX', '')}.parquet")
    games = st.select("season", "week", "game_id", "home_team", "away_team", "neutral")
    g, pools, pidx, xp = R.prep(games, fac, kicks, xps)
    n = st.height
    pw, pc, mm = np.zeros(n), np.zeros(n), np.zeros(n)
    cnt = {k: np.full(n, np.nan) for k in ("kneel", "spike", "to", "toA", "toB", "toK", "ons")}   # toK: timeouts after kneel-downs, counted since 2026-12-23
    want = arm in ("R1", "R2")
    late = st["mark"].is_in(list(ST.LATE)).to_numpy()
    spread = st["spread_line"].to_numpy().astype(float)
    sc = np.c_[st["sc_h"].to_numpy(), st["sc_a"].to_numpy()].astype(float)

    def run_idx(idx, counters):
        gg = g[idx.tolist()]
        off, dfn = R.chunk_inputs(gg, sims, None)
        rep = lambda a: np.repeat(np.asarray(a), sims, axis=0)  # noqa: E731
        neutral = rep(gg["neutral"].to_numpy())
        h = np.where(neutral, 0.0, kk["hfa"])
        start = dict(score=rep(sc[idx]), sec=rep(st["sec"].to_numpy()[idx].astype(float)), pos=rep(st["pos"].to_numpy()[idx]),
                     recv1=rep(st["recv1"].to_numpy()[idx]), half2=rep(st["half2"].to_numpy()[idx]), yl=rep(st["yl"].to_numpy()[idx].astype(float)),
                     down=rep(st["down"].to_numpy()[idx]), togo=rep(st["togo"].to_numpy()[idx].astype(float)),
                     tos=rep(np.c_[st["tos_h"].to_numpy()[idx], st["tos_a"].to_numpy()[idx]]), rc=rep(st["rc"].to_numpy()[idx]))
        N = len(neutral)
        hh, aa = np.zeros(N), np.zeros(N)
        ex = None
        for v in np.unique(h):
            m = h == v
            o = {f: a[m] for f, a in off.items()}
            dd = {f: a[m] for f, a in dfn.items()}
            stats = {} if counters else None
            a1, a2 = E.simulate(tb, o, dd, (pools, np.repeat(pidx[idx], sims)[m]), rep(xp[idx])[m], rep(gg["season"].to_numpy())[m], float(v),
                                seed=seed + int(idx[0]) * 7 + int(v * 1000), ext=ext, clock_mult=cm, stats=stats, start={k: a[m] for k, a in start.items()})
            hh[m], aa[m] = a1, a2
            if counters:
                ex = stats["ext"]
        p1, p2 = ST.sim_probs(hh.reshape(-1, sims), aa.reshape(-1, sims), spread[idx])
        pw[idx], pc[idx] = p1, p2
        mm[idx] = (hh - aa).reshape(-1, sims).mean(1)
        if counters and ex is not None:
            for k in cnt:
                cnt[k][idx] = ex.get(k, 0.0)

    all_idx = np.arange(n)
    if want:
        for i in all_idx[late]:
            run_idx(np.array([i]), True)
            if i % 100 == 0:
                print(arm, season, "state", i, "of", n, flush=True)
    rest = all_idx[~late] if want else all_idx
    for c0 in range(0, len(rest), HFA_PER):
        run_idx(rest[c0:c0 + HFA_PER], False)
        if c0 % 600 == 0:
            print(arm, season, "plain", c0, "of", len(rest), flush=True)
    out = st.select("game_id", "mark").with_columns(pl.Series("p_win", pw), pl.Series("p_cover", pc), pl.Series("mean_margin", mm),
                                                    *[pl.Series("s_" + k, v) for k, v in cnt.items()])
    out.write_parquet(BT / f"gamesim_state_sim_{arm}_{season}{os.environ.get('STATE_SFX', '')}{tag}.parquet")
    print("wrote", arm, season, out.height, "states", flush=True)


def _ll(p, y):
    return ST.log_loss(p, y)


def cmd_report(seasons, extra="", k_confirm=(2, 4), drop_neither=False, tag=None):
    seasons = [seasons] if isinstance(seasons, int) else list(seasons)
    parts = []
    for season in seasons:
        st_ = pl.read_parquet(BT / f"gamesim_state_states_{season}{extra}.parquet")
        for arm in ("R0", "R1", "R2"):
            s_ = pl.read_parquet(BT / f"gamesim_state_sim_{arm}_{season}{extra}.parquet").select(
                "game_id", "mark", pl.col("p_win").alias("pw_" + arm), pl.col("p_cover").alias("pc_" + arm),
                *([pl.col("^s_.*$").name.map(lambda c, a=arm: f"{c}_{a}")] if arm != "R0" else []))
            st_ = st_.join(s_, on=["game_id", "mark"], how="left")
        parts.append(st_)
    st = pl.concat(parts, how="diagonal_relaxed")
    flags = ST.tieout_flags(st)
    st = st.with_columns(pl.Series("neither", flags))
    if drop_neither:
        st = st.filter(~pl.col("neither"))
    season = "_".join(str(x) for x in seasons) if tag is None else tag
    refs = json.loads((BT / "gamesim_state_refs.json").read_text())
    yw = ST.win_outcome(st["result"].to_numpy())
    yc = ST.cover_outcome(st["result"].to_numpy(), st["spread_line"].to_numpy())
    st = st.with_columns(pl.Series("yw", yw), pl.Series("yc", yc),
                         pl.Series("ref_w", ST.predict(ST.feats_win(st), np.array(refs["win"]))),
                         pl.Series("ref_c", ST.predict(ST.feats_cover(st), np.array(refs["cover"]))),
                         (np.abs(st["sc_h"] - st["sc_a"]) <= ST.CLOSE).alias("close"),
                         st["mark"].is_in(list(ST.LATE)).alias("late"),
                         pl.col("game_id").rank("dense").alias("cl"))
    cl = st["cl"].to_numpy()
    rep = {"states": st.height, "games": st["game_id"].n_unique(), "per_mark": dict(st.group_by("mark").len().sort("mark").iter_rows())}
    wl = {a: _ll(st["pw_" + a].to_numpy(), yw) for a in ("R0", "R1", "R2")}
    wl["Ref1"], wl["vegas_wp"], wl["home_wp"] = _ll(st["ref_w"].to_numpy(), yw), None, None
    cmask = ~np.isnan(yc)
    cl_ = {a: _ll(st["pc_" + a].to_numpy(), np.where(cmask, yc, 0)) for a in ("R0", "R1", "R2")}
    cl_["Ref1"] = _ll(st["ref_c"].to_numpy(), np.where(cmask, yc, 0))
    vw = st["vegas_home_wp"].to_numpy().astype(float)
    hw = st["home_wp"].to_numpy().astype(float)
    vok, hok = ~np.isnan(vw), ~np.isnan(hw)
    close, late = st["close"].to_numpy(), st["late"].to_numpy()
    T = {}
    T["H1"] = (wl["R1"] - wl["R0"], late & close, cl)
    T["H2"] = (cl_["R1"] - cl_["R0"], late & close & cmask, cl)
    T["H3"] = (wl["R1"] - wl["Ref1"], np.ones(st.height, bool), cl)
    T["H4"] = (cl_["R1"] - cl_["Ref1"], cmask, cl)
    T["H5"] = (wl["R1"] - _ll(np.where(vok, vw, 0.5), yw), vok, cl)
    n_games = rep["games"]
    hyp = {}
    for h, (diff, mask, c) in T.items():
        r = ST.paired(diff[mask], c[mask])
        r["mde_projected"] = {str(k): ST.mde(r["se"] * np.sqrt(1.0 / k)) for k in k_confirm}
        r["mde_at_registered_seasons"] = ST.mde(r["se"])           # SE of this pooled sample itself
        hyp[h] = r
    fam5 = ST.holm({h: v["p"] for h, v in hyp.items()})
    for h, v in hyp.items():
        v["holm_reject"] = fam5[h]
        v["verdict"] = ("R1 better (pass)" if fam5[h] and v["mean"] < 0 else "R1 worse" if fam5[h] else
                        "underpowered: cannot tell" if v["mde_at_registered_seasons"] > 0.005 else "no difference found")
    rep["hypotheses"] = hyp
    def tab(mask):
        o = {}
        for a in ("R0", "R1", "R2"):
            o[a] = {"win_ll": float(wl[a][mask].mean()), "win_brier": float(ST.brier(st["pw_" + a].to_numpy()[mask], yw[mask]).mean())}
        o["Ref1"] = {"win_ll": float(wl["Ref1"][mask].mean())}
        m2 = mask & vok
        o["vegas_home_wp"] = {"win_ll": float(_ll(vw[m2], yw[m2]).mean()), "n": int(m2.sum())}
        m3 = mask & hok
        o["home_wp"] = {"win_ll": float(_ll(hw[m3], yw[m3]).mean()), "n": int(m3.sum())}
        m4 = mask & cmask
        o["cover"] = {a: float(cl_[a][m4].mean()) for a in ("R0", "R1", "R2", "Ref1")}
        o["n"] = int(mask.sum())
        return o
    rep["by_mark"] = {int(m): tab(st["mark"].to_numpy() == m) for m in sorted(set(st["mark"].to_list()))}
    rep["strata"] = {"all": tab(np.ones(st.height, bool)), "late": tab(late), "late_close": tab(late & close), "early": tab(~late)}
    # Family B: real vs simulated rule behavior on late states (R1)
    fb = {}
    L = st.filter(pl.col("late"))
    for ev, real, sim in (("kneel", L["r_kneel"], L["s_kneel_R1"]), ("spike", L["r_spike"], L["s_spike_R1"]), ("timeouts", L["r_toA"] + L["r_toB"], L["s_toA_R1"] + L["s_toB_R1"]), ("onside", L["r_ons"], L["s_ons_R1"])):
        d = (sim - real).to_numpy().astype(float)
        r = ST.paired(d, L["cl"].to_numpy())
        r.update({"real_mean": float(real.mean()), "sim_mean": float(sim.mean())})
        fb[ev] = r
    fam = ST.holm({k: v["p"] for k, v in fb.items()})
    for k in fb:
        fb[k]["holm_reject"] = fam[k]
        fb[k]["mismatch"] = bool(fam[k] and abs(fb[k]["mean"]) >= 0.05)
    rep["family_B"] = fb
    # reliability (deciles of p) for R0, R1, Ref1, all states
    rel = {}
    for a, p in (("R0", st["pw_R0"].to_numpy()), ("R1", st["pw_R1"].to_numpy()), ("Ref1", st["ref_w"].to_numpy())):
        q = np.quantile(p, np.linspace(0, 1, 11)); q[-1] += 1e-9
        b = np.digitize(p, q[1:-1])
        rel[a] = [{"bin": int(i), "n": int((b == i).sum()), "p_mean": float(p[b == i].mean()), "y_mean": float(yw[b == i].mean())} for i in range(10) if (b == i).any()]
    rep["reliability"] = rel
    (BT / f"gamesim_state_report_{season}{extra}{'_dropneither' if drop_neither else ''}.json").write_text(json.dumps(rep, indent=1, default=str))
    print(json.dumps({k: rep[k] for k in ("states", "games", "per_mark", "hypotheses", "family_B")}, indent=1, default=str))


def cmd_noise(season):
    """Split-half noise check (pre-registration): R1 with two seeds of 500 runs against the 1,000-run file."""
    st = pl.read_parquet(BT / f"gamesim_state_states_{season}.parquet")
    yw = ST.win_outcome(st["result"].to_numpy())
    late = st["mark"].is_in(list(ST.LATE)).to_numpy()
    f = lambda t: pl.read_parquet(BT / f"gamesim_state_sim_R1_{season}{t}.parquet")["p_win"].to_numpy()  # noqa: E731
    a, b, full = f("_s201"), f("_s202"), f("")
    out = {"win_ll_all": {"seed201_500": float(_ll(a, yw).mean()), "seed202_500": float(_ll(b, yw).mean()), "main_1000": float(_ll(full, yw).mean()),
                          "mean_of_two_500": float(_ll((a + b) / 2, yw).mean())},
           "win_ll_late": {"seed201_500": float(_ll(a, yw)[late].mean()), "seed202_500": float(_ll(b, yw)[late].mean()), "main_1000": float(_ll(full, yw)[late].mean()),
                           "mean_of_two_500": float(_ll((a + b) / 2, yw)[late].mean())},
           "sd_of_state_prob_difference_between_halves": float(np.std(a - b)), "mean_abs_difference_halves": float(np.abs(a - b).mean())}
    (BT / f"gamesim_state_noise_{season}.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    c, d = sys.argv[1], sys.argv[2:]
    if c == "states":
        lim = None
        if "--limit" in d:
            i = d.index("--limit"); lim = int(d[i + 1]); d = d[:i] + d[i + 2:]
        cmd_states(d[0], [int(x) for x in d[1:]], lim)
    elif c == "refs":
        cmd_refs(d[0])
    elif c == "sim":
        cmd_sim(d[0], d[1], int(d[2]), *( [int(d[3]), int(d[4]), d[5]] if len(d) > 3 else []))
    elif c == "noise":
        cmd_noise(int(d[0]))
    elif c == "report":
        cmd_report([int(x) for x in d[0].split(",")])
    elif c == "report_dropneither":
        cmd_report([int(x) for x in d[0].split(",")], drop_neither=True)

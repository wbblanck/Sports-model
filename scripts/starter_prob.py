"""Quarterback who plays, as a probability (docs/starter_probability_preregistration.md).

  python scripts/starter_prob.py explore <cache>   fits on 2017-2021 weeks 2-18, writes data/backtests/starter_prob_constants.json,
                                                   docs/starter_probability_explore.txt and docs/starter_probability_power.md
  python scripts/starter_prob.py confirm <cache> --go
                                                   one run on 2022-2025 weeks 2-18; needs the constants and power files
                                                   committed and Will's go; writes docs/starter_probability_result.md
<cache> holds nflverse schedules.parquet, injuries.parquet and pbp_<season>.parquet (2015 on; the Elo path and the
quarterback ratings start in 2015, a disclosed burn-in).
"""
from __future__ import annotations

import json
import sys

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import starter_prob as S
from nflbet.ats import elo as E
from nflbet.ats import tdfg as T
from nflbet.gamesim import personnel as P
from nflbet.quant.stats import holm_levels

BT = config.ROOT / "data" / "backtests"
DOCS = config.ROOT / "docs"
EXPLORE, CONFIRM = list(range(2017, 2022)), list(range(2022, 2026))
OTHER = "__OTHER__"
U_CUT = 0.90


def load(d):
    sched = pl.read_parquet(f"{d}/schedules.parquet").filter(pl.col("season").is_between(2015, 2025))
    inj = pl.read_parquet(f"{d}/injuries.parquet").filter(pl.col("season") <= 2025)
    pbp = pl.concat([pl.read_parquet(f"{d}/pbp_{s}.parquet") for s in range(2015, 2026)], how="diagonal_relaxed")
    return sched, inj, pbp


def build(d) -> list[dict]:
    """One record per game (REG, week 2-18, 2017-2025): both teams' candidate sets, deltas, realized shares, arms' names."""
    sched, inj, pbp = load(d)
    games = E.prep(sched)
    qg = P.qb_games(pbp)
    k1 = json.loads((BT / "batch1_constants.json").read_text())["eloqb"]
    gk = json.loads((BT / "gamesim_constants.json").read_text())
    rater = P.QBRater(qg, gk["personnel"]["replacement"])
    qbd = P.qb_delta(sched, qg, rater)
    qb = {(g, E.FRANCHISE.get(t, t)): v for g, t, v in zip(qbd["game_id"], qbd["team"], qbd["qb_delta"])}
    r = E.run(games, k1["k"], k1["h"], k1["c"], qb, k1["q"]).join(E.scoring_level(games), on="game_id")
    rr = {x["game_id"]: x for x in r.iter_rows(named=True)}
    flags, dropped = S.injury_flags(inj, sched.filter(pl.col("game_type") == "REG"))
    ex = T.expected_starters(sched, qg, inj, E.FRANCHISE, P._day)
    exp = {x["game_id"]: x for x in ex.iter_rows(named=True)}
    C = S.Cands(qg, rater)
    out, skipped = [], 0
    for g in games.filter(pl.col("game_type") == "REG", pl.col("week") >= 2, pl.col("season") >= 2017).iter_rows(named=True):
        x = rr[g["game_id"]]
        day = P._day(g["gameday"])
        rec = {"game_id": g["game_id"], "season": int(g["season"]), "week": int(g["week"]), "result": float(g["result"]),
               "level": x["level"], "base_d": x["r_home"] - x["r_away"] + (0.0 if g["neutral"] else k1["h"])}
        ok = True
        for side in ("home", "away"):
            team = g[f"{side}_team"]
            ids, X = C.candidates(team, int(g["season"]), day, int(g["week"]), flags)
            real = C.realized(team, g["game_id"])
            if not real:
                ok = False
                break
            pick = exp[g["game_id"]][f"{side}_qb_id"] if g["game_id"] in exp else None
            pick = None if pick in (None, "UNKNOWN") else pick
            rec[side] = {"ids": ids, "X": X, "y": S.label(ids, real), "pick": pick, "rec": g[f"{side}_qb_id"],
                         "d": [C.delta(team, day, q) for q in ids] + [C.delta(team, day, OTHER)],
                         "d_pick": None if pick is None else C.delta(team, day, pick),
                         "d_rec": C.delta(team, day, g[f"{side}_qb_id"]),
                         "pick_share": None if pick is None else real.get(pick, 0.0)}
        if ok:
            out.append(rec)
        else:
            skipped += 1
    build.info = {"games": len(out), "skipped_no_pbp": skipped, "injury_rows_dropped_after_kickoff": dropped, "k1": k1}
    return out


def fit_model(recs):
    sets = [(t["X"], t["y"]) for g in recs for t in (g["home"], g["away"])]
    return S.fit(sets)


def single_fair(g, dh, da, k1):
    return float(S.pair_fairs(g["base_d"], g["level"], k1["b"], k1["q"], [dh], [da])[0, 0])


def calib(recs, k1):
    """sigma of arm E (RMS residual of the expected-starter forecast) and h (mean realized share of E's pick)."""
    res = [g["result"] - single_fair(g, g["home"]["d_pick"], g["away"]["d_pick"], k1)
           for g in recs if g["home"]["d_pick"] is not None and g["away"]["d_pick"] is not None]
    hs = [t["pick_share"] for g in recs for t in (g["home"], g["away"]) if t["pick_share"] is not None]
    return float(np.sqrt(np.mean(np.square(res)))), float(np.mean(hs))


def score(recs, w, b, sigma, h, k1):
    rows = []
    for g in recs:
        P_ = {s: S.softmax_p(g[s]["X"], w, b) for s in ("home", "away")}
        ce_e = ce_p = 0.0
        n_e = 0
        for s in ("home", "away"):
            t = g[s]
            ce_p += S.cross_entropy(t["y"], P_[s])
            if t["pick"] is not None:
                row = t["ids"].index(t["pick"]) if t["pick"] in t["ids"] else None
                ce_e += S.cross_entropy(t["y"], S.single_dist(len(t["y"]), row, h))
                n_e += 1
        fair_p = S.pair_fairs(g["base_d"], g["level"], k1["b"], k1["q"], g["home"]["d"], g["away"]["d"])
        mp = S.mixture(fair_p, P_["home"], P_["away"], g["result"], sigma)
        top = [int(np.argmax(P_[s][:-1])) if len(P_[s]) > 1 else None for s in ("home", "away")]
        arms = {"P": mp}
        e_ok = g["home"]["d_pick"] is not None and g["away"]["d_pick"] is not None
        if e_ok:
            fe = S.pair_fairs(g["base_d"], g["level"], k1["b"], k1["q"], [g["home"]["d_pick"]], [g["away"]["d_pick"]])
            arms["E"] = S.mixture(fe, np.array([1.0]), np.array([1.0]), g["result"], sigma)
        fr = S.pair_fairs(g["base_d"], g["level"], k1["b"], k1["q"], [g["home"]["d_rec"]], [g["away"]["d_rec"]])
        arms["R"] = S.mixture(fr, np.array([1.0]), np.array([1.0]), g["result"], sigma)
        fsn = S.pair_fairs(g["base_d"], g["level"], k1["b"], k1["q"], [g["home"]["d"][top[0]] if top[0] is not None else 0.0], [g["away"]["d"][top[1]] if top[1] is not None else 0.0])
        arms["S"] = S.mixture(fsn, np.array([1.0]), np.array([1.0]), g["result"], sigma)
        row = {"game_id": g["game_id"], "season": g["season"], "result": g["result"], "e_ok": e_ok, "ce_p": ce_p, "ce_e": ce_e, "n_e": n_e,
               "U": bool(max(P_["home"]) < U_CUT or max(P_["away"]) < U_CUT),
               "topp_h": float(P_["home"].max()), "topp_a": float(P_["away"].max())}
        for a, m in arms.items():
            row[f"mean_{a}"], row[f"ld_{a}"] = m["mean"], m["logdens"]
            if g["result"] != 0:
                pw = min(max(m["win"], S.FLOOR), 1 - S.FLOOR)
                row[f"win_{a}"] = -np.log(pw if g["result"] > 0 else 1 - pw)
        rows.append(row)
    return pl.DataFrame(rows)


def diffs(df, subset):
    """Per-game paired differences (positive favors P) for T1-T4 on the rows with an E forecast."""
    x = df.filter(pl.col("e_ok") & (pl.col("n_e") == 2))
    if subset:
        x = x.filter(pl.col("U"))
    sq = lambda a: (x["result"] - x[f"mean_{a}"]) ** 2
    w = x.filter(pl.col("win_P").is_not_null())
    return {"T1": (x["ce_e"] - x["ce_p"]).to_numpy(), "T2": (sq("E") - sq("P")).to_numpy(),
            "T3": (x["ld_P"] - x["ld_E"]).to_numpy(), "T4": (w["win_E"] - w["win_P"]).to_numpy()}, x.height


def tests(df, subset=True):
    d, n = diffs(df, subset)
    res = {k: dict(zip(("p", "mean", "lo95"), S.boot_p(v))) | {"n": len(v)} for k, v in d.items()}
    hl = holm_levels({k: v["p"] for k, v in res.items()})
    for k in res:
        res[k]["level"], res[k]["reject"] = hl[k]
    res["pass"] = bool(res["T1"]["reject"] and res["T2"]["reject"])
    return res, n


def mae(df, subset):
    x = df.filter(pl.col("e_ok") & (pl.col("n_e") == 2))
    if subset:
        x = x.filter(pl.col("U"))
    return {a: float((x["result"] - x[f"mean_{a}"]).abs().mean()) for a in "RESP"} | {"n": x.height}


def explore(d):
    recs = [g for g in build(d) if g["season"] in EXPLORE]
    k1 = build.info["k1"]
    w, b = fit_model(recs)
    sigma, h = calib(recs, k1)
    df = score(recs, w, b, sigma, h, k1)
    nu = int(df["U"].sum())
    const = {"features": S.FEATS, "w": [float(v) for v in w], "b_other": b, "sigma": sigma, "h": h, "lambda": S.LAMBDA, "u_cut": U_CUT,
             "fit_seasons": EXPLORE, "n_games": len(recs), "info": {k: v for k, v in build.info.items() if k != "k1"}}
    (BT / "starter_prob_constants.json").write_text(json.dumps(const, indent=1))
    d1, _ = diffs(df, True)
    lines = ["# Starter probability: explore fit (2017-2021, weeks 2-18; in-sample numbers, descriptive)", "",
             f"Weights {dict(zip(S.FEATS, [round(float(v), 3) for v in w]))}, OTHER intercept {b:.3f}, sigma {sigma:.3f}, h {h:.3f}.",
             f"Games {len(recs)}; in U (either team's top candidate below {U_CUT}): {nu} ({nu / len(recs):.1%}).",
             f"Skipped games with no pbp dropbacks: {build.info['skipped_no_pbp']}; injury rows dropped by the timing guard: {build.info['injury_rows_dropped_after_kickoff']}.",
             f"Margin MAE on U, all arms: {mae(df, True)}", f"On all games: {mae(df, False)}"]
    (DOCS / "starter_probability_explore.txt").write_text("\n".join(lines) + "\n")
    z = {0.05: 1.645, 0.0125: 2.241}
    n_conf = nu / len(recs) * 1023
    pw = ["# Starter probability: power (explore seasons, before the confirm run)", "",
          f"Explore: {len(recs)} games, {nu} in U ({nu / len(recs):.1%}). Scaled to the 1,023 confirm games the expected U is about {n_conf:.0f}; "
          "the prospective sample is about 45 games with its U share applying the same proportion.", "",
          "Smallest difference with 80% power, one-sided, = (z_level + 0.842) x SE at the confirm U size (explore SD / sqrt(n)); "
          "level 0.05 and the smallest Holm level 0.0125.", "", "| Test | SD of per-game difference (explore U) | SE at confirm U | smallest at 0.05 | smallest at 0.0125 |", "|---|---|---|---|---|"]
    for k, v in d1.items():
        sd = float(np.std(v, ddof=1))
        se = sd / np.sqrt(n_conf)
        pw.append(f"| {k} | {sd:.4f} | {se:.4f} | {(z[0.05] + 0.842) * se:.4f} | {(z[0.0125] + 0.842) * se:.4f} |")
    pw += ["", f"In-sample mean difference on explore U (not a test): { {k: round(float(np.mean(v)), 4) for k, v in d1.items()} }",
           "T1 is cross-entropy (nats per game, two team-games summed), T2 squared points, T3 log density, T4 win log loss.",
           f"Prospective: about 45 games at the U share gives about {45 * nu / len(recs):.0f} games in U; descriptive only."]
    (DOCS / "starter_probability_power.md").write_text("\n".join(pw) + "\n")
    print("\n".join(lines))
    print("\n".join(pw))


def confirm(d):
    c = json.loads((BT / "starter_prob_constants.json").read_text())
    assert (DOCS / "starter_probability_power.md").exists(), "power file must exist before the confirm run"
    build.all = build(d)
    recs = [g for g in build.all if g["season"] in CONFIRM]
    k1 = build.info["k1"]
    w, b = np.array(c["w"]), c["b_other"]
    df = score(recs, w, b, c["sigma"], c["h"], k1)
    prim, n = tests(df, True)
    allg, nall = tests(df, False)
    out = ["# Starter probability: confirm result (2022-2025 weeks 2-18, run once)", "",
           f"Games {len(recs)}; in U {int(df['U'].sum())}. Frozen constants from 2017-2021. Pass = T1 and T2 rejected under Holm over four.", "",
           "| Test (on U) | n | mean diff (positive favors P) | lower 95% | p | Holm level | rejected |", "|---|---|---|---|---|---|---|"]
    for k in ("T1", "T2", "T3", "T4"):
        v = prim[k]
        out.append(f"| {k} | {v['n']} | {v['mean']:.4f} | {v['lo95']:.4f} | {v['p']:.4f} | {v['level']:.4f} | {v['reject']} |")
    out += ["", f"**Pass: {prim['pass']}**", "", "Reported, not in the family:", f"- Same four on all games: { {k: (round(v['mean'], 4), round(v['p'], 4)) for k, v in allg.items() if k != 'pass'} }",
            f"- Margin MAE on U {mae(df, True)}; all games {mae(df, False)}"]
    allrecs = build.all
    parts = []
    for s_ in CONFIRM:
        ws, bs = fit_model([g for g in allrecs if g["season"] < s_])
        sub = [g for g in recs if g["season"] == s_]
        parts.append(score(sub, ws, bs, c["sigma"], c["h"], k1))
    rolling, nr = tests(pl.concat(parts), True)
    out += ["", f"- Rolling refit (weights from all seasons since 2017 before each season; U from each model): n {nr}, "
            + str({k: (round(v['mean'], 4), round(v['p'], 4)) for k, v in rolling.items() if k != 'pass'})]
    json.dump({"prim": {k: v for k, v in prim.items() if k != "pass"}, "all": {k: v for k, v in allg.items() if k != "pass"}}, open(BT / "starter_prob_confirm.json", "w"), indent=1, default=float)
    (DOCS / "starter_probability_result.md").write_text("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    cmd, cache = sys.argv[1], sys.argv[2]
    if cmd == "explore":
        explore(cache)
    elif cmd == "confirm":
        assert "--go" in sys.argv, "confirm needs Will's go (--go)"
        confirm(cache)

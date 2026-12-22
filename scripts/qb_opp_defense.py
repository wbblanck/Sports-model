"""Opponent-defense adjustment of QB ratings (docs/qb_opp_defense_preregistration.md, v2.1).

  python scripts/qb_opp_defense.py fit  <cache>          reads nflverse data up to 2021 only; writes
                                                         data/backtests/qb_opp_defense_constants.json, docs/qb_opp_defense_fit.txt
  python scripts/qb_opp_defense.py smoke <cache>         runs the test code path on 2016-2020 (fit seasons) into /tmp; reads no confirm season
  python scripts/qb_opp_defense.py test <cache>          runs M1-M4 and Q1-Q4 ONCE on 2005-2015 and 2022-2025; writes docs/qb_opp_defense_report.md
                                                         and data/backtests/qb_opp_defense.json. Needs Will's go-ahead.
<cache> holds nflverse schedules.parquet and pbp_<season>.parquet for 1999-2025 (scripts/gamesim_cache.py + older pbp).
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import batch1 as B1

from nflbet import config
from nflbet.ats import elo as E
from nflbet.ats import qbdef as Q
from nflbet.gamesim import personnel as P
from nflbet.quant.stats import holm_levels

BT = config.ROOT / "data" / "backtests"
FIT = B1.FIT
QS = B1.QS
GRID_P = list(itertools.product([180, 365, 730], [200, 600, 1800], [0.5, 1.0]))  # Dd, Kd, lambda
GRID_J = list(itertools.product([180, 365, 730], [200, 600, 1800]))              # DJ, lambda_d
LAM_Q = 200.0
Z80 = 0.84


def qg_table(d, last):
    pbp = pl.concat([pl.read_parquet(f"{d}/pbp_{s}.parquet") for s in range(1999, last + 1)], how="diagonal_relaxed")
    return Q.qb_games_opp(pbp)


def qmap(sched, last, qg, rater):
    qbd = P.qb_delta(sched.filter(pl.col("season").is_in(list(range(1999, last + 1)))), qg, rater)
    return {(g, E.FRANCHISE.get(t, t)): v for g, t, v in zip(qbd["game_id"], qbd["team"], qbd["qb_delta"])}


def arm_raters(qg, r0, kind, setting):
    if kind == "U":
        return P.QBRater(qg, r0)
    if kind == "P":
        dd, kd, lam = setting
        return P.QBRater(Q.adjust(qg, dd, kd, lam), r0)
    dj, ld = setting
    return Q.JointRater(qg, r0, dj, LAM_Q, ld)


def fit(d):
    ek = json.loads((BT / "elo_constants.json").read_text())
    gk = json.loads((BT / "gamesim_constants.json").read_text())
    r0 = gk["personnel"]["replacement"]
    sched, games = B1.load(d, 2021)
    meta = games.select("game_id", "game_type", "home_score", "away_score", "result")
    reg_fit = lambda x: x.join(meta, on="game_id").filter(pl.col("season").is_in(FIT), pl.col("game_type") == "REG")
    qg = qg_table(d, 2021)
    lines, out = [], {"r0": r0, "lam_q": LAM_Q}

    def best_q(qb, c):
        res = [(B1.win_ll(reg_fit(E.run(games, ek["k"], ek["h"], c, qb, q))), q) for q in QS]
        return min(res)

    def finish(qb, c, q):
        x = reg_fit(E.run(games, ek["k"], ek["h"], c, qb, q).join(E.scoring_level(games), on="game_id"))
        return E.fit_b(x["d"].to_numpy(), x["level"].to_numpy(), x["home_score"].to_numpy(), x["away_score"].to_numpy())

    qb_u = qmap(sched, 2021, qg, arm_raters(qg, r0, "U", None))
    best = min((B1.win_ll(reg_fit(E.run(games, ek["k"], ek["h"], c, qb_u, q))), q, c) for q, c in itertools.product(QS, B1.CS))
    ll, q, c = best
    out["U"] = {"c": c, "q": q, "b": finish(qb_u, c, q), "logloss": ll}
    lines.append(f"U refit: q {q}, c {c:.3f}, log loss {ll:.5f} (committed batch 1: q 400, c 0.5)")
    allfits = {"U": [[None, ll, q]]}
    for kind, grid in (("P", GRID_P), ("J", GRID_J)):
        rows = []
        for st in grid:
            qb = qmap(sched, 2021, qg, arm_raters(qg, r0, kind, st))
            l_, q_ = best_q(qb, c)
            rows.append((st, l_, q_))
            lines.append(f"{kind} {st}: best q {q_}, log loss {l_:.5f}")
        st, l_, q_ = min(rows, key=lambda r: r[1])
        qb = qmap(sched, 2021, qg, arm_raters(qg, r0, kind, st))
        out[kind] = {"setting": list(st), "c": c, "q": q_, "b": finish(qb, c, q_), "logloss": l_,
                     "logloss_range": [min(r[1] for r in rows), max(r[1] for r in rows)]}
        lines.append(f"{kind} chosen {st}: q {q_}, log loss {l_:.5f}; across settings {out[kind]['logloss_range']}")
        allfits[kind] = [[list(r[0]), r[1], r[2]] for r in rows]
    out["all_settings"] = allfits
    (BT / "qb_opp_defense_constants.json").write_text(json.dumps(out, indent=1))  # settings first; power below may be rerun
    (config.ROOT / "docs" / "qb_opp_defense_fit.txt").write_text("\n".join(lines) + "\n")
    out["power_fit_seasons"] = power_on_fit(d, sched, games, qg, out, ek, r0)
    lines.append("Power on fit seasons: " + json.dumps(out["power_fit_seasons"]))
    (BT / "qb_opp_defense_constants.json").write_text(json.dumps(out, indent=1))
    (config.ROOT / "docs" / "qb_opp_defense_fit.txt").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


def arms(sched, last, qg, r0, cons, ek):
    """Rating objects, QB maps and Elo + QB fair-margin frames for U, P, J (plus plain Elo)."""
    games = E.prep(sched.filter(pl.col("season") <= last))
    raters = {"U": arm_raters(qg, r0, "U", None), "P": arm_raters(qg, r0, "P", tuple(cons["P"]["setting"])),
              "J": arm_raters(qg, r0, "J", tuple(cons["J"]["setting"]))}
    fair = {"Elo": B1.elo_frame(games, ek["k"], ek["h"], ek["c"], ek["b"]).select("game_id", "season", "week", pl.col("fair").alias("Elo"))}
    for a in ("U", "P", "J"):
        k = cons[a]
        qb = qmap(sched, last, qg, raters[a])
        fair[a] = B1.elo_frame(games, ek["k"], ek["h"], k["c"], k["b"], qb, k["q"]).select("game_id", pl.col("fair").alias(a))
    x = fair["Elo"]
    for a in ("U", "P", "J"):
        x = x.join(fair[a], on="game_id")
    meta = games.select("game_id", "game_type", "result", "home_score", "away_score")
    return raters, x.join(meta, on="game_id").filter(pl.col("game_type") == "REG"), games


def power_on_fit(d, sched, games, qg, cons, ek, r0):
    """Paired SE of M and Q statistics on the fit seasons with the chosen settings; detectable size at 0.05/8, 80% power."""
    from statistics import NormalDist
    raters, x, _ = arms(sched, 2021, qg, r0, cons, ek)
    z = NormalDist().inv_cdf(1 - 0.05 / 8) + Z80
    x = x.filter(pl.col("season").is_in(FIT), pl.col("week").is_between(2, 17))
    cl = (x["season"] * 100 + x["week"]).to_numpy()
    m = x["result"].to_numpy().astype(float)
    res = {}
    for a in ("P", "J"):
        v = Q.margin_d(x["U"].to_numpy(), x[a].to_numpy(), m)
        pt, dr = Q.boot_draws(lambda ix, v=v: v[ix].mean(), cl, b=500)
        res[f"M_{a}"] = {"mean": pt, "se": float(dr.std()), "detectable": float(z * dr.std())}
    fr = Q.qb_level_frame(qg.filter(pl.col("season").is_in(FIT)), {a: raters[a] for a in ("U", "P", "J")})
    cq = (fr["season"] * 100 + fr["week"]).to_numpy()
    n = fr["n"].to_numpy().astype(float)
    for a in ("P", "J"):
        dq = Q.qb_level_d(fr["y"], fr["n"], fr["U"], fr[a])
        pt, dr = Q.boot_draws(lambda ix, dq=dq: dq[ix].sum() / n[ix].sum(), cq, b=500)
        res[f"Q_{a}"] = {"mean": pt, "se": float(dr.std()), "detectable": float(z * dr.std())}
    return res


def run_tests(d, last, sample_a, sample_b, tag, weeks_a=(2, 17), weeks_b=(2, 18)):
    cons = json.loads((BT / "qb_opp_defense_constants.json").read_text())
    ek = json.loads((BT / "elo_constants.json").read_text())
    sched = pl.read_parquet(f"{d}/schedules.parquet").filter(pl.col("season") <= last)
    qg = qg_table(d, last)
    raters, x, games = arms(sched, last, qg, cons["r0"], cons, ek)
    fr = Q.qb_level_frame(qg, raters)
    res, draws = {}, {}
    for name, seasons, weeks in (("A", sample_a, weeks_a), ("B", sample_b, weeks_b)):
        if not seasons:
            continue
        xs = x.filter(pl.col("season").is_in(seasons), pl.col("week").is_between(*weeks))
        cl = (xs["season"] * 100 + xs["week"]).to_numpy()
        m = xs["result"].to_numpy().astype(float)
        for a in ("P", "J"):
            v = Q.margin_d(xs["U"].to_numpy(), xs[a].to_numpy(), m)
            pt, dr = Q.boot_draws(lambda ix, v=v: v[ix].mean(), cl)
            res[f"M_{a}_{name}"] = {"n": len(v), "mean": pt, "p": Q.one_sided_p(dr)}
            draws[f"M_{a}_{name}"] = dr
        fq = fr.filter(pl.col("season").is_in(seasons))
        cq = (fq["season"] * 100 + fq["week"]).to_numpy()
        n = fq["n"].to_numpy().astype(float)
        for a in ("P", "J"):
            dq = Q.qb_level_d(fq["y"], fq["n"], fq["U"], fq[a])
            pt, dr = Q.boot_draws(lambda ix, dq=dq: dq[ix].sum() / n[ix].sum(), cq)
            res[f"Q_{a}_{name}"] = {"n": fq.height, "mean": pt, "p": Q.one_sided_p(dr)}
            draws[f"Q_{a}_{name}"] = dr
        # descriptive: each arm against plain Elo, and MAE
        res[f"MAE_{name}"] = {c: float(np.abs(xs[c].to_numpy() - m).mean()) for c in ("Elo", "U", "P", "J")}
        for a in ("U", "P", "J"):
            v = Q.margin_d(xs["Elo"].to_numpy(), xs[a].to_numpy(), m)
            pt, dr = Q.boot_draws(lambda ix, v=v: v[ix].mean(), cl)
            res[f"vsElo_{a}_{name}"] = {"mean": pt, "ci95": [float(np.quantile(dr, .025)), float(np.quantile(dr, .975))]}
    fam = {k: v["p"] for k, v in res.items() if k[0] in "MQ" and k[1] == "_"}
    if tag == "forward":   # descriptive: no Holm, no verdict; 95% two-sided intervals
        for k in fam:
            res[k]["ci95"] = [float(np.quantile(draws[k], .025)), float(np.quantile(draws[k], .975))]
        (BT / "qb_opp_defense_forward_2026.json").write_text(json.dumps({"weeks": list(weeks_a), "results": res}, indent=1, default=str))
        txt = ["# Test 16 forward check, 2026 weeks 2-14 (descriptive, frozen constants)", ""] + [
            f"- {k}: n {res[k]['n']}, mean {res[k]['mean']:+.5f}, 95% interval {res[k]['ci95'][0]:+.5f} to {res[k]['ci95'][1]:+.5f}" for k in sorted(fam)]
        txt += ["", "MAE: " + json.dumps(res["MAE_A"])]
        (config.ROOT / "docs" / "qb_opp_defense_forward_2026.md").write_text("\n".join(txt) + "\n")
        print("\n".join(txt))
        return
    hl = holm_levels(fam)
    for k, (lvl, ok) in hl.items():
        res[k]["holm_level"], res[k]["pass"] = lvl, bool(ok)
        lo, hi = np.quantile(draws[k], [lvl, 1 - lvl])
        res[k]["ci_at_holm_level"] = [float(lo), float(hi)]
    for arm in ("P", "J"):
        res[f"verdict_{arm}"] = {"margin_helps": bool(res[f"M_{arm}_A"]["pass"] and res[f"M_{arm}_B"]["pass"]),
                                 "rating_improves": bool(res[f"Q_{arm}_A"]["pass"] and res[f"Q_{arm}_B"]["pass"])}
    (Path("/tmp") / f"qb_opp_defense_{tag}.json" if tag == "smoke" else BT / "qb_opp_defense.json").write_text(
        json.dumps({"constants": cons, "results": res}, indent=1, default=str))
    lines = [f"# Opponent-defense adjustment of QB ratings: results ({tag})", "",
             "Pre-registration: docs/qb_opp_defense_preregistration.md (v2.1). Holm over 8 tests, one-sided, week-clustered bootstrap.", "",
             "| Test | n | mean | p | Holm level | interval at Holm level | pass |", "|---|---|---|---|---|---|---|"]
    for k in sorted(fam):
        r = res[k]
        lines.append(f"| {k} | {r['n']} | {r['mean']:+.5f} | {r['p']:.4f} | {r['holm_level']:.5f} | "
                     f"{r['ci_at_holm_level'][0]:+.5f} to {r['ci_at_holm_level'][1]:+.5f} | {'PASS' if r['pass'] else 'FAIL'} |")
    lines += ["", "Fit (2016-2020, from docs/qb_opp_defense_fit.txt): U q %s c %s (committed batch 1: q 400, c 0.5); P setting %s q %s; J setting %s q %s." % (
        cons["U"]["q"], cons["U"]["c"], cons["P"]["setting"], cons["P"]["q"], cons["J"]["setting"], cons["J"]["q"]),
        "Registered power statement (paired SE on fit seasons, detectable size at Holm 0.05/8 and 80% power): " + json.dumps(cons["power_fit_seasons"]), "",
        "Verdicts: " + json.dumps({a: res[f'verdict_{a}'] for a in ('P', 'J')}), "",
              "Descriptive: " + json.dumps({k: v for k, v in res.items() if k.startswith(("MAE", "vsElo"))}, default=str)]
    out = Path("/tmp/qb_opp_defense_smoke.md") if tag == "smoke" else config.ROOT / "docs" / "qb_opp_defense_report.md"
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


def smoke(d):
    run_tests(d, 2020, [2016, 2017], [2018, 2019, 2020], "smoke")


def forward(d):
    """2026 weeks 2-14, frozen constants, descriptive (Will, 2026-12-17: weeks 1-14, not 14-18; week 1 has no rating history)."""
    run_tests(d, 2026, [2026], [], "forward", weeks_a=(2, 14))


def test(d):
    run_tests(d, 2025, B1.TEST_M, [2022, 2023, 2024, 2025], "final")


if __name__ == "__main__":
    {"fit": fit, "smoke": smoke, "test": test, "forward": forward}[sys.argv[1]](sys.argv[2])

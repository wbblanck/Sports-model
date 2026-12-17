"""Test 13 (docs/nfeloqb_term_preregistration.md): nfeloqb's quarterback rating vs ours inside the frozen Elo + QB.

  python scripts/nfeloqb_term.py <cache> <nfeloqb_clone>

<cache>: schedules.parquet (1999-2026, 2026 weeks <= 14 used) and pbp_<season>.parquet 1999-2026.
<nfeloqb_clone>: local clone of greerreNFL/nfeloqb (scratch; nothing from it is committed).
Runs the fit, then scores the confirm samples once. Writes docs/nfeloqb_term_report.md and
data/backtests/nfeloqb_term.json (aggregates only)."""
from __future__ import annotations

import hashlib
import io
import json
import os
import subprocess
import sys

import numpy as np
import polars as pl

from nflbet import config
from nflbet.ats import elo as E
from nflbet.gamesim import nfeloqb_term as T
from nflbet.gamesim import personnel as P

BT = config.ROOT / "data" / "backtests"
PATH = "Other Data/weekly_qb_states.csv"
COLS = ["player_id", "last_game_date", "last_game_season", "current_value", "value_pre"]
FIT = list(range(2016, 2021))
QS = list(range(0, 1001, 50))
QN = [0, 0.5, 1, 1.5, 2, 2.5, 3, 3.3, 4, 5, 6, 8, 10, 12, 16, 20]
B, ALPHA, PLAN_SD = 2000, 0.05, 12.886


def git(clone, *a) -> bytes:
    return subprocess.run(["git", "-C", clone, *a], capture_output=True, check=True).stdout


def load_states(clone, sha):
    raw = git(clone, "show", f"{sha}:{PATH}")
    df = pl.read_csv(io.BytesIO(raw), columns=COLS, schema_overrides={"last_game_date": pl.Utf8})
    return T.with_day(df), hashlib.sha256(raw).hexdigest()


def win_ll(x):
    y = x.filter(pl.col("result") != 0)
    return float(E.logloss(y["p"], (y["result"] > 0).cast(float)).mean())


def elo_frame(games, k, h, c, b, qb=None, q=0.0):
    r = E.run(games, k, h, c, qb, q).join(E.scoring_level(games), on="game_id")
    mh, ma = E.means(r["d"], r["level"], b)
    return r.with_columns(pl.Series("fair", mh - ma))


def main(cache, clone):
    ek = json.loads((BT / "elo_constants.json").read_text())
    bk = json.loads((BT / "batch1_constants.json").read_text())["eloqb"]
    gk = json.loads((BT / "gamesim_constants.json").read_text())
    out, lines = {}, []
    k, h, c = ek["k"], ek["h"], 0.5
    assert bk["c"] == 0.5 and ek["c"] == 0.5

    sched = pl.read_parquet(f"{cache}/schedules.parquet").filter(~((pl.col("season") == 2026) & (pl.col("week") > 14)))
    games = E.prep(sched)
    meta = games.select("game_id", "game_type", "home_score", "away_score", "result")
    pbp = pl.concat([pl.read_parquet(f"{cache}/pbp_{s}.parquet", columns=[
        "season_type", "qb_dropback", "qb_epa", "passer_player_id", "rusher_player_id", "posteam", "game_id", "game_date", "season", "week"])
        for s in range(1999, 2027)], how="diagonal_relaxed")
    pbp = pbp.filter(~((pl.col("season") == 2026) & (pl.col("week") > 14)))
    qg = P.qb_games(pbp)
    key = lambda d: {(g, E.FRANCHISE.get(t, t)): v for g, t, v in zip(d["game_id"], d["team"], d["qb_delta"])}  # noqa: E731
    ours = key(P.qb_delta(sched, qg, P.QBRater(qg, gk["personnel"]["replacement"])))

    # ---- nfeloqb states: latest file, and dated copies for 2025-2026
    git(clone, "fetch", "-q", "origin")
    head_sha = git(clone, "rev-parse", "origin/HEAD").decode().strip()
    head, head_hash = load_states(clone, head_sha)
    debut = T.debut_level(head, FIT)
    lat = key(P.qb_delta(sched, qg, T.NQBRater(head, debut)))
    commits = [(l.split()[0], int(l.split()[1])) for l in git(clone, "log", "--format=%H %ct", head_sha, "--", PATH).decode().splitlines()]
    late = sched.filter(pl.col("season") >= 2025, pl.col("game_type") == "REG", pl.col("home_team").is_not_null())
    late = late.with_columns(pl.col("gameday").map_elements(P._day, return_dtype=pl.Int64).alias("gday"))
    assign = {r["game_id"]: T.pick_vintage(commits, r["gday"]) for r in late.iter_rows(named=True)}
    vint = dict(lat)
    dropped, ages = set(), []
    for sha in sorted({v for v in assign.values() if v}):
        st, _ = load_states(clone, sha)
        ids = [g for g, v in assign.items() if v == sha]
        vint.update(key(P.qb_delta(sched.filter(pl.col("game_id").is_in(ids)), qg, T.NQBRater(st, debut))))
    for g, v in assign.items():
        if v is None:
            dropped.add(g)
    out["nfeloqb_commit"], out["nfeloqb_sha256"], out["debut_level"] = head_sha, head_hash, debut
    out["vintages_used"] = len({v for v in assign.values() if v})
    out["games_no_vintage"] = len(dropped)
    lines.append(f"nfeloqb latest commit {head_sha[:10]}, sha256 {head_hash[:16]}; debut level {debut:.3f}; "
                 f"{out['vintages_used']} dated copies used; {len(dropped)} of {late.height} games of 2025-2026 without a copy within 8 days.")

    # ---- fit on 2016-2020 (before any confirm sample is scored)
    g_fit = games.filter(pl.col("season") <= 2020)
    reg_fit = lambda x: x.join(meta, on="game_id").filter(pl.col("season").is_in(FIT), pl.col("game_type") == "REG")  # noqa: E731
    lls_o = {q: win_ll(reg_fit(E.run(g_fit, k, h, c, ours, q))) for q in QS}
    q_o = min(lls_o, key=lls_o.get)
    lls_n = {q: win_ll(reg_fit(E.run(g_fit, k, h, c, vint, q))) for q in QN}
    q_n = min(lls_n, key=lls_n.get)
    fitb = lambda qb_, q_: (lambda x: E.fit_b(x["d"].to_numpy(), x["level"].to_numpy(), x["home_score"].to_numpy(),  # noqa: E731
                                              x["away_score"].to_numpy()))(reg_fit(E.run(g_fit, k, h, c, qb_, q_).join(E.scoring_level(g_fit), on="game_id")))
    b_n = fitb(vint, q_n)
    b_o = fitb(ours, q_o)  # pre-registered: if the recheck differs from the committed q, the refit value is used
    out["fit"] = {"ours_q_recheck": q_o, "ours_b_refit": b_o, "ours_ll_at_committed_q": lls_o[bk["q"]], "ours_q_committed": bk["q"], "ours_ll_by_q": lls_o, "nfelo_q": q_n, "nfelo_b": b_n, "nfelo_ll_by_q": lls_n}
    lines.append(f"Fit 2016-2020: ours q {q_o} (committed {bk['q']}, log loss there {lls_o[bk['q']]:.5f}), b {b_o:.4f} (committed {bk['b']:.4f}); nfeloqb scale q' {q_n} Elo per value point, b {b_n:.4f}; "
                 f"log loss ours {lls_o[q_o]:.5f}, nfeloqb {lls_n[q_n]:.5f}, no QB term {lls_o[0]:.5f}.")

    fE = elo_frame(games, k, h, c, ek["b"])
    fO = elo_frame(games, k, h, c, b_o, ours, q_o)
    fN = elo_frame(games, k, h, c, b_n, vint, q_n)
    fL = elo_frame(games, k, h, c, b_n, lat, q_n)
    df = fE.select("game_id", "season", "week", pl.col("fair").alias("E"), pl.col("p").alias("pE")) \
        .join(fO.select("game_id", pl.col("fair").alias("O"), pl.col("p").alias("pO")), on="game_id") \
        .join(fN.select("game_id", pl.col("fair").alias("N"), pl.col("p").alias("pN")), on="game_id") \
        .join(fL.select("game_id", pl.col("fair").alias("L")), on="game_id").join(meta, on="game_id") \
        .filter(pl.col("game_type") == "REG").with_columns((pl.col("season") * 100 + pl.col("week")).alias("cl"))

    def smp(lo, hi, wk_lo, wk_hi, drop=False):
        s = df.filter(pl.col("season").is_between(lo, hi), pl.col("week").is_between(wk_lo, wk_hi))
        return s.filter(~pl.col("game_id").is_in(list(dropped))) if drop else s

    SMOKE = bool(os.environ.get("SMOKE"))  # pipeline check on the fit seasons only; writes under /tmp
    SA, SB = (smp(2016, 2018, 2, 17), smp(2019, 2020, 2, 18)) if SMOKE else (smp(2005, 2008, 2, 17), smp(2025, 2025, 2, 18, True))
    SF, S1 = smp(2026, 2026, 2, 14, True), smp(2026, 2026, 1, 1, True)
    SP = pl.concat([SB, SF])
    # power, from the fit seasons, printed before the confirm samples are scored
    sf = smp(2016, 2020, 2, 17)
    sdz = {"N-O": float((sf["N"] - sf["O"]).std()), "O-N": float((sf["O"] - sf["N"]).std()), "N-E": float((sf["N"] - sf["E"]).std())}
    sig = float((sf["result"] - sf["E"]).std())
    mult = 2.394 + 0.842
    out["power"] = {"fit_sd_z": sdz, "fit_resid_sd": sig, "planning_sd": PLAN_SD, "detectable_slope": {
        s: {z: mult * sig / (v * np.sqrt(n)) for z, v in sdz.items()} for s, n in (("A", SA.height), ("B", SB.height))}}
    lines.append(f"Fit-season SD of Z: N-O {sdz['N-O']:.3f}, N-E {sdz['N-E']:.3f} points; Elo residual SD {sig:.3f}. Detectable slope "
                 f"(80% power, Holm 0.05/6): A {out['power']['detectable_slope']['A']['N-O']:.2f} (n {SA.height}), "
                 f"B {out['power']['detectable_slope']['B']['N-O']:.2f} (n {SB.height}) for N-O.")
    print("\n".join(lines), flush=True)
    if os.environ.get("FIT_ONLY"):
        return

    # ---- tests, scored once
    def reg(s, kind):
        m = s["result"].to_numpy().astype(float)
        O_, N_, E_ = (s[c_].to_numpy() for c_ in ("O", "N", "E"))
        y, z = {"E1": (m - O_, N_ - O_), "E2": (m - N_, O_ - N_), "E3": (m - E_, N_ - E_)}[kind]
        return T.slope_boot(y, z, s["cl"].to_numpy(), B)

    names = [f"{t}({s})" for s in "AB" for t in ("E1", "E2", "E3")]
    res, ps = {}, {}
    for nm in names:
        t, s = nm[:2], nm[3]
        sl, dr = reg(SA if s == "A" else SB, t)
        res[nm] = (sl, dr)
        ps[nm] = float(np.mean(dr[~np.isnan(dr)] <= 0)) if not np.isnan(sl) else 1.0
    hm = T.holm(ps, ALPHA)
    tests = {}
    for nm in names:
        thr, ok = hm[nm]
        sl, dr = res[nm]
        lo, hi = (float(np.nanquantile(dr, thr)), float(np.nanquantile(dr, 1 - thr))) if not np.isnan(sl) else (float("nan"),) * 2
        tests[nm] = {"slope": sl, "p": ps[nm], "holm_level": thr, "pass": bool(ok), "lo": lo, "hi": hi}
    out["tests"] = tests

    def cell(s):
        a, b_ = tests[f"E1({s})"]["pass"], tests[f"E2({s})"]["pass"]
        return {(True, False): "nfeloqb adds", (False, True): "ours adds", (True, True): "both add", (False, False): "neither adds"}[(a, b_)]
    out["cells"] = {"A": cell("A"), "B": cell("B")}
    out["verdict"] = out["cells"]["A"] if out["cells"]["A"] == out["cells"]["B"] else "did not replicate"

    # ---- descriptive
    def desc(nm, s, thr=0.05):
        if s.height == 0:
            return {"n": 0}
        m = s["result"].to_numpy().astype(float)
        d = {"n": s.height}
        for a in ("E", "O", "N", "L"):
            d[f"mae_{a}"] = float(np.mean(np.abs(m - s[a].to_numpy())))
        for a, p in (("E", "pE"), ("O", "pO"), ("N", "pN")):
            d[f"ll_{a}"] = win_ll(s.rename({p: "p"}))
        cl = s["cl"].to_numpy()
        for lab, a, b2 in (("O_minus_N", "O", "N"), ("E_minus_N", "E", "N"), ("E_minus_O", "E", "O")):
            ab = np.abs(m - s[a].to_numpy()) - np.abs(m - s[b2].to_numpy())
            sq = (m - s[a].to_numpy()) ** 2 - (m - s[b2].to_numpy()) ** 2
            for tag, v in (("mae", ab), ("sq", sq)):
                mu, dr = T.mean_boot(v, cl, B)
                d[f"{tag}_diff_{lab}"] = [mu, float(np.quantile(dr, thr / 2)), float(np.quantile(dr, 1 - thr / 2))]
        for kind in ("E1", "E2", "E3"):
            sl, dr = reg(s, kind)
            d[f"slope_{kind}"] = [sl, float(np.nanquantile(dr, thr / 2)), float(np.nanquantile(dr, 1 - thr / 2))] if not np.isnan(sl) else None
        d["mae_N_latest_file"] = float(np.mean(np.abs(m - s["L"].to_numpy())))
        d["corr_O_N_effect"] = float(np.corrcoef(s["O"] - s["E"], s["N"] - s["E"])[0, 1])
        return d

    samples = {"A 2005-2008 wk2-17": SA, "B 2025 wk2-18": SB, "F 2026 wk2-14": SF, "F1 2026 wk1": S1, "pooled B+F": SP,
               "2009-2015 wk2-17": smp(2009, 2015, 2, 17), "2005-2015 wk2-17": smp(2005, 2015, 2, 17), "2021 wk2-18": smp(2021, 2021, 2, 18),
               "2022-2024 wk2-18": smp(2022, 2024, 2, 18), "2022-2025 wk2-18": smp(2022, 2025, 2, 18), "fit 2016-2020 wk2-17": sf}
    out["samples"] = {nm: desc(nm, s) for nm, s in samples.items()}
    out["by_season_mae"] = {str(s): {a: float(np.mean(np.abs(g["result"].to_numpy() - g[a].to_numpy()))) for a in ("E", "O", "N")}
                            for s, g in ((s, df.filter((pl.col("season") == s) & pl.col("week").is_between(2, 18))) for s in range(2005, 2027))
                            if g.height}
    rep = out["samples"]["2022-2025 wk2-18"]
    out["repro_batch3"] = {"n": rep["n"], "mae_E": rep["mae_E"], "mae_O": rep["mae_O"], "batch3_E": 9.964, "batch3_O": 9.902}
    if SMOKE:
        import pathlib
        pathlib.Path("/tmp/nfeloqb_term_smoke.json").write_text(json.dumps(out, indent=1, default=float))
        print(json.dumps({k_: out[k_] for k_ in ("tests", "cells", "repro_batch3")}, indent=1, default=float))
        return
    (BT / "nfeloqb_term.json").write_text(json.dumps(out, indent=1, default=float))
    write_report(out, lines)
    print(json.dumps({k_: out[k_] for k_ in ("cells", "verdict", "repro_batch3")}, indent=1, default=float))


def write_report(o, lines):
    f = lambda v, n=3: f"{v:.{n}f}"  # noqa: E731
    r = ["# nfeloqb's QB term vs ours inside Elo + QB: results (test 13)", "",
         "Pre-registration: docs/nfeloqb_term_preregistration.md (with amendment 1). Run once on 2026-12-17. Numbers: "
         "data/backtests/nfeloqb_term.json. No nfelo file is committed; only aggregates are reported.", "", "## Run facts"]
    r += [f"- {l}" for l in lines]
    rp = o["repro_batch3"]
    r += [f"- Reproduction of batch 3 on {rp['n']} games 2022-2025 weeks 2-18: plain Elo MAE {f(rp['mae_E'])} (batch 3: 9.964), "
          f"ours Elo + QB {f(rp['mae_O'])} (batch 3: 9.902).", "", "## Registered tests (Holm 0.05, six one-sided tests; slope of the encompassing regression)", "",
          "| Test | Slope | p | Holm level | Interval at that level | Pass |", "|---|---|---|---|---|---|"]
    lab = {"E1": "nfeloqb adds to ours", "E2": "ours adds to nfeloqb", "E3": "nfeloqb adds to no QB term"}
    for nm, t in o["tests"].items():
        r.append(f"| {nm} {lab[nm[:2]]} | {f(t['slope'])} | {f(t['p'],4)} | {f(t['holm_level'],4)} | {f(t['lo'])} to {f(t['hi'])} | {'PASS' if t['pass'] else 'fail'} |")
    r += ["", f"Cells: sample A (2005-2008) **{o['cells']['A']}**; sample B (2025) **{o['cells']['B']}**. Verdict rule: **{o['verdict']}**.", "",
          "## Descriptive (no verdict; 95% intervals)", "",
          "| Sample | n | MAE plain Elo | MAE ours | MAE nfeloqb | Win log loss E / O / N | O minus N MAE diff | O minus N squared-error diff | slope E1 | slope E2 | slope E3 |",
          "|---|---|---|---|---|---|---|---|---|---|---|"]
    iv = lambda v: "n/a" if v is None else f"{f(v[0])} [{f(v[1])}, {f(v[2])}]"  # noqa: E731
    for nm, d in o["samples"].items():
        if d["n"] == 0:
            continue
        r.append(f"| {nm} | {d['n']} | {f(d['mae_E'])} | {f(d['mae_O'])} | {f(d['mae_N'])} | {f(d['ll_E'],4)} / {f(d['ll_O'],4)} / {f(d['ll_N'],4)} | "
                 f"{iv(d['mae_diff_O_minus_N'])} | {iv(d['sq_diff_O_minus_N'])} | {iv(d['slope_E1'])} | {iv(d['slope_E2'])} | {iv(d['slope_E3'])} |")
    r += ["", "A positive MAE or squared-error difference means nfeloqb's arm has the lower error.", "",
          "## Disclosures", "- Recorded starters are hindsight in every arm; nfeloqb's parameters were last committed 2024-12-29 and "
          "rating code is unchanged since, so 2025-2026 are outside its parameters; 2005-2024 may be inside.",
          "- The full published nfeloqb forecast (`qbelo_prob1`) and the expected-starter variant were not produced (amendment 1, item 4).",
          "- Power is stated in the pre-registration; the detectable slopes with the real spread are in the run facts above."]
    (config.ROOT / "docs" / "nfeloqb_term_report.md").write_text("\n".join(r) + "\n")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

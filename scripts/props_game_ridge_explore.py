"""Exploration run of docs/props_game_ridge_preregistration.md: Engine B-1.1 with and without the game-level ridge_v2
forecasts (B-G), fitted on 2018-2021 and scored on 2022-2023 only. Also the placebo (validation 5). No 2024+ outcome and
no price is read. Writes docs/props_game_ridge_explore.md and data/backtests/props_game_ridge_explore.json.

Run from scripts/: python props_game_ridge_explore.py   (about 10 minutes, CPU)."""
import hashlib
import json
import sys
import time

import numpy as np
import polars as pl

import engine_b_tune as T
from nflbet.config import ROOT
from nflbet.engine import baselines as BL, scoring as S
from nflbet.engine.challenger import model as M
from nflbet.gamesim import game_ridge as G
from nflbet.quant.stats import holm

SIMS, N_BOOT, MARKETS = T.SIMS, 10_000, list(BL.MARKETS)
FC = ROOT / "data" / "backtests" / "game_ridge_v2_forecasts_2018_2023.csv"
REPORT_FC = ROOT / "data" / "backtests" / "game_ridge_v2_forecasts_report.json"
OUT_MD, OUT_JSON = ROOT / "docs" / "props_game_ridge_explore.md", ROOT / "data" / "backtests" / "props_game_ridge_explore.json"
Z_POWER = 3.479878507049665          # z(1 - 0.05/12) + z(0.8): 80% power at the first Holm step of 6, two-sided
FLOOR = 0.01                          # carried only if the improvement is at least 1% of B-1.1's CRPS


def boot(diff, cluster, n=N_BOOT, seed=0):
    ids, inv = np.unique(cluster, return_inverse=True)
    sums, counts = np.bincount(inv, weights=diff), np.bincount(inv).astype(float)
    pick = np.random.default_rng(seed).integers(0, len(ids), size=(n, len(ids)))
    means = sums[pick].sum(axis=1) / counts[pick].sum(axis=1)
    p = min(1.0, 2 * min((1 + (means <= 0).sum()) / (n + 1), (1 + (means >= 0).sum()) / (n + 1)))
    return {"mean": float(diff.mean()), "lo": float(np.quantile(means, 0.025)), "hi": float(np.quantile(means, 0.975)),
            "se": float(means.std(ddof=1)), "p": float(p)}


def run_arm(fit, tune, base, label):
    t0 = time.time()
    P = M.fit_tails(M.fit(fit), tune)
    out = {}
    for i, market in enumerate(MARKETS):
        ycol = BL.MARKETS[market][0]
        m = BL.eligible(tune, market).to_numpy() & tune["played"].to_numpy()
        rows, y = tune.filter(pl.Series(m)), tune[ycol].to_numpy()[m]
        x = M.simulate(P, rows, market, SIMS, np.random.default_rng([1, i]))
        ec = S.crps_samples(x, y)
        b = base["markets"][market]
        bc = S.crps(S.nb_cdf(BL.means(rows, market, b["constants"])[b["chosen"]], b["baselines"][b["chosen"]]["size"], T.KMAX[market]), y)
        qs = {q: np.quantile(x, q, axis=1, method="inverted_cdf") for q in (0.05, 0.25, 0.5, 0.75, 0.95)}
        out[market] = {"ec": ec, "bc": bc, "y": y, "week": (rows["season"] * 100 + rows["week"]).to_numpy(),
                       "season": rows["season"].to_numpy(), "position": rows["position"].to_numpy(),
                       "g_missing": float(rows["g_total"].is_null().mean()) if "g_total" in rows.columns else None,
                       "coverage": {str(lv): S.coverage_samples(x, y, lv) for lv in (0.5, 0.8, 0.9)},
                       "pinball": {str(q): float(np.mean(np.where(y >= v, q * (y - v), (q - 1) * (y - v)))) for q, v in qs.items()},
                       "bias": float(x.mean() - y.mean())}
    print(f"{label}: {time.time() - t0:.0f}s", flush=True)
    return P, out


def coefficients(P):
    res = {}
    for vol, names in P["names"].items():
        beta = np.asarray(P["count"][vol]["beta"], float)
        res[vol] = {n: float(beta[1 + names.index(n)]) for n in G.GAME_NAMES if n in names}
    return res


def compare(A, B):
    res = {}
    for market in MARKETS:
        a, b = A[market], B[market]
        d = b["ec"] - a["ec"]
        r = boot(d, a["week"])
        r.update({"n": int(len(d)), "weeks": int(len(np.unique(a["week"]))), "crps_b11": float(a["ec"].mean()),
                  "crps_bg": float(b["ec"].mean()), "baseline_crps": float(a["bc"].mean()),
                  "rel_gain_pct": float(-100 * d.mean() / a["ec"].mean()),
                  "detectable": float(Z_POWER * r["se"]), "detectable_pct": float(100 * Z_POWER * r["se"] / a["ec"].mean()),
                  "by_season": {int(s): float(d[a["season"] == s].mean()) for s in np.unique(a["season"])},
                  "by_position": {str(p): [int((a["position"] == p).sum()), float(d[a["position"] == p].mean())] for p in np.unique(a["position"])},
                  "coverage_bg": b["coverage"], "coverage_b11": a["coverage"], "pinball_bg": b["pinball"], "pinball_b11": a["pinball"],
                  "bias_bg": b["bias"], "bias_b11": a["bias"], "g_missing_share": b["g_missing"],
                  "bg_vs_baseline": float((b["ec"] - a["bc"]).mean())})
        res[market] = r
    return res


def main() -> int:
    rep = json.loads(REPORT_FC.read_text())
    assert hashlib.sha256(FC.read_bytes()).hexdigest() == rep["sha256"], "forecast file changed"
    fc = pl.read_csv(FC)
    base = json.loads((ROOT / "data" / "backtests" / "engine_baselines.json").read_text())
    ref = json.loads((ROOT / "data" / "backtests" / "engine_b_tune_B-1.1.json").read_text())["independent_crps"]
    fit0, tune0 = T.load(T.FIT), T.load(T.TUNE)
    fit_g, tune_g = G.attach(fit0, fc), G.attach(tune0, fc)
    PA, A = run_arm(fit0, tune0, base, "B-1.1")
    with G.game_columns():
        PB, B = run_arm(fit_g, tune_g, base, "B-G")
        sh = G.shuffled(fc, seed=0)
        _, PL = run_arm(G.attach(fit0, sh), G.attach(tune0, sh), base, "placebo")
    main_res, plac = compare(A, B), compare(A, PL)
    repro = {m: {"recorded": ref[m], "refit": main_res[m]["crps_b11"], "rel_diff_pct": 100 * (main_res[m]["crps_b11"] / ref[m] - 1)} for m in MARKETS}
    hp, hpl = holm({m: r["p"] for m, r in main_res.items()}), holm({m: r["p"] for m, r in plac.items()})
    carry = {}
    for m, r in main_res.items():
        conds = {"holm_reject": bool(hp[m]) and r["mean"] < 0, "floor_1pct": r["rel_gain_pct"] >= 100 * FLOOR,
                 "same_sign_both_seasons": all(v < 0 for v in r["by_season"].values()),
                 "placebo_no_improvement_rejection": not (bool(hpl[m]) and plac[m]["mean"] < 0)}
        carry[m] = {**conds, "carried": all(conds.values()), "underpowered": bool((not hp[m]) and r["detectable_pct"] > 100 * FLOOR)}
    missing = max(B[m]["g_missing"] for m in MARKETS)
    res = {"forecast_sha256": rep["sha256"], "sims": SIMS, "bootstrap": N_BOOT, "main": main_res, "placebo": plac, "holm_main": hp,
           "holm_placebo": hpl, "carry": carry, "reproduction": repro, "max_missing_forecast_share": missing,
           "placebo_improvement_rejection_any": any(bool(hpl[m]) and plac[m]["mean"] < 0 for m in MARKETS),
           "coef_bg": coefficients(PB)}
    OUT_JSON.write_text(json.dumps(res, indent=1, default=float) + "\n")
    L = ["# Game-level ridge_v2 forecasts as features for Engine B-1.1: exploration result (2022-2023)", "",
         "Pre-registration: `docs/props_game_ridge_preregistration.md`. Written by `scripts/props_game_ridge_explore.py` from the",
         f"forecast file `{FC.name}` (sha256 `{rep['sha256'][:16]}`). Fitted on 2018-2021, scored on 2022-2023 only; no 2024+ outcome and no price was read.",
         f"CRPS in the stat's own units, lower is better; {SIMS:,} runs per row; week-clustered bootstrap, {N_BOOT:,} resamples.", "",
         "## Comparator reproduction (B-1.1 refit today vs its recorded tune-season score, runs drawn market by market)", "",
         "| Market | Recorded | Refit | Difference |", "|---|---|---|---|",
         *[f"| {m} | {r['recorded']:.3f} | {r['refit']:.3f} | {r['rel_diff_pct']:+.2f}% |" for m, r in repro.items()], "",
         f"Largest share of scored rows without a forecast: {missing:.2%} (limit 2%).", "",
         "## B-G minus B-1.1 (negative = the game forecasts help)", "",
         "| Market | Rows | B-1.1 CRPS | B-G CRPS | Mean diff | 95% interval | p | Holm (6, 0.05) | Gain % of B-1.1 | 2022 | 2023 | SE | Detectable diff (80%) | as % of B-1.1 |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for m, r in main_res.items():
        s = r["by_season"]
        L.append(f"| {m} | {r['n']:,} | {r['crps_b11']:.3f} | {r['crps_bg']:.3f} | {r['mean']:+.4f} | {r['lo']:+.4f} to {r['hi']:+.4f} | {r['p']:.4f} | "
                 f"{'**reject**' if hp[m] else 'no'} | {r['rel_gain_pct']:+.2f}% | {s[2022]:+.4f} | {s[2023]:+.4f} | {r['se']:.4f} | {r['detectable']:.4f} | {r['detectable_pct']:.2f}% |")
    L += ["", "## Carry-forward gates (all four needed)", "",
          "| Market | Holm improvement | Gain at least 1% | Same sign both seasons | Placebo shows no improvement rejection | Carried | Underpowered |",
          "|---|---|---|---|---|---|---|"]
    for m, c in carry.items():
        yn = lambda b: "yes" if b else "no"
        L.append(f"| {m} | {yn(c['holm_reject'])} | {yn(c['floor_1pct'])} | {yn(c['same_sign_both_seasons'])} | {yn(c['placebo_no_improvement_rejection'])} | "
                 f"**{yn(c['carried'])}** | {yn(c['underpowered'])} |")
    L += ["", "## Placebo (validation 5): forecasts shuffled across games within each season-week, B-G refit, minus B-1.1", "",
          "| Market | Mean diff | 95% interval | p | Holm |", "|---|---|---|---|---|",
          *[f"| {m} | {r['mean']:+.4f} | {r['lo']:+.4f} to {r['hi']:+.4f} | {r['p']:.4f} | {'reject' if hpl[m] else 'no'} |" for m, r in plac.items()], "",
          "Reading of the pre-registered rule: only a Holm rejection in the *improvement* direction counts as a failed placebo "
          "(it would mean the code lets the model see something real); a rejection in the worsening direction (noise columns "
          "adding variance) is reported here but is not a code bug. Improvement rejections in any market: "
          f"{'YES' if res['placebo_improvement_rejection_any'] else 'none'}.", "",
          "## Reported, not gated", "",
          "| Market | B-G minus frozen baseline | B-1.1 minus frozen baseline | Bias B-1.1 / B-G | Coverage 50/80/90 B-1.1 | Coverage 50/80/90 B-G |",
          "|---|---|---|---|---|---|"]
    for m, r in main_res.items():
        L.append(f"| {m} | {r['bg_vs_baseline']:+.3f} | {r['crps_b11'] - r['baseline_crps']:+.3f} | {r['bias_b11']:+.3f} / {r['bias_bg']:+.3f} | "
                 + " / ".join(f"{r['coverage_b11'][k]:.1%}" for k in ("0.5", "0.8", "0.9")) + " | "
                 + " / ".join(f"{r['coverage_bg'][k]:.1%}" for k in ("0.5", "0.8", "0.9")) + " |")
    L += ["", "By position, mean B-G minus B-1.1 (rows): " + "; ".join(
        f"{m}: " + ", ".join(f"{p} {v[1]:+.4f} ({v[0]:,})" for p, v in r["by_position"].items()) for m, r in main_res.items()), "",
          "Fitted coefficients on the standardized columns of the count models (log link; intercept excluded): "
          + "; ".join(f"{v}: " + ", ".join(f"{k} {c:+.3f}" for k, c in d.items()) for v, d in res["coef_bg"].items()) + ".", ""]
    OUT_MD.write_text("\n".join(L) + "\n")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main())

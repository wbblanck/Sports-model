"""Anchored test A (docs/props_anchored_preregistration.md, with its amendment of 2026-12-10): fit on 2024 and score on 2025 (Action Network DK NJ);
then fit on 2024-2025 and score on 2026 weeks 5-13 (ParlayAPI DK). Reads data/backtests/props_price_phase1.csv. Descriptive; carries an arm forward or not.

  python scripts/props_anchor.py
"""
import os as _os; _os.environ.setdefault("ENGINE_B_VERSION", "B-1.2")   # shadow/research: B-1.2 (live default is B-1.1, model.py)
import hashlib
import json
import sys
from statistics import NormalDist

import numpy as np
import polars as pl

from nflbet.config import ROOT
from nflbet.propsml import anchor as AN, price as P

CSV = ROOT / "data" / "backtests" / "props_price_phase1.csv"
OUT_JSON, OUT_MD, OUT_W = ROOT / "data" / "backtests" / "props_anchor_results.json", ROOT / "docs" / "props_anchored_results.md", ROOT / "data" / "backtests" / "props_anchor_weights_2024_25.json"
BOOT, SEED, LEVEL = 10_000, 7, 0.05 / 2
MARKETS = ["pass_att", "pass_yds", "rush_att", "rush_yds", "rec", "rec_yds"]


def boot(d: np.ndarray, week: np.ndarray) -> dict:
    ids, inv = np.unique(week, return_inverse=True)
    sums, cnt = np.bincount(inv, weights=d), np.bincount(inv).astype(float)
    pick = np.random.default_rng(SEED).integers(0, len(ids), size=(BOOT, len(ids)))
    m = sums[pick].sum(axis=1) / cnt[pick].sum(axis=1)
    p = 2 * min((np.sum(m <= 0) + 1) / (BOOT + 1), (np.sum(m >= 0) + 1) / (BOOT + 1))
    a = LEVEL / 2
    return {"mean": float(d.mean()), "lo95": float(np.quantile(m, 0.025)), "hi95": float(np.quantile(m, 0.975)),
            "lo": float(np.quantile(m, a)), "hi": float(np.quantile(m, 1 - a)), "se": float(m.std()), "p": float(min(p, 1.0))}


def weight_intervals(p_dk, p_x, y, week, reps=2000) -> dict:
    ids, inv = np.unique(week, return_inverse=True)
    rng = np.random.default_rng(SEED)
    rows = [np.flatnonzero(inv == i) for i in range(len(ids))]
    ws = []
    for _ in range(reps):
        ix = np.concatenate([rows[i] for i in rng.integers(0, len(ids), len(ids))])
        ws.append(AN.fit(p_dk[ix], p_x[ix], y[ix]))
    ws = np.array(ws)
    return {k: [float(np.quantile(ws[:, j], 0.025)), float(np.quantile(ws[:, j], 0.975))] for j, k in enumerate("abc")}


def prep(d: pl.DataFrame) -> dict:
    p_dk = np.array([P.quote(o, u)[0] for o, u in d.select("over", "under").iter_rows()])
    return {"dk": p_dk, "t": d["p_t"].to_numpy(), "b": d["p_b"].to_numpy(), "y": (d["y"].to_numpy() > d["line"].to_numpy()).astype(float),
            "week": (d["season"] * 100 + d["week"]).to_numpy(), "market": d["market"].to_numpy()}


def step(train: dict, test: dict, with_weights_ci: bool) -> dict:
    out = {"n_fit": int(len(train["y"])), "n_score": int(len(test["y"])), "arms": {}}
    wm = AN.fit_market_only(train["dk"], train["y"])
    p_m = AN.predict_market_only(wm, test["dk"])
    ll_dk, ll_m = P.log_loss(test["dk"], test["y"]), P.log_loss(p_m, test["y"])
    out["market_only"] = {"weights": [float(x) for x in wm], "m_minus_dk": boot(ll_m - ll_dk, test["week"]), "dk_log_loss": float(ll_dk.mean())}
    for arm, name in (("t", "T-props-2"), ("b", "B-1.2")):
        w = AN.fit(train["dk"], train[arm], train["y"])
        p_a = AN.predict(w, test["dk"], test[arm])
        ll_a, ll_raw = P.log_loss(p_a, test["y"]), P.log_loss(test[arm], test["y"])
        r = {"name": name, "weights": [float(x) for x in w], "log_loss": {"anchored": float(ll_a.mean()), "raw_model": float(ll_raw.mean()), "market_only": float(ll_m.mean()), "dk": float(ll_dk.mean())},
             "a_minus_dk": boot(ll_a - ll_dk, test["week"]), "a_minus_m": boot(ll_a - ll_m, test["week"]), "raw_minus_dk": boot(ll_raw - ll_dk, test["week"]),
             "by_market": {m: {"n": int((test["market"] == m).sum()), "a_minus_dk": float((ll_a - ll_dk)[test["market"] == m].mean())} for m in MARKETS}}
        if with_weights_ci:
            r["weight_ci"] = weight_intervals(train["dk"], train[arm], train["y"], train["week"])
        out["arms"][arm] = r
    return out


def main() -> int:
    d = pl.read_csv(CSV)
    a1 = d.filter(pl.col("phase") == "1a")
    s1 = step(prep(a1.filter(pl.col("season") == 2024)), prep(a1.filter(pl.col("season") == 2025)), True)
    s2 = step(prep(a1), prep(d.filter(pl.col("phase") == "1b")), False)
    # frozen weights: the 2024-2025 fit
    tr = prep(a1)
    frozen = {"fit": "Action Network DK NJ 2024-2025 weeks 2-18, pooled over six markets", "csv_sha256": hashlib.sha256(CSV.read_bytes()).hexdigest(),
              "market_only": [float(x) for x in AN.fit_market_only(tr["dk"], tr["y"])],
              "T-props-2": [float(x) for x in AN.fit(tr["dk"], tr["t"], tr["y"])], "B-1.2": [float(x) for x in AN.fit(tr["dk"], tr["b"], tr["y"])], "form": "logit P = a + b logit(P_DK) + c logit(P_model); market_only has no c"}
    OUT_W.write_text(json.dumps(frozen, indent=1) + "\n")
    carried = {}
    for arm in ("t", "b"):
        r1, r2 = s1["arms"][arm], s2["arms"][arm]
        carried[arm] = bool(r1["a_minus_dk"]["hi"] < 0 and r1["a_minus_m"]["hi"] < 0 and r2["a_minus_m"]["mean"] < 0)
    OUT_JSON.write_text(json.dumps({"step1": s1, "step2": s2, "carried": carried, "frozen_weights": frozen}, indent=1, default=float) + "\n")
    f = lambda d_: f"{d_['mean']:+.4f} ({d_['lo95']:+.4f} to {d_['hi95']:+.4f})"
    L = ["# Anchored test A (descriptive; fit before score)", "",
         "Pre-registration: docs/props_anchored_preregistration.md with its amendment. Written by `scripts/props_anchor.py`. Log loss gaps, lower is better; "
         "intervals are 95% week-clustered (the decision uses the wider level 0.05 / 2 = 97.5% interval).", ""]
    for title, s in (("Step 1: fit on 2024, scored on 2025 (Action Network DraftKings, weeks 2-18)", s1), ("Step 2: fit on 2024-2025, scored on 2026 weeks 5-13 (ParlayAPI DraftKings)", s2)):
        L += [f"## {title}", "", f"{s['n_fit']:,} props to fit, {s['n_score']:,} to score. DraftKings log loss {s['market_only']['dk_log_loss']:.4f}. "
              f"Market only (c = 0: DraftKings re-scaled; a = {s['market_only']['weights'][0]:+.3f}, b = {s['market_only']['weights'][1]:.3f}) minus DraftKings: {f(s['market_only']['m_minus_dk'])}.", "",
              "| Arm | a / b / c | Raw model minus DK | Anchored minus DK | Anchored minus market-only |", "|---|---|---|---|---|"]
        for arm, r in s["arms"].items():
            w = r["weights"]
            ci = r.get("weight_ci")
            wtxt = f"{w[0]:+.3f} / {w[1]:.3f} / {w[2]:.3f}" + (f" (b {ci['b'][0]:.2f} to {ci['b'][1]:.2f}; c {ci['c'][0]:.2f} to {ci['c'][1]:.2f})" if ci else "")
            L.append(f"| {r['name']} | {wtxt} | {f(r['raw_minus_dk'])} | {f(r['a_minus_dk'])} | {f(r['a_minus_m'])} |")
        L.append("")
        L += ["Per market, anchored minus DraftKings (mean log loss gap):", "", "| Market | Props | " + " | ".join(r["name"] for r in s["arms"].values()) + " |", "|---|---|" + "---|" * len(s["arms"])]
        for m in MARKETS:
            n = next(iter(s["arms"].values()))["by_market"][m]["n"]
            L.append(f"| {m} | {n:,} | " + " | ".join(f"{r['by_market'][m]['a_minus_dk']:+.4f}" for r in s["arms"].values()) + " |")
        L.append("")
    L += ["## Decision (pre-registered)", "", "An arm is carried when, at level 0.05 / 2, anchored minus DraftKings and anchored minus market-only are both entirely below 0 on step 1, and the step-2 mean of anchored minus market-only is below 0.", ""]
    for arm, name in (("t", "T-props-2"), ("b", "B-1.2")):
        r1, r2 = s1["arms"][arm], s2["arms"][arm]
        L.append(f"- {name}: step 1 anchored-DK upper bound {r1['a_minus_dk']['hi']:+.4f}, anchored-M upper bound {r1['a_minus_m']['hi']:+.4f}; step 2 anchored-M mean {r2['a_minus_m']['mean']:+.4f} -> **{'carried' if carried[arm] else 'not carried'}**.")
    L += ["", f"Frozen weights (2024-2025 fit) saved in `data/backtests/{OUT_W.name}`."]
    OUT_MD.write_text("\n".join(L) + "\n")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main())

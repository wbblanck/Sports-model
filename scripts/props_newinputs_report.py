"""Verdicts of docs/props_newinputs_preregistration.md from the saved per-row scores. Writes
data/backtests/props_newinputs.json and docs/props_newinputs.md.

  python scripts/props_newinputs_report.py [--without-tabfm]      (the flag: TabFM's run is not finished yet)"""
from __future__ import annotations

import os
os.environ.setdefault("ENGINE_B_VERSION", "B-1.2")

import glob
import json
import sys

import numpy as np
import polars as pl

import newinputs_sides as NS
from nflbet.config import ROOT

SCORES = ROOT / "data" / "cache" / "newinputs_scores"
SAVED = "/mnt/project-files/all_models_cache_2026-12-22/test/scores"
RESULT, REPORT = ROOT / "data" / "backtests" / "props_newinputs.json", ROOT / "docs" / "props_newinputs.md"
ERAS = {"2024-2025": (2024, 2025), "2022-2023": (2022, 2023)}
DRAWS, SEED = 20_000, 0
ALIAS = {"B-1.1": ("B-1.1 live", "B-1.1 new heads"), "B-1.2": ("B-1.2 live", "B-1.2 new heads")}
MARKETS = 15
DOUBLED = ("tds", "pass_rush_yds", "rush_rec_yds")             # two volumes, so the input builder appends the columns twice


def tabfm() -> list[pl.DataFrame]:
    import props_tabfm as P
    arms = {m: v["arm"] for m, v in P.frozen()["markets"].items()}
    out = []
    for arm, folder in (("without", P.ROOT / "data" / "cache" / "tabfm"), ("with", P.ROOT / "data" / "cache" / "tabfm_nx")):
        P.CACHE = folder
        for era in P.ERAS:
            for m in P.MARKETS:
                r = P.rows(era, m)
                per = P.score(m, P.arm_cdfs(era, m, [arms[m]])[arms[m]], r["yt"])
                out.append(pl.DataFrame({"player_id": r["player"], "game_id": r["game"], "model": "TabFM", "market": m,
                                         "score": np.asarray(per, float), "arm": arm}))
    return out


def load() -> pl.DataFrame:
    parts = [] if "--without-tabfm" in sys.argv else tabfm()
    for f in sorted(glob.glob(f"{SCORES}/*.parquet")):
        arm = f.rsplit("/", 1)[1].split("_")[1]
        parts.append(pl.read_parquet(f).with_columns(pl.lit(arm).alias("arm")))
    d = pl.concat(parts, how="diagonal_relaxed")
    assert not d.select("player_id", "game_id", "model", "market", "arm").is_duplicated().any()
    return d.with_columns(pl.col("game_id").str.slice(0, 4).cast(pl.Int32).alias("season"), pl.col("game_id").str.slice(0, 7).alias("week"))


def paired(d: pl.DataFrame, arm: str) -> pl.DataFrame:
    """One row per (model, market, player-game): the score without the columns beside the score in `arm`."""
    key = ["player_id", "game_id", "model", "market"]
    a, b = d.filter(pl.col("arm") == "without"), d.filter(pl.col("arm") == arm).select(*key, pl.col("score").alias("new"))
    j = a.join(b, on=key, how="inner")
    assert j.height == b.height == a.filter(pl.col("model").is_in(b["model"].unique().to_list())).height, (arm, a.height, b.height, j.height)
    return j


def bundle(j: pl.DataFrame) -> dict:
    """The average over markets of the percent change in mean score, whole weeks resampled, the same for every market."""
    weeks = np.unique(j["week"].to_numpy())
    pick = np.random.default_rng(SEED).integers(0, len(weeks), size=(DRAWS, len(weeks)))
    point, draws, markets = [], np.zeros(DRAWS), {}
    for (m,), g in j.sort("market").group_by(["market"], maintain_order=True):
        at = np.searchsorted(weeks, g["week"].to_numpy())
        diff = np.bincount(at, weights=(g["new"] - g["score"]).to_numpy(), minlength=len(weeks))
        base = np.bincount(at, weights=g["score"].to_numpy(), minlength=len(weeks))
        change = 100 * diff.sum() / base.sum()
        point.append(change)
        draws += 100 * diff[pick].sum(axis=1) / base[pick].sum(axis=1)
        markets[m] = {"without": float(g["score"].mean()), "with": float(g["new"].mean()), "change_pct": float(change), "n": g.height}
    draws /= len(point)
    p = min(1.0, 2 * (min((draws <= 0).sum(), (draws >= 0).sum()) + 1) / (DRAWS + 1))
    return {"change_pct": float(np.mean(point)), "chance_helps": float((draws < 0).mean()), "lo": float(np.quantile(draws, 0.025)),
            "hi": float(np.quantile(draws, 0.975)), "p": float(p), "markets_n": len(point), "rows": j.height, "markets": markets}


def holm(p: dict, alpha: float = 0.05) -> set:
    out = set()
    for i, (k, v) in enumerate(sorted(p.items(), key=lambda kv: kv[1])):
        if v > alpha / (len(p) - i):
            break
        out.add(k)
    return out


def known_answer(d: pl.DataFrame) -> dict:
    """2024-2025: each rerun without the columns beside the saved scores of the existing test, per model and market."""
    saved = pl.concat([pl.read_parquet(f) for f in glob.glob(f"{SAVED}/*.parquet")])
    for name, old in ALIAS.items():
        saved = saved.with_columns(pl.when(pl.col("model").is_in(old)).then(pl.lit(name)).otherwise(pl.col("model")).alias("model"))
    mine = d.filter(pl.col("arm") == "without", pl.col("season") >= 2024, pl.col("model") != "TabFM")
    j = mine.join(saved.select("player_id", "game_id", "model", "market", pl.col("score").alias("old")),
                  on=["player_id", "game_id", "model", "market"], how="inner")
    g = j.group_by("model", "market").agg((100 * (pl.col("score").mean() / pl.col("old").mean() - 1)).alias("gap_pct"),
                                          (pl.col("score") - pl.col("old")).abs().max().alias("max"))
    off = g.filter(pl.col("gap_pct").abs() > 0.001).sort("model", "market")
    return {"compared": g.height, "exact": int((g["max"] < 1e-6).sum()), "largest_gap_pct": float(g["gap_pct"].abs().max()),
            "off_by_more_than_0.001_pct": off.to_dicts()}


def main() -> int:
    d = load()
    out = {"known_answer": known_answer(d), "eras": {}, "shuffled": {}, "real_vs_shuffled": {}, "tabfm": "--without-tabfm" not in sys.argv}
    for era, seasons in ERAS.items():
        e = d.filter(pl.col("season").is_in(seasons))
        out["eras"][era] = {m: bundle(g) for (m,), g in paired(e, "with").group_by(["model"], maintain_order=True)}
        sh = e.filter(pl.col("arm") == "shuffled")
        if sh.height:
            keep = e.filter(pl.col("model").is_in(sh["model"].unique().to_list()))
            out["shuffled"][era] = {m: bundle(g) for (m,), g in paired(keep, "shuffled").group_by(["model"], maintain_order=True)}
            # added after review: the real columns measured against the shuffled ones, the same columns carrying nothing
            swap = keep.filter(pl.col("arm") != "without").with_columns(pl.col("arm").replace({"shuffled": "without"}))
            out["real_vs_shuffled"][era] = {m: bundle(g) for (m,), g in paired(swap, "with").group_by(["model"], maintain_order=True)}
    main_era = out["eras"]["2024-2025"]
    short = {m: v["markets_n"] for m, v in main_era.items() if v["markets_n"] != (4 if m == "T-props-1" else MARKETS)}
    assert not short, f"models without all their markets: {short}"
    if "T-props-1" in main_era:                                # known answer: its 2024-2025 confirm run
        rec = json.loads((ROOT / "data" / "backtests" / "props_tabpfn_T-props-1_confirm.json").read_text())["markets"]
        out["tp1_known"] = {m: {"now": x["without"], "recorded": rec[m]["crps"]["T"]} for m, x in main_era["T-props-1"]["markets"].items()}
    out["no_dup"] = {m: bundle(g) for (m,), g in paired(d.filter(pl.col("season") >= 2024, ~pl.col("market").is_in(DOUBLED)),
                                                        "with").group_by(["model"], maintain_order=True)}
    out["sides"] = NS.table()                                  # amendment 1: which side of DraftKings' line
    assert set(out["sides"]) == set(main_era), set(out["sides"]) ^ set(main_era)
    short = {m: len(v["markets"]) for m, v in out["sides"].items() if len(v["markets"]) != (4 if m == "T-props-1" else 11)}
    assert not short, f"sides without all their markets: {short}"
    passed = holm({m: v["p"] for m, v in main_era.items()})
    for m, v in main_era.items():
        v["accepted"], v["holm"] = v["change_pct"] < 0, m in passed
    RESULT.write_text(json.dumps(out, indent=1, sort_keys=True))
    REPORT.write_text(report(out))
    print(REPORT.read_text())
    return 0


def sides(s: dict) -> list[str]:
    order = sorted(s, key=lambda m: -s[m]["all"]["change"])
    up = [m for m in order if s[m]["all"]["change"] > 0]
    over_under = [m for m in order if s[m]["all"]["with"] > s[m]["all"]["under"]]
    lines = ["", "## Picking the side of DraftKings' line, 2024-2025 (amendment 1)", "",
             "Over if the model puts the chance of over above 50%, otherwise under. No price is read, so this says nothing by "
             "itself about money. T-props-1 covers 4 markets and the rest cover 11. Models do not all have the same lines (B-1.2, "
             "TabFM, T-props-2 and T-props-1 have fewer), so compare a model with itself, not one model with another.", "",
             f"**Share of winning picks goes up: {len(up)} of {len(s)} models.** With the columns, {len(over_under)} of {len(s)} "
             "beat always taking the under on the same lines" + (f" ({', '.join(over_under)})." if over_under else "."), "",
             "| model | lines | without | with | change (points) | chance it helps | 95% range | always under |", "|---|---|---|---|---|---|---|---|"]
    for m in order:
        v = s[m]["all"]
        lines.append(f"| {m} | {v['picks']:,} | {v['without']:.2f}% | {v['with']:.2f}% | {v['change']:+.2f} | {100 * v['chance_helps']:.0f}% "
                     f"| {v['lo']:+.2f} to {v['hi']:+.2f} | {v['under']:.2f}% |")
    lines += ["", "### By market (descriptive; not picked from)", "",
              "| market | models that go up | median change (points) | highest share with the columns | always under |", "|---|---|---|---|---|"]
    for x in sorted({x for v in s.values() for x in v["markets"]}):
        c = {m: s[m]["markets"][x] for m in s if x in s[m]["markets"]}
        best = max(c, key=lambda m: c[m]["with"])
        lines.append(f"| {x} | {sum(v['change'] > 0 for v in c.values())} of {len(c)} | {np.median([v['change'] for v in c.values()]):+.2f} "
                     f"| {c[best]['with']:.1f}% ({best}, {c[best]['picks']:,} lines) | {c[best]['under']:.1f}% |")
    return lines


def change(d: dict, m: str) -> float:
    return d[m]["change_pct"]


def report(out: dict) -> str:
    a, b = out["eras"]["2024-2025"], out["eras"]["2022-2023"]
    sh = out["shuffled"].get("2024-2025", {})
    order = sorted(a, key=lambda m: a[m]["change_pct"])
    yes = [m for m in order if a[m]["accepted"]]
    k = out["known_answer"]
    lines = ["# Target depth and red-zone work in the player-prop forecasts", "",
             "Rules: `docs/props_newinputs_preregistration.md`. Research only; no engine, tracker or dashboard changed.", "",
             ("**Not yet included:** " if not out["tabfm"] else "**Not included:** ") + ("TabFM (still running) and " if not out["tabfm"] else "")
             + "TabICLv2, tabpfn_v2, tft_v1, c1, c2, c3, c6, r_tft, r_lgbm_tft, and T-props-1 outside its four frozen markets "
             "(passing attempts and yards, rushing attempts and yards).", "",
             f"**Accepted (2024-2025 average below zero): {len(yes)} of {len(a)} models.** A negative change means better forecasts.",
             "", "| model | change in score, 2024-25 | chance it helps | 95% range | rows | 2022-23 | shuffled columns, 2024-25 | accepted |",
             "|---|---|---|---|---|---|---|---|"]
    for m in order:
        v = a[m]
        s = f"{sh[m]['change_pct']:+.3f}%" if m in sh else "not run"
        lines.append(f"| {m} | {v['change_pct']:+.3f}% | {100 * v['chance_helps']:.0f}% | {v['lo']:+.3f}% to {v['hi']:+.3f}% | {v['rows']:,} "
                     f"| {b[m]['change_pct']:+.3f}% | {s} | {'yes' if v['accepted'] else 'no'} |")
    vs = out["real_vs_shuffled"].get("2024-2025", {})
    below = [m for m in order if a[m]["hi"] < 0]
    lines += ["", "## Read this with the table (added after a fresh review)", "",
              f"- The changes are small: the best is {a[order[0]]['change_pct']:+.3f}% of the score. Only {len(below)} models have a 95% range "
              f"wholly below zero ({', '.join(below)}).",
              f"- {sum(b[m]['change_pct'] >= 0 for m in yes)} of the {len(yes)} accepted models did not improve on 2022-2023.",
              "- The models share parts (the blends are built from the others), so the count of accepted models is not a count of "
              "separate confirmations.",
              f"- Real columns beat shuffled ones in {sum(v['change_pct'] < 0 for v in vs.values())} of {len(vs)} models, so they carry some "
              "information. For many models the cost of 22 more columns eats most of it. TabFM has no shuffled control."]
    if "R-props-1" in vs:
        v = vs["R-props-1"]
        lines.append(f"- R-props-1: on passing yards and rushing yards its gain comes from the spread it puts around a forecast changing "
                     "(the added columns make it choose a stronger penalty), while its point forecasts got slightly worse there (the "
                     f"reviewer's check, not pre-registered). Across all 15 markets shuffled columns move it {sh['R-props-1']['change_pct']:+.3f}%.")
    lines += ["", "## Real columns against shuffled ones, 2024-2025 (added after review; descriptive)", "",
              "| model | change | chance the real ones help | 95% range |", "|---|---|---|---|"]
    for m in sorted(vs, key=lambda m: vs[m]["change_pct"]):
        v = vs[m]
        lines.append(f"| {m} | {v['change_pct']:+.3f}% | {100 * v['chance_helps']:.0f}% | {v['lo']:+.3f}% to {v['hi']:+.3f}% |")
    nd = out["no_dup"]
    flips = [m for m in order if (nd[m]["change_pct"] < 0) != a[m]["accepted"]]
    lines += ["", "## Found by the review of the TabPFN and side results", "",
              "- T-props-2 first ran with its frozen inputs rounded to single precision in the run with the columns and not in the "
              "saved run without them, in six markets. Precision alone moves TabPFN. Those six were rerun at the frozen precision; "
              "the figures here are the rerun.",
              "- A departure from the rules: anytime/count touchdowns, passing + rushing yards and rushing + receiving yards are built "
              "from two volumes, and each appended the 22 columns, so these three got them twice (44). Not rerun. Leaving the three "
              f"markets out of the average, {sum(v['change_pct'] < 0 for v in nd.values())} of {len(nd)} models improve "
              + (f"(verdict differs for {', '.join(f'{m} {change(nd, m):+.3f}%' for m in flips)})." if flips else "(no verdict differs)."),
              "- Engine B simulations give different draws on more than one processor thread. Saved scores and side chances were "
              "made on one thread and match each other row for row."]
    markets = sorted({x for v in a.values() for x in v["markets"]})
    tp = [m for m in ("T-props-2", "T-props-1") if m in a]
    if tp:
        lines += ["", "## T-props-2 and T-props-1 by market, 2024-2025", "", "| model | market | without | with | change |", "|---|---|---|---|---|"]
        lines += [f"| {m} | {x} | {v['without']:.4f} | {v['with']:.4f} | {v['change_pct']:+.3f}% |" for m in tp for x, v in sorted(a[m]["markets"].items())]
    lines += ["", "## By market, 2024-2025 (descriptive; not picked from)", "",
              "| market | models that improve | median change | best change | worst change |", "|---|---|---|---|---|"]
    for x in markets:
        c = {m: a[m]["markets"][x]["change_pct"] for m in a if x in a[m]["markets"]}
        best, worst = min(c, key=c.get), max(c, key=c.get)
        lines.append(f"| {x} | {sum(v < 0 for v in c.values())} of {len(c)} | {np.median(list(c.values())):+.3f}% "
                     f"| {c[best]:+.3f}% ({best}) | {c[worst]:+.3f}% ({worst}) |")
    lines += sides(out["sides"])
    holm_yes = [m for m in order if a[m]["holm"]]
    lines += ["", "## Footnotes", "",
              f"- Holm correction across the {len(a)} models at 5%: " + (", ".join(holm_yes) if holm_yes else "none") + " (two-sided p; either direction).",
              f"- Reruns without the columns against the saved 2024-2025 scores: {k['exact']} of {k['compared']} model-markets "
              f"match row for row and the largest gap in a mean score is {k['largest_gap_pct']:.3f}%, so the committed reproduction "
              "check is not met exactly. B-1.1 passing attempts and yards and six B-1.2 markets have no saved score to compare with. "
              "TabFM and T-props-2 were not rerun without the columns: their saved forecasts are used, and their old inputs in the "
              "new run are the saved values." + (" T-props-1 was run both ways here; without the columns its 2024-2025 means against its "
              "own confirm run are " + ", ".join(f"{m} {v['now']:.4f} (recorded {v['recorded']:.4f})" for m, v in sorted(out["tp1_known"].items()))
              + "." if "tp1_known" in out else ""),
              "- Each market's figures are in `data/backtests/props_newinputs.json`.", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())

"""Verdicts of docs/props_newinputs_preregistration.md from the saved per-row scores. Writes
data/backtests/props_newinputs.json and docs/props_newinputs.md.

  python scripts/props_newinputs_report.py"""
from __future__ import annotations

import os
os.environ.setdefault("ENGINE_B_VERSION", "B-1.2")

import glob
import json

import numpy as np
import polars as pl

from nflbet.config import ROOT

SCORES = ROOT / "data" / "cache" / "newinputs_scores"
SAVED = "/mnt/project-files/all_models_cache_2026-12-22/test/scores"
RESULT, REPORT = ROOT / "data" / "backtests" / "props_newinputs.json", ROOT / "docs" / "props_newinputs.md"
ERAS = {"2024-2025": (2024, 2025), "2022-2023": (2022, 2023)}
DRAWS, SEED = 20_000, 0
ALIAS = {"B-1.1": ("B-1.1 live", "B-1.1 new heads"), "B-1.2": ("B-1.2 live", "B-1.2 new heads")}
MARKETS = 15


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
    parts = tabfm()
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
    assert j.height == b.height, (arm, j.height, b.height)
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
    out = {"known_answer": known_answer(d), "eras": {}, "shuffled": {}}
    for era, seasons in ERAS.items():
        e = d.filter(pl.col("season").is_in(seasons))
        out["eras"][era] = {m: bundle(g) for (m,), g in paired(e, "with").group_by(["model"], maintain_order=True)}
        sh = e.filter(pl.col("arm") == "shuffled")
        if sh.height:
            keep = e.filter(pl.col("model").is_in(sh["model"].unique()))
            out["shuffled"][era] = {m: bundle(g) for (m,), g in paired(keep, "shuffled").group_by(["model"], maintain_order=True)}
    main_era = out["eras"]["2024-2025"]
    short = {m: v["markets_n"] for m, v in main_era.items() if v["markets_n"] != MARKETS}
    assert not short, f"models without all {MARKETS} markets: {short}"
    passed = holm({m: v["p"] for m, v in main_era.items()})
    for m, v in main_era.items():
        v["accepted"], v["holm"] = v["change_pct"] < 0, m in passed
    RESULT.write_text(json.dumps(out, indent=1, sort_keys=True))
    REPORT.write_text(report(out))
    print(REPORT.read_text())
    return 0


def report(out: dict) -> str:
    a, b = out["eras"]["2024-2025"], out["eras"]["2022-2023"]
    sh = out["shuffled"].get("2024-2025", {})
    order = sorted(a, key=lambda m: a[m]["change_pct"])
    yes = [m for m in order if a[m]["accepted"]]
    k = out["known_answer"]
    lines = ["# Target depth and red-zone work in the player-prop forecasts", "",
             "Rules: `docs/props_newinputs_preregistration.md`. Research only; no engine, tracker or dashboard changed.", "",
             f"**Accepted (2024-2025 average below zero): {len(yes)} of {len(a)} models.** A negative change means better forecasts.",
             "", "| model | change in score, 2024-25 | chance it helps | 95% range | rows | 2022-23 | shuffled columns, 2024-25 | accepted |",
             "|---|---|---|---|---|---|---|---|"]
    for m in order:
        v = a[m]
        s = f"{sh[m]['change_pct']:+.3f}%" if m in sh else "not run"
        lines.append(f"| {m} | {v['change_pct']:+.3f}% | {100 * v['chance_helps']:.0f}% | {v['lo']:+.3f}% to {v['hi']:+.3f}% | {v['rows']:,} "
                     f"| {b[m]['change_pct']:+.3f}% | {s} | {'yes' if v['accepted'] else 'no'} |")
    markets = sorted({x for v in a.values() for x in v["markets"]})
    lines += ["", "## By market, 2024-2025 (descriptive; not picked from)", "",
              "| market | models that improve | median change | best change | worst change |", "|---|---|---|---|---|"]
    for x in markets:
        c = {m: a[m]["markets"][x]["change_pct"] for m in a}
        best, worst = min(c, key=c.get), max(c, key=c.get)
        lines.append(f"| {x} | {sum(v < 0 for v in c.values())} of {len(c)} | {np.median(list(c.values())):+.3f}% "
                     f"| {c[best]:+.3f}% ({best}) | {c[worst]:+.3f}% ({worst}) |")
    holm_yes = [m for m in order if a[m]["holm"]]
    lines += ["", "## Footnotes", "",
              f"- Holm correction across the {len(a)} models at 5%: " + (", ".join(holm_yes) if holm_yes else "none") + " (two-sided p; either direction).",
              f"- Reruns without the columns against the saved 2024-2025 scores: {k['exact']} of {k['compared']} model-markets "
              f"match row for row; the largest gap in a mean score is {k['largest_gap_pct']:.3f}%.",
              "- Each market's figures are in `data/backtests/props_newinputs.json`.", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())

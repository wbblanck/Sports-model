"""Scores the coverage groups (docs/gamesim_shells_preregistration.md, Amendment 1) from the files gamesim_shells.py wrote.

Usage: PYTHONPATH=src:scripts python scripts/gamesim_shells_report.py <cache dir> power|test|table
  power  2022-2023 game runs: the difference test A can see
  test   2024-2025 -> data/backtests/gamesim_shells.json and the rows behind it
  table  2026 weeks 9-13 with Will's weeks 1-8 table -> data/backtests/gamesim_shells_table.json
Every difference is with the layer minus without it: below zero means it helps."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import shells as SH

BT = config.ROOT / "data" / "backtests"
B = 20000


def by_seed(cache, pattern) -> dict:
    out: dict = {}
    for f in sorted(Path(cache).glob(pattern)):
        out.setdefault(int(f.stem.rsplit("_", 1)[1]), []).append(pl.read_parquet(f))
    assert out, pattern
    return {s: pl.concat(x) for s, x in sorted(out.items())}


def boot(num, cl, den=None, seed: int = 7) -> dict:
    """Weeks resampled; the statistic is sum(num) / sum(den) (den = 1 per row if not given)."""
    num, cl = np.asarray(num, float), np.asarray(cl)
    den = np.ones(len(num)) if den is None else np.asarray(den, float)
    ids, inv = np.unique(cl, return_inverse=True)
    s, n = np.bincount(inv, num), np.bincount(inv, den)
    pick = np.random.default_rng(seed).integers(0, len(ids), (B, len(ids)))
    m = s[pick].sum(1) / n[pick].sum(1)
    below, above, zero = (float(v.mean()) for v in (m < 0, m > 0, m == 0))
    return {"n": int(den.sum()), "weeks": len(ids), "diff": float(num.sum() / den.sum()), "chance_helps": below + zero / 2,
            "lo95": float(np.quantile(m, 0.025)), "hi95": float(np.quantile(m, 0.975)), "p": min(1.0, 2 * (min(below, above) + zero) + 1 / B)}


def game_table(frames: dict, arm: str) -> tuple[pl.DataFrame, dict]:
    """Per game, from the mean forecast over seeds: errors with and without. Also each seed's own difference."""
    frames = {s: x.sort("game_id") for s, x in frames.items() if f"{arm}_fair_on" in x.columns}
    first = next(iter(frames.values()))
    assert all(x["game_id"].to_list() == first["game_id"].to_list() for x in frames.values())

    def diffs(f):
        m = np.abs(first["result"].to_numpy() - f["fair_on"]) - np.abs(first["result"].to_numpy() - f["fair_off"])
        t = np.abs(first["total"].to_numpy() - f["total_on"]) - np.abs(first["total"].to_numpy() - f["total_off"])
        return m, t
    each = {s: {c: x[f"{arm}_{c}"].to_numpy() for c in ("fair_on", "fair_off", "total_on", "total_off")} for s, x in frames.items()}
    mean = {c: np.mean([e[c] for e in each.values()], axis=0) for c in ("fair_on", "fair_off", "total_on", "total_off")}
    m, t = diffs(mean)
    out = first.select("game_id", "season", "week", "result", "total", "spread_line", "total_line").with_columns(
        *[pl.Series(c, v) for c, v in mean.items()], pl.Series("margin", m), pl.Series("points", t), pl.Series("both", m + t))
    return out, {s: float((diffs(e)[0] + diffs(e)[1]).mean()) for s, e in each.items()}


def weeks(x):
    return (x["season"] * 100 + x["week"]).to_numpy()


def prop_table(frames: dict) -> tuple[pl.DataFrame, dict]:
    """Per prop, from the mean chance over seeds: log loss of each arm."""
    keys = ["season", "week", "player_id", "market", "line"]
    frames = {s: x.sort(keys) for s, x in frames.items()}            # the loader's row order changes between runs
    first = next(iter(frames.values()))
    assert not first.select(keys).is_duplicated().any()
    assert all(x.select(keys).equals(first.select(keys)) for x in frames.values())
    arms = [c for c in first.columns if c.startswith("p_")]
    y = first["over"].to_numpy().astype(float)
    ll = lambda p: -(y * np.log(np.clip(p, 0.02, 0.98)) + (1 - y) * np.log(1 - np.clip(p, 0.02, 0.98)))  # noqa: E731
    out = first.select(*keys, "over").with_columns(
        *[pl.Series(c, np.mean([x[c].to_numpy() for x in frames.values()], axis=0)) for c in arms])
    out = out.with_columns(*[pl.Series("ll" + c[1:], ll(out[c].to_numpy())) for c in arms])
    seeds = {}
    for s, x in frames.items():
        a, b = x["p_off"].to_numpy(), x["p_P"].to_numpy()
        ok = ~np.isnan(a) & ~np.isnan(b)
        seeds[s] = float((ll(b) - ll(a))[ok].mean())
    return out, seeds


def prop_diff(p, on, off) -> dict:
    x = p.filter(pl.col(on).is_not_nan(), pl.col(off).is_not_nan())
    return boot((x[on] - x[off]).to_numpy(), weeks(x)) | {"with": float(x[on].mean()), "without": float(x[off].mean())}


def score_props(p, seeds) -> dict:
    out = {"P": prop_diff(p, "ll_P", "ll_off") | {"per_seed": seeds}, "both_pieces": prop_diff(p, "ll_PT", "ll_off"),
           "P_in_props_mix_layer": prop_diff(p, "ll_mix_P", "ll_mix_off")}
    out["by_market"] = {}
    for m in sorted(p["market"].unique()):
        q = p.filter(pl.col("market") == m)
        out["by_market"][m] = {"P": prop_diff(q, "ll_P", "ll_off"), "both_pieces": prop_diff(q, "ll_PT", "ll_off")}
        if m in ("rec", "rec_yds"):
            out["by_market"][m]["P_in_props_mix_layer"] = prop_diff(q, "ll_mix_P", "ll_mix_off")
        out["by_market"][m]["P_by_season"] = {str(y): prop_diff(x, "ll_P", "ll_off") for (y,), x in q.sort("season").group_by("season", maintain_order=True)}
    x = p.filter(pl.col("market").is_in(["rec", "rec_yds"]), pl.col("p_off").is_not_nan())
    out["receiving_chance_moved"] = float((x["p_P"] - x["p_off"]).abs().mean())
    return out


def score_games(frames) -> tuple[dict, pl.DataFrame]:
    g, seeds = game_table(frames, "new")
    out = {"current": {c: boot(g[c], weeks(g)) for c in ("both", "margin", "points")}, "per_seed": seeds,
           "margin_moved": float((g["fair_on"] - g["fair_off"]).abs().mean())}
    old, _ = game_table(frames, "old")
    out["older"] = {c: boot(old[c], weeks(old)) for c in ("both", "margin", "points")}
    return out, g


def power(cache):
    g, seeds = game_table(by_seed(cache, "shells_games_202[23]_*.parquet"), "new")
    res = {"games": g.height, "per_seed": seeds, "diff": boot(g["both"], weeks(g)), "per_game_sd": float(g["both"].std()),
           "smallest_80pct_512_games": 2.8 * float(g["both"].std()) / 512 ** 0.5}
    print(json.dumps(res, indent=1))


def test(cache):
    r = pl.read_parquet(f"{cache}/shells_plays_receivers.parquet")
    t = pl.read_parquet(f"{cache}/shells_plays_team.parquet")
    d = lambda x, a: (x[a + "_on"] - x[a + "_off"]).to_numpy()  # noqa: E731
    res = {"step1": {"P": boot(d(r, "who") + d(r, "caught"), weeks(r), r["targets"]), "P_who": boot(d(r, "who"), weeks(r), r["targets"]),
                     "P_caught": boot(d(r, "caught"), weeks(r), r["targets"]), "P_yards_sq": boot(d(r, "yards"), weeks(r), r["catches"]),
                     "T": boot((t["on"] - t["off"]).to_numpy(), weeks(t), t["db"])}}
    res["step1_by_season"] = {str(s): {"P": boot(d(x, "who") + d(x, "caught"), weeks(x), x["targets"])} for (s,), x in r.sort("season").group_by("season", maintain_order=True)}
    p, seeds = prop_table(by_seed(cache, "shells_props_202[45]_*.parquet"))
    res["props"] = score_props(p, seeds)
    res["props"]["P_by_season"] = {str(s): prop_diff(x, "ll_P", "ll_off") for (s,), x in p.sort("season").group_by("season", maintain_order=True)}
    res["games"], g = score_games(by_seed(cache, "shells_games_202[45]_*.parquet"))
    res["games"]["by_season"] = {str(s): boot(x["both"], weeks(x)) for (s,), x in g.sort("season").group_by("season", maintain_order=True)}
    a, b = res["games"]["current"]["both"], res["props"]["P"]
    lo, hi = sorted((a, b), key=lambda v: v["p"])                   # Holm over A and B
    lo["p_holm"] = min(1.0, 2 * lo["p"])
    hi["p_holm"] = min(1.0, max(lo["p_holm"], hi["p"]))
    res["reading"] = {}
    for piece, s1, s2, sd in (("P", res["step1"]["P"], b, seeds), ("T", res["step1"]["T"], a, res["games"]["per_seed"])):
        res["reading"][piece] = {"step1_leans_help": s1["chance_helps"] > 0.5, "step2_leans_help": s2["chance_helps"] > 0.5,
                                 "seed_changes_step2_sign": len({v < 0 for v in sd.values()}) > 1}
    (BT / "gamesim_shells.json").write_text(json.dumps(res, indent=1))
    g.write_parquet(BT / "gamesim_shells_games.parquet")
    p.write_parquet(BT / "gamesim_shells_props.parquet")
    r.write_parquet(BT / "gamesim_shells_plays_receivers.parquet")
    t.write_parquet(BT / "gamesim_shells_plays_team.parquet")
    print(json.dumps(res, indent=1))


def stability(t: pl.DataFrame) -> dict:
    """Correlation across the 32 defenses between weeks 1-8 and weeks 9-16, for each type and for man."""
    a, b = (t.filter(pl.col("window") == w).sort("team") for w in ("w1-8", "w9-16"))
    assert a["team"].to_list() == b["team"].to_list()
    out = {c: float(np.corrcoef(a[c], b[c])[0, 1]) for c in SH.TABLE_COLS}
    man = lambda x: (x["cov0"] + x["cov1"] + x["cov2man"]).to_numpy()  # noqa: E731
    return out | {"man": float(np.corrcoef(man(a), man(b))[0, 1])}


def table(cache):
    res = {}
    res["games"], g = score_games(by_seed(cache, "shells_table_games_*.parquet"))
    p, seeds = prop_table(by_seed(cache, "shells_table_props_*.parquet"))
    res["props"] = score_props(p, seeds)
    res["mix_holds"] = stability(pl.read_csv(config.ROOT / "data" / "external" / "shells_fantasypoints_2026.csv"))
    (BT / "gamesim_shells_table.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    {"power": power, "test": test, "table": table}[sys.argv[2]](sys.argv[1])

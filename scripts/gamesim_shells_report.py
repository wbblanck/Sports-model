"""Scores the seven-coverage-type layer (docs/gamesim_shells_preregistration.md) from the files gamesim_shells.py wrote.

Usage: PYTHONPATH=src:scripts python scripts/gamesim_shells_report.py <cache dir> power|test|table [cache26]
  power  2022-2023 game runs -> what difference the 2024-2025 test can see
  test   2024-2025 games and props -> data/backtests/gamesim_shells.json and the rows behind it
  table  2026 weeks 9-13 with Will's weeks 1-8 table, and how much each defense's mix holds from weeks 1-8 to 9-16"""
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


def seeds_of(cache, pattern):
    files = sorted(Path(cache).glob(pattern))
    assert files, pattern
    return files


def game_diffs(files) -> tuple[pl.DataFrame, list[dict]]:
    """Per game: with-minus-without absolute errors, averaged over seeds. Also each seed's mean, to show simulation noise."""
    by_seed = {}
    for f in files:
        by_seed.setdefault(f.stem.rsplit("_", 1)[1], []).append(pl.read_parquet(f))
    frames, per_seed = [], []
    for seed, parts in sorted(by_seed.items()):
        x = pl.concat(parts)
        for v in ("new", "old"):
            x = x.with_columns(((pl.col("result") - pl.col(f"{v}_fair_on")).abs() - (pl.col("result") - pl.col(f"{v}_fair_off")).abs()).alias(f"{v}_margin"),
                               ((pl.col("total") - pl.col(f"{v}_total_on")).abs() - (pl.col("total") - pl.col(f"{v}_total_off")).abs()).alias(f"{v}_total"))
            x = x.with_columns((pl.col(f"{v}_margin") + pl.col(f"{v}_total")).alias(f"{v}_both"),
                               (pl.col(f"{v}_fair_on") - pl.col(f"{v}_fair_off")).abs().alias(f"{v}_moved"))
        frames.append(x.sort("game_id"))
        per_seed.append({"seed": seed, **{c: float(x[c].mean()) for c in ("new_margin", "new_total", "new_both", "old_margin", "old_total", "old_both")}})
    assert all(f["game_id"].to_list() == frames[0]["game_id"].to_list() for f in frames)
    cols = [f"{v}_{m}" for v in ("new", "old") for m in ("margin", "total", "both", "moved")]
    out = frames[0].select("game_id", "season", "week", "result", "total", "spread_line", "total_line")
    for c in cols:
        out = out.with_columns(pl.Series(c, np.mean([f[c].to_numpy() for f in frames], axis=0)))
    for v in ("new", "old"):
        for part, col in (("fair", "result"), ("total", "total")):
            for arm in ("off", "on"):
                err = np.mean([np.abs(f[col].to_numpy() - f[f"{v}_{part}_{arm}"].to_numpy()) for f in frames], axis=0)
                out = out.with_columns(pl.Series(f"{v}_{'margin' if part == 'fair' else 'total'}_err_{arm}", err))
    return out, per_seed


def boot(d: np.ndarray, cl: np.ndarray, seed: int = 7) -> dict:
    """Week-clustered bootstrap of the mean difference (negative = the layer helps)."""
    d, cl = np.asarray(d, float), np.asarray(cl)
    ids, inv = np.unique(cl, return_inverse=True)
    s, n = np.bincount(inv, d), np.bincount(inv).astype(float)
    pick = np.random.default_rng(seed).integers(0, len(ids), (B, len(ids)))
    m = s[pick].sum(1) / n[pick].sum(1)
    below, above = float((m < 0).mean()), float((m > 0).mean())
    return {"n": len(d), "weeks": len(ids), "diff": float(d.mean()), "chance_helps": below + float((m == 0).mean()) / 2,
            "lo95": float(np.quantile(m, 0.025)), "hi95": float(np.quantile(m, 0.975)), "p_two_sided": min(1.0, 2 * min(below, above) + 1 / B)}


def ll(p, y):
    p = np.clip(p, 0.02, 0.98)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def prop_diffs(files) -> tuple[pl.DataFrame, list[dict]]:
    by_seed = {}
    for f in files:
        by_seed.setdefault(f.stem.rsplit("_", 1)[1], []).append(pl.read_parquet(f))
    frames, per_seed = [], []
    for seed, parts in sorted(by_seed.items()):
        x = pl.concat(parts).filter(pl.col("p_off").is_not_nan() & pl.col("p_on").is_not_nan())
        y = x["over"].to_numpy().astype(float)
        x = x.with_columns(pl.Series("ll_off", ll(x["p_off"].to_numpy(), y)), pl.Series("ll_on", ll(x["p_on"].to_numpy(), y)),
                           pl.Series("moved", np.abs(x["p_on"].to_numpy() - x["p_off"].to_numpy())))
        x = x.sort("season", "week", "player_id", "market", "line")
        frames.append(x)
        per_seed.append({"seed": seed, "diff": float((x["ll_on"] - x["ll_off"]).mean())})
    assert all(f.height == frames[0].height for f in frames)
    out = frames[0].select([c for c in ("player_id", "season", "week", "market", "line", "over") if c in frames[0].columns])
    for c in ("ll_off", "ll_on", "moved"):
        out = out.with_columns(pl.Series(c, np.mean([f[c].to_numpy() for f in frames], axis=0)))
    return out.with_columns((pl.col("ll_on") - pl.col("ll_off")).alias("diff")), per_seed


def power(cache):
    g, per_seed = game_diffs(seeds_of(cache, "shells_games_202[23]_*.parquet"))
    res = {"games": g.height, "per_seed": per_seed}
    for c in ("new_both", "new_margin", "new_total"):
        sd = float(g[c].std())
        res[c] = {"diff_2022_23": float(g[c].mean()), "per_game_sd": sd, "smallest_found_80pct_on_512_games": 2.80 * sd / 512 ** 0.5}
    res["mean_points_the_margin_moves"] = float(g["new_moved"].mean())
    print(json.dumps(res, indent=1))


def test(cache):
    g, per_seed = game_diffs(seeds_of(cache, "shells_games_202[45]_*.parquet"))
    cl = (g["season"] * 100 + g["week"]).to_numpy()
    res = {"A": boot(g["new_both"], cl), "A_per_seed": per_seed, "A_moved_points": float(g["new_moved"].mean())}
    res["games_secondary"] = {c: boot(g[c], cl) for c in ("new_margin", "new_total", "old_margin", "old_total", "old_both")}
    res["games_by_season"] = {str(s): boot(x["new_both"], (x["season"] * 100 + x["week"]).to_numpy())
                              for (s,), x in g.group_by("season", maintain_order=True)}
    res["mean_abs_error"] = {c: float(g[c].mean()) for c in g.columns if "_err_" in c}
    res["close_mean_abs_error"] = {"margin": float((g["result"] - g["spread_line"]).abs().mean()), "total": float((g["total"] - g["total_line"]).abs().mean())}
    p, p_seed = prop_diffs(seeds_of(cache, "shells_props_202[45]_*.parquet"))
    cl = (p["season"] * 100 + p["week"]).to_numpy()
    res["B"] = boot(p["diff"], cl) | {"log_loss_with": float(p["ll_on"].mean()), "log_loss_without": float(p["ll_off"].mean()),
                                     "mean_probability_moved": float(p["moved"].mean())}
    res["B_per_seed"] = p_seed
    res["B_by_market"] = {m: boot(x["diff"], (x["season"] * 100 + x["week"]).to_numpy()) for (m,), x in p.sort("market").group_by("market", maintain_order=True)}
    res["B_by_season"] = {str(s): boot(x["diff"], (x["season"] * 100 + x["week"]).to_numpy()) for (s,), x in p.group_by("season", maintain_order=True)}
    order = sorted(("A", "B"), key=lambda k: res[k]["p_two_sided"])          # Holm over the two
    res[order[0]]["p_holm"] = min(1.0, 2 * res[order[0]]["p_two_sided"])
    res[order[1]]["p_holm"] = min(1.0, max(res[order[0]]["p_holm"], res[order[1]]["p_two_sided"]))
    (BT / "gamesim_shells.json").write_text(json.dumps(res, indent=1))
    g.write_parquet(BT / "gamesim_shells_games.parquet")
    p.write_parquet(BT / "gamesim_shells_props.parquet")
    print(json.dumps(res, indent=1))


def stability(t: pl.DataFrame) -> dict:
    """Correlation across the 32 defenses between weeks 1-8 and weeks 9-16, for each type and for man."""
    a, b = (t.filter(pl.col("window") == w).sort("team") for w in ("w1-8", "w9-16"))
    assert a["team"].to_list() == b["team"].to_list()
    out = {c: float(np.corrcoef(a[c], b[c])[0, 1]) for c in SH.TABLE_COLS}
    man = lambda x: (x["cov0"] + x["cov1"] + x["cov2man"]).to_numpy()  # noqa: E731
    out["man"] = float(np.corrcoef(man(a), man(b))[0, 1])
    out["mean_gap_points"] = float(np.mean([np.abs(a[c].to_numpy() - b[c].to_numpy()).mean() for c in SH.TABLE_COLS]))
    return out


def table(cache, cache26):
    g, per_seed = game_diffs(seeds_of(cache26, "shells_table_games_*.parquet"))
    cl = (g["season"] * 100 + g["week"]).to_numpy()
    res = {"games": {c: boot(g[c], cl) for c in ("new_both", "new_margin", "new_total", "old_both")}, "per_seed": per_seed,
           "moved_points": float(g["new_moved"].mean())}
    p, p_seed = prop_diffs(seeds_of(cache26, "shells_table_props_*.parquet"))
    res["props"] = boot(p["diff"], p["week"].to_numpy()) | {"log_loss_with": float(p["ll_on"].mean()), "log_loss_without": float(p["ll_off"].mean())}
    res["props_per_seed"] = p_seed
    res["mix_holds"] = stability(pl.read_csv(config.ROOT / "data" / "external" / "shells_fantasypoints_2026.csv"))
    (BT / "gamesim_shells_table.json").write_text(json.dumps(res, indent=1))
    g.write_parquet(BT / "gamesim_shells_table_games.parquet")
    p.write_parquet(BT / "gamesim_shells_table_props.parquet")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    step = sys.argv[2]
    {"power": power, "test": test}[step](sys.argv[1]) if step != "table" else table(sys.argv[1], sys.argv[3])

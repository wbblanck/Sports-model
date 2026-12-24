"""Which side of DraftKings' line each model picks, with and without the target depth and red-zone columns
(docs/props_newinputs_preregistration.md, amendment 1). No price is read.

  python scripts/newinputs_sides.py [--models TabFM ...]      table from the saved chances in data/cache/newinputs_sides/"""
from __future__ import annotations

import glob
import os
os.environ.setdefault("ENGINE_B_VERSION", "B-1.2")
import sys

import numpy as np
import polars as pl

import edge_frame as EF
from nflbet.config import ROOT

OFFERS = ROOT / "data" / "cache" / "tabfm_price" / "offers_old.parquet"
CHANCES = ROOT / "data" / "cache" / "newinputs_sides"          # model, arm, market, player_id, game_id, p (chance of over)
KEY = ["game_id", "player_id", "market"]


def lines() -> pl.DataFrame:
    """DraftKings' line and the result, one row per player-game and market of 2024-2025."""
    d = (pl.read_parquet(OFFERS).filter(pl.col("season").is_in([2024, 2025]), pl.col("dk_line").is_not_null())
         .select("season", "week", *KEY, pl.col("dk_line").alias("line")).unique())
    assert not d.select("season", *KEY).is_duplicated().any(), "two DraftKings lines for one prop"
    y = EF.stats([2024, 2025])
    out = []
    for m, g in d.group_by(["market"]):
        cols = EF.COLS[m[0]]
        j = g.join(y.select("player_id", "game_id", sum(pl.col(c).fill_null(0) for c in cols).alias("y")),
                   on=["player_id", "game_id"], how="inner")
        out.append(j)
    return pl.concat(out).filter(pl.col("y") != pl.col("line")).with_columns((pl.col("y") > pl.col("line")).alias("over"))


def chances_from_cdf(cdf: np.ndarray, line: np.ndarray) -> np.ndarray:
    at = np.clip(np.floor(line).astype(int), 0, cdf.shape[1] - 1)
    return np.clip(1 - cdf[np.arange(len(at)), at], 0.0, 1.0)


def tabfm() -> None:
    import props_tabfm as P
    arms = {m: v["arm"] for m, v in P.frozen()["markets"].items()}
    want = lines()
    for arm, folder in (("without", P.ROOT / "data" / "cache" / "tabfm"), ("with", P.ROOT / "data" / "cache" / "tabfm_nx")):
        P.CACHE = folder
        for m in want["market"].unique().sort().to_list():
            r = P.rows("confirm", m)
            keys = pl.DataFrame({"game_id": r["game"], "player_id": r["player"]}).with_row_index("_i")
            j = want.filter(pl.col("market") == m).join(keys, on=["game_id", "player_id"], how="inner")
            cdf = P.arm_cdfs("confirm", m, [arms[m]])[arms[m]][j["_i"].to_numpy()]
            save("TabFM", arm, m, j, chances_from_cdf(cdf, j["line"].to_numpy()))


def save(model: str, arm: str, market: str, keys: pl.DataFrame, p: np.ndarray) -> None:
    CHANCES.mkdir(parents=True, exist_ok=True)
    assert len(p) == keys.height and np.isfinite(p).all(), (model, arm, market)
    keys.select("player_id", "game_id").with_columns(pl.lit(model).alias("model"), pl.lit(arm).alias("arm"),
        pl.lit(market).alias("market"), pl.Series("p", p)).write_parquet(CHANCES / f"{model.replace(' ', '_')}__{arm}__{market}.parquet")


def compare(d: pl.DataFrame) -> dict:
    """d: season, week, over, p_without, p_with."""
    a = (d["p_without"].to_numpy() > 0.5) == d["over"].to_numpy()
    b = (d["p_with"].to_numpy() > 0.5) == d["over"].to_numpy()
    week = d["season"].to_numpy() * 100 + d["week"].to_numpy()
    ids, inv = np.unique(week, return_inverse=True)
    diff, n = np.bincount(inv, weights=b.astype(float) - a), np.bincount(inv).astype(float)
    pick = np.random.default_rng(0).integers(0, len(ids), size=(20_000, len(ids)))
    draws = 100 * diff[pick].sum(1) / n[pick].sum(1)
    flip = (d["p_without"].to_numpy() > 0.5) != (d["p_with"].to_numpy() > 0.5)
    return {"picks": d.height, "without": 100 * a.mean(), "with": 100 * b.mean(), "change": 100 * (b.mean() - a.mean()),
            "chance_helps": float((draws > 0).mean()), "lo": float(np.quantile(draws, 0.025)), "hi": float(np.quantile(draws, 0.975)),
            "under": 100 * float((~d["over"].to_numpy()).mean()), "flipped": int(flip.sum()),
            "flipped_right": 100 * float(b[flip].mean()) if flip.any() else float("nan")}


def table() -> dict:
    want = lines()
    d = pl.concat([pl.read_parquet(f) for f in sorted(glob.glob(f"{CHANCES}/*.parquet"))], how="vertical_relaxed")
    out = {}
    for (model,), g in d.group_by(["model"], maintain_order=True):
        w = g.filter(pl.col("arm") == "without").select(*KEY, pl.col("p").alias("p_without"))
        x = g.filter(pl.col("arm") == "with").select(*KEY, pl.col("p").alias("p_with"))
        j = want.join(w, on=KEY, how="inner").join(x, on=KEY, how="inner").sort(KEY)
        assert j.height == w.height == x.height, (model, j.height, w.height, x.height)
        out[model] = {"all": compare(j), "markets": {m: compare(h) for (m,), h in j.group_by(["market"], maintain_order=True)}}
    return out


if __name__ == "__main__":
    if "TabFM" in sys.argv:
        tabfm()
    res = table()
    for model, v in sorted(res.items(), key=lambda kv: -kv[1]["all"]["change"]):
        a = v["all"]
        print(f"{model:16s} picks {a['picks']:6d}  without {a['without']:.2f}%  with {a['with']:.2f}%  change {a['change']:+.2f}  "
              f"helps {100 * a['chance_helps']:.0f}%  [{a['lo']:+.2f}, {a['hi']:+.2f}]  always-under {a['under']:.2f}%  "
              f"flipped {a['flipped']} ({a['flipped_right']:.1f}% right)")
    if len(res) == 1:
        for m, a in sorted(next(iter(res.values()))["markets"].items()):
            print(f"   {m:14s} {a['picks']:5d}  {a['without']:.2f}% -> {a['with']:.2f}%  ({a['change']:+.2f})")

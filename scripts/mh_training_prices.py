"""Rules F1 and F2 with the retrained Market Hawk models (docs/mh_training.md, "Price look"). Good price AND the average of the 46 quick models
likes the side. Descriptive: every season, price and rule here has been read before.

    python scripts/mh_training_prices.py <folder with offers_*.parquet and chances_*.parquet of the edge audit>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

import allmodels_lib as AM
import edge_run as R
import mh_training as T
import mh_training_eval as V
from nflbet.engine import scoring as S

LINE = ["market", "game_id", "player_id", "line"]
CLIP, LEAST, AVERAGE = 0.001, 30, "average of every model"


def over(market: str, w: dict, mean: np.ndarray, line: np.ndarray) -> np.ndarray:
    """Chance of going over each row's half-point line."""
    if market in AM.COUNT_KMAX:
        cdf = S.nb_cdf(np.maximum(mean, 1e-3), w["size"], AM.COUNT_KMAX[market])
        return 1 - cdf[np.arange(len(mean)), np.clip(np.floor(line).astype(int), 0, cdf.shape[1] - 1)]
    x = mean[:, None] + w["q"][np.searchsorted(w["edges"], mean, side="right")]
    return (x > line[:, None]).mean(1)


def retrained(lines: pl.DataFrame, new: bool = True) -> pl.DataFrame:
    """The 35 models' chances on the lines asked about. new=False: the first port's, which must equal the audit's."""
    set_, out = json.loads(T.SETTINGS.read_text()), []
    for m in lines["market"].unique().sort():
        d = V.new_forecasts(m, 2026).with_row_index("i")
        y, season = d["outcome"].to_numpy(), d["season"].to_numpy()
        old = None if new else V.old_forecasts(m, d)
        q = lines.filter(pl.col("market") == m).join(d.select("game_id", "player_id", "i", "season"), on=["game_id", "player_id"], how="inner")
        for n in V.MODELS:
            f = d[n].to_numpy() if new else old[n]
            for s in q["season"].unique():
                past, x = season < s, q.filter(pl.col("season") == s)
                g = f
                if new and set_[m].get("level", {}).get("chosen") == "level":
                    a, b = T.straighten(f[past], y[past])
                    g = np.maximum(a + b * f, 1e-3)
                w = AM.fit_wrapper(m, g[past], y[past])
                out.append(x.select(LINE).with_columns(pl.lit(n).alias("model"), pl.Series("p", over(m, w, g[x["i"].to_numpy()], x["line"].to_numpy()))))
        print(m, q.height, flush=True)
    return pl.concat(out)


def average(c: pl.DataFrame) -> pl.DataFrame:
    p = pl.col("p").clip(CLIP, 1 - CLIP)
    g = c.group_by(LINE).agg(pl.len(), (p / (1 - p)).log().mean().alias("z")).filter(pl.col("len") >= LEAST)
    return g.select(*LINE, (1 / (1 + (-pl.col("z")).exp())).alias("p"))


def main() -> None:
    src, record = Path(sys.argv[1]), {}
    from edge_frame import MARKETS, stats, value
    pw = stats([2024, 2025, 2026])
    truth = pl.concat([value(pw, m).with_columns(pl.lit(m).alias("market")) for m in MARKETS])
    for era, seasons in (("old", (2024, 2025)), ("2026", (2026,))):
        o = pl.read_parquet(src / f"offers_{era}.parquet").filter("bettable", pl.col("n_ind") >= 1, pl.col("season").is_in(seasons))
        c = pl.read_parquet(src / f"chances_{era}.parquet")
        rest = c.filter(~pl.col("model").is_in(V.MODELS), ~pl.col("model").str.starts_with("average"))
        lines = o.select(LINE).unique()
        rest = rest.join(lines, on=LINE, how="semi")
        saved = c.filter(pl.col("model") == AVERAGE).select(*LINE, "p")
        again = average(pl.concat([rest.select(*LINE, "model", "p"), c.filter(pl.col("model").is_in(V.MODELS)).join(lines, on=LINE, how="semi").select(*LINE, "model", "p")]))
        gap = again.join(saved, on=LINE, suffix="_s")
        print(era, "average rebuilt from the audit's chances, largest difference", (gap["p"] - gap["p_s"]).abs().max(), "lines", gap.height)
        new = average(pl.concat([rest.select(*LINE, "model", "p"), retrained(lines).select(*LINE, "model", "p")]))
        r = {}
        for lab, a in (("first port", saved), ("retrained", new)):
            d = o.join(a, on=LINE, how="left", maintain_order="left").with_columns(pl.when(pl.col("side") == "under").then(1 - pl.col("p")).otherwise(pl.col("p")).alias("p"))
            d = d.filter(pl.col("p").is_not_null()).with_row_index("row")
            for rule, keep in (("F1", pl.col("n_ind") >= 2), ("F2", pl.col("side") == "under")):
                b = R.C.settle(R.C.pick(d.filter(keep), "BOTH", edge="edge"), truth)
                r[rule, lab] = b.filter(pl.col("result") != "void")
            u = d.unique([*LINE, "side"], keep="first", maintain_order=True).filter(pl.col("side") == "over")
            r["lines", lab] = R.C.settle(u, truth).filter(pl.col("result") != "void")
        record[era] = show(r)
    (T.ROOT / "data" / "backtests" / "mh_training_prices.json").write_text(json.dumps(record, indent=1) + "\n")


def show(r: dict) -> dict:
    out, rng = {}, np.random.default_rng(0)
    for rule in ("F1", "F2"):
        a, b = r[rule, "first port"], r[rule, "retrained"]
        wk = sorted(set(a.select(pl.col("season") * 100 + pl.col("week")).to_series()) | set(b.select(pl.col("season") * 100 + pl.col("week")).to_series()))
        S_ = np.array([[[x.filter(pl.col("season") * 100 + pl.col("week") == w).select(pl.len()).item(), x.filter(pl.col("season") * 100 + pl.col("week") == w)["profit"].sum()] for w in wk] for x in (a, b)], float)
        W = rng.multinomial(len(wk), np.full(len(wk), 1 / len(wk)), 20_000)
        roi = lambda k, w: 100 * (S_[k, :, 1] @ w.T) / np.maximum(S_[k, :, 0] @ w.T, 1)
        one, d = np.ones((1, len(wk))), roi(1, W) - roi(0, W)
        same = a.join(b, on=["game_id", "player_id", "market", "side", "line"], how="semi").height
        out[rule] = {"weeks": len(wk), **{lab: {"bets": x.height, "roi_pct": round(float(roi(k, one)[0]), 2), "range": [round(float(np.quantile(roi(k, W), q)), 1) for q in (0.025, 0.975)],
                                                "overs": x.filter(pl.col("side") == "over").height} for k, (lab, x) in enumerate((("first port", a), ("retrained", b)))},
                     "bets in both": same, "difference": round(float((roi(1, one) - roi(0, one))[0]), 2), "difference_range": [round(float(np.quantile(d, q)), 1) for q in (0.025, 0.975)], "chance_better": round(float((d > 0).mean()), 3)}
        print(rule, json.dumps(out[rule]), flush=True)
    a, b = r["lines", "first port"], r["lines", "retrained"]
    j = a.join(b.select(*LINE, pl.col("p").alias("p_new")), on=LINE, how="inner")
    hit = (j["profit"] > 0).to_numpy().astype(float)
    ll = lambda p: float(-(hit * np.log(np.clip(p, .01, .99)) + (1 - hit) * np.log(np.clip(1 - p, .01, .99))).mean())
    out["lines"] = {"n": j.height, "went over": round(hit.mean(), 4), **{k: {"mean chance": round(float(j[c].mean()), 4), "log loss": round(ll(j[c].to_numpy()), 5)} for k, c in (("first port", "p"), ("retrained", "p_new"), ("other books", "fair_proportional"))}}
    print(json.dumps(out["lines"]), flush=True)
    return out


if __name__ == "__main__":
    main()

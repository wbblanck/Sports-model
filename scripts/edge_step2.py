"""Step 2 of the edge audit (docs/edge_audit/methodology_v1.md, section 6): every row that is Promising on past props is read once on 2026 weeks 5-15
with the same rule and model, Holm across the rows taken forward (all of them, whatever their number of bets there; a row with no p-value there counts as p = 1).

    python scripts/edge_step2.py v2        -> data/backtests/edge_audit/v2_step2.csv"""
from __future__ import annotations

import sys

import polars as pl

import edge_run as ER
from nflbet.audit import core as C


def main() -> None:
    v, out = sys.argv[1], []
    for a, b in (("old", "2026"), ("old+x", "2026+x")):
        x, y = (pl.read_csv(ER.OUT / f"{v}_{u}_results.csv", infer_schema_length=None).filter(pl.col("group") == "BOTH") for u in (a, b))
        x = x.filter(pl.col("label") == "Promising").select("strategy", "model", pl.col("bets").alias("past_bets"), pl.col("roi").alias("past_roi"), pl.col("p").alias("past_p"))
        y = y.select("strategy", "model", "bets", "weeks", "wins", "roi", "lo", "hi", "p", "label")
        out.append(x.join(y, on=["strategy", "model"], how="left", maintain_order="left").with_columns(pl.lit(a).alias("found_in"), pl.lit(b).alias("read_in")))
    d = pl.concat(out)
    h = C.holm({i: 1.0 if p is None or p != p else p for i, p in enumerate(d["p"])})
    d = d.with_columns(pl.Series("p_holm", [h.get(i) for i in range(d.height)], dtype=pl.Float64))
    d.write_csv(ER.OUT / f"{v}_step2.csv", float_precision=6)
    for f, g in d.group_by("found_in", maintain_order=True):
        print(f[0], "rows", g.height, "| ahead in 2026:", g.filter(pl.col("roi") > 0).height, "| median return past", round(g["past_roi"].median(), 4), "-> 2026", round(g["roi"].median(), 4),
              "| Promising again:", g.filter(pl.col("label") == "Promising").height, "| smallest Holm p", g["p_holm"].min())


if __name__ == "__main__":
    main()

"""One multiple-test correction over every universe of the edge audit together (docs/edge_audit/amendments.md, version 3).

    python scripts/edge_all.py v3 [v3p2]         -> data/backtests/edge_audit/<last version>_all_universes.csv

edge_run.py corrects each universe on its own. This takes every BOTH row with enough bets from all of them (props 2023-25 and 2026, the early prices, spreads
and totals, and each one's better-number version) and applies Holm and the false discovery rate over the whole list, once for the judged seasons and once for all."""
from __future__ import annotations

import sys

import polars as pl

import edge_run as ER
from nflbet.audit import core as C

NAMES = ("old", "old+x", "2026", "2026+x", "2026_early", "games", "games+x")


def main() -> None:
    v = sys.argv[-1]                             # part 2's corrections files already hold part 1's rows
    d = pl.concat([pl.read_csv(ER.OUT / f"{v}_{u}_corrections.csv", infer_schema_length=None).with_columns(pl.lit(u).alias("universe")) for u in NAMES], how="diagonal_relaxed")
    out = []
    for kind in ("judged", "all"):
        x = d.filter(pl.col("seasons") == kind)
        p = dict(enumerate(x["p"]))
        h, q = C.holm(p), C.bh(p)
        x = x.with_columns(pl.Series("p_holm_everything", [h[i] for i in range(x.height)]), pl.Series("p_fdr_everything", [q[i] for i in range(x.height)]))
        out.append(x)
        print(kind, "tests", x.height, "| smallest", x.sort("p").select("universe", "strategy", "model", "p", "p_holm_everything", "p_fdr_everything").head(5).rows())
    pl.concat(out).sort("seasons", "p").write_csv(ER.OUT / f"{v}_all_universes.csv", float_precision=6)


if __name__ == "__main__":
    main()

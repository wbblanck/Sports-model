"""T1 and TO on the two stats their own old rules covered, passing and rushing attempts (docs/edge_audit/amendments.md, "After the third review").

    python scripts/edge_own_stats.py v3bp2       -> data/backtests/edge_audit/v3bp2_own_stats.csv

The locked run read both rules on all 11 stats. Same bets, prices, chances and grading here; only the other nine stats are left out."""
from __future__ import annotations

import sys

import polars as pl

import edge_run as ER
from nflbet.audit import core as C

RULES, STATS, MODEL = {"S39": "T1: the model sees 3%+", "S41": "TO: outlier price and the model sees 3%+"}, ["pass_att", "rush_att"], "T-props-1"


def main() -> None:
    v, out = sys.argv[1], []
    lock = ER.check(v)
    for name in ("old", "2026"):
        u = ER.Universe(name, v.endswith("p2"))
        y = u.results()
        for s, n, g, picked in ER.bets(u):
            if g == "BOTH" and n == MODEL and s in RULES.values():
                full = ER.finish(u, picked, y)
                for kind, d in (("own", full.filter(pl.col("market").is_in(STATS))), ("all 11", full)):
                    b = d.filter(pl.col("season") >= 2024)
                    r = C.summary(b.with_columns(pl.col("edge_used").alias("edge"), pl.col("books_used").alias("n_ind")))
                    out.append({"id": next(k for k, x in RULES.items() if x == s), "universe": name, "stats": kind, "strategy": s, "model": n, **r, "label": C.label(b), **{"all_" + k: x for k, x in C.summary(d).items() if k in ("bets", "roi", "lo", "hi")}, "all_label": C.label(d), "lock_sha256": lock})
    d = pl.DataFrame(out, infer_schema_length=None).sort("id", "universe", "stats")
    d.write_csv(ER.OUT / f"{v}_own_stats.csv", float_precision=6)
    print(d.select("id", "universe", "stats", "bets", "wins", "roi", "lo", "hi", "label").rows())


if __name__ == "__main__":
    main()

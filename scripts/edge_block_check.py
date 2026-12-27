"""A labeled check beside the edge audit's locked results, never a replacement (docs/edge_audit/wrong_price_blocks.md): did any book's saved prices, for a whole week of one stat, belong to something else?

    python scripts/edge_block_check.py scan    every two books in every week and stat, on the audit's own prices after its screen; no result is read
    python scripts/edge_block_check.py rerun   the locked programs again without the blocks found, into data/cache/edge_audit_blocks (nothing locked is touched)
    python scripts/edge_block_check.py compare which of the audit's rows change, and by how much
"""
from __future__ import annotations

import shutil
import sys

import polars as pl

from nflbet.audit import core as C
from nflbet.config import ROOT

AUDIT, HERE, LOCKED = ROOT / "data/cache/edge_audit", ROOT / "data/cache/edge_audit_blocks", ROOT / "data/backtests/edge_audit"
K = ["season", "week", "game_id", "player_id", "market"]
LEAST, NEAR = 10, 0.6                                             # players both books priced; share of them that must agree
BLOCKS = [("DraftKings", 2023, "rush_rec_yds", range(6, 11))]     # what `scan` found
RUNS = [(v, u) for v in ("v3", "v3bp2") for u in ("old", "old+x", "old_wide", "2026", "2026+x", "2026_wide", "2026_early") if (v, u) not in (("v3bp2", "old_wide"), ("v3bp2", "2026_wide"))]


def agreement(q: pl.DataFrame) -> tuple[pl.DataFrame, pl.DataFrame]:
    """For each two books, week and stat: the share of players whose main lines (the one priced nearest even) are within 25% or 1 of each other, and the share
    of shared lines whose no-vig chances are within 10 points."""
    a, b = 1 / pl.col("over"), 1 / pl.col("under")
    q = q.with_columns((a / (a + b)).alias("f")).sort("t", nulls_last=False).unique([*K, "venue", "line"], keep="last", maintain_order=True)
    m = q.with_columns((pl.col("f") - 0.5).abs().alias("d")).sort(*K, "venue", "d", "line").unique([*K, "venue"], keep="first", maintain_order=True)
    j = m.join(m.select(*K, pl.col("venue").alias("other"), pl.col("line").alias("l2")), on=K).filter(pl.col("venue") < pl.col("other"))
    gap = (pl.col("line") - pl.col("l2")).abs()
    by = ["season", "week", "market", "venue", "other"]
    lines = j.group_by(by).agg(pl.len().alias("players"), ((gap <= 0.25 * pl.max_horizontal("line", "l2")) | (gap <= 1)).mean().alias("near")).filter(pl.col("players") >= LEAST)
    z = q.join(q.select(*K, "line", pl.col("venue").alias("other"), pl.col("f").alias("f2")), on=[*K, "line"]).filter(pl.col("venue") < pl.col("other"))
    chance = z.group_by(by).agg(pl.len().alias("players"), ((pl.col("f") - pl.col("f2")).abs() <= 0.10).mean().alias("near")).filter(pl.col("players") >= LEAST)
    return lines.sort("near", *by), chance.sort("near", *by)


def scan() -> None:
    q = C.screen(pl.read_parquet(AUDIT / "quotes.parquet").filter(pl.col("market") != "tds"))
    with pl.Config(tbl_rows=30):
        for what, d in zip(("lines", "chances at the same line"), agreement(q)):
            print(f"{what}: {d.height} comparisons, {d.filter(pl.col('near') < NEAR).height} below {NEAR}; lowest ones:")
            print(d.head(14))


def without_blocks(q: pl.DataFrame) -> pl.DataFrame:
    for book, season, market, weeks in BLOCKS:
        q = q.filter(~((pl.col("venue") == book) & (pl.col("season") == season) & (pl.col("market") == market) & pl.col("week").is_in(list(weeks))))
    return q


def rerun() -> None:
    import edge_frame as EF
    import edge_run as ER
    import edge_wide as EW
    (HERE / "bets").mkdir(parents=True, exist_ok=True)
    for f in AUDIT.iterdir():
        if f.name not in ("bets", "quotes.parquet", "offers_old.parquet", "offers_old_wide.parquet") and not (HERE / f.name).exists():
            (HERE / f.name).symlink_to(f)
    q = pl.read_parquet(AUDIT / "quotes.parquet")
    q2 = without_blocks(q)
    print("quotes left out:", q.height - q2.height)
    q2.write_parquet(HERE / "quotes.parquet")
    EF.CACHE, sys.argv = HERE, ["edge_frame.py", "old"]
    EF.main()
    # only the props of the blocks take the rebuilt offers, so nothing else can move
    hit = pl.any_horizontal([(pl.col("season") == s) & (pl.col("market") == m) & pl.col("week").is_in(list(w)) for _, s, m, w in BLOCKS])
    for f in ("offers_old.parquet", "offers_old_wide.parquet"):
        old, new = pl.read_parquet(AUDIT / f), pl.read_parquet(HERE / f)
        d = pl.concat([old.filter(~hit), new.filter(hit).select(old.columns)]).sort(*K, "line", "venue", "side")
        d = old.select(*K, "line", "venue", "side").with_row_index("_i").join(d, on=[*K, "line", "venue", "side"], how="right").sort("_i").drop("_i").select(old.columns)
        d.write_parquet(HERE / f)
        print(f, old.height, "->", d.height, "| in the blocks:", old.filter(hit).height, "->", new.filter(hit).height)
    ER.bets = EW.bets                                              # as edge_wide.py runs the alternate lines
    ER.CACHE, ER.OUT, ER.check = HERE, HERE / "results", lambda v: "check, not a locked run"
    for v, u in RUNS:
        if not (ER.OUT / f"{v}_{u}_summary.json").exists():
            if v == "v3bp2":                                       # part 1's series under the name part 2 reads (docs/edge_audit/amendments.md)
                for f in (HERE / "bets").glob(f"v3_{u}_*_series.npz"):
                    shutil.copy(f, f.with_name(f.name.replace("v3_", "v3b_", 1)))
            ER.run(v, u)


def compare() -> None:
    key, rows = ["strategy", "model", "group"], []
    heads = {(h["strategy"], h["model"], h["universe"]) for h in __import__("edge_run").headlines()}
    for v, u in RUNS:
        a, b = (pl.read_csv(d / f"{v}_{u}_results.csv", infer_schema_length=None) for d in (LOCKED, HERE / "results"))
        j = a.join(b, on=key, suffix="_new", how="full", coalesce=True)
        for kind in ("", "all_"):
            moved = j.filter(pl.col(kind + "bets").fill_null(-1).ne(pl.col(kind + "bets_new").fill_null(-1)) | ((pl.col(kind + "units") - pl.col(kind + "units_new")).abs() > 1e-6))
            big = moved.filter(pl.col("group") == "BOTH", pl.col(kind + "bets") >= C.MIN_BETS).with_columns((pl.col(kind + "roi_new") - pl.col(kind + "roi")).alias("d"))
            label = j.filter(pl.col(kind + "label").fill_null("") != pl.col(kind + "label_new").fill_null(""))
            rows.append({"run": f"{v} {u}", "seasons": "judged" if not kind else "all", "rows": j.height, "rows_that_move": moved.height, "of_them_blended_with_market": moved.filter(pl.col("model").str.contains("weighted on earlier")).height,
                         "largest_return_change_100_bets": None if not big.height else float(big["d"].abs().max()), "median_change": None if not big.height else float(big["d"].abs().median()),
                         "labels_that_change": label.height, "headline_rows_that_move": sum((r[0], r[1], u) in heads for r in moved.filter(pl.col("group") == "BOTH").select("strategy", "model").rows())})
            for r in label.iter_rows(named=True):
                print("  label", v, u, rows[-1]["seasons"], r["strategy"], "|", r["model"], "|", r["group"], ":", r[kind + "label"], "->", r[kind + "label_new"], f"({r[kind + 'bets']} bets {r[kind + 'roi']}, {r[kind + 'bets_new']} bets {r[kind + 'roi_new']})")
    d = pl.DataFrame(rows, infer_schema_length=None)
    d.write_csv(LOCKED / "blocks_check.csv", float_precision=6)
    with pl.Config(tbl_rows=60, tbl_cols=20, fmt_str_lengths=30):
        print(d)


if __name__ == "__main__":
    {"scan": scan, "rerun": rerun, "compare": compare}[sys.argv[1]]()

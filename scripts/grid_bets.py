"""The bets behind each square of the "Every model, every prop" chart, for the weeks the edge audit scored (2024-2025 and 2026 weeks 5 to 15).

    PYTHONPATH=src:scripts python scripts/grid_bets.py AUDIT_DIR TABFM_DIR TD_DIR

AUDIT_DIR holds the audit's saved offers_old, offers_2026 and chances_{old,2026}{,_part2} parquet files, TABFM_DIR holds TabFM's chances_{old,2026}_part2.parquet.
TD_DIR holds the anytime touchdown test's offers, chances and tabfm parquet files, checked against its committed lock.
None is in the repo: they carry collected prices. The output carries none. It is the audit's own rules run again (scripts/edge_run.py and
scripts/edge_td_test.py), so nothing is chosen here. Weeks after 15 come from scripts/grid_week.py. Writes data/backtests/model_bets/<view>_bets.parquet (one row a bet) and <view>_models.parquet (one row a
model and view of the chart, the bets it made as one bit each), and 2026_totals.parquet (each square's sums,
so the page can add the weeks since into one season with the audit's own range).
"""
import json
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
import polars as pl

import edge_run as ER
import edge_td_test as TD
import grid_week as G
from nflbet.audit import core as C

ROOT = Path(__file__).resolve().parents[1]
BT, OUT = ROOT / "data/backtests", ROOT / "data/backtests/model_bets"
VIEWS = {"2025": ("old", [2023, 2024, 2025]), "2026": ("2026", [2026])}          # the chart's key -> (audit universe, seasons of results to read)


def weights(name: str) -> dict:
    return {(m, int(s)): np.array([a, c]) for m, s, a, c in pl.read_csv(BT / name).iter_rows()}


def results(seasons: list[int]) -> pl.DataFrame:
    import nflreadpy as nr
    from nflbet.engine.data import player_week as PW
    PW.POSITIONS = ("QB", "RB", "WR", "TE", "FB", "HB")
    st, sn, players = nr.load_player_stats(seasons), nr.load_snap_counts(seasons), nr.load_players()
    pw = PW.build(G.FR.as_played(st, sn, players), sn, players)[0]
    td = pw.select("player_id", "game_id", pl.lit("tds").alias("market"), pl.sum_horizontal([pl.col(c).fill_null(0) for c in TD.TD_COLUMNS]).cast(pl.Float64).alias("y"))
    return pl.concat([*(G.FR.value(pw, m).with_columns(pl.lit(m).alias("market")) for m in G.FR.MARKETS), td], how="diagonal_relaxed")


def audit_bets(u: str, audit: Path, tabfm: Path, y: pl.DataFrame, tmp: Path) -> pl.DataFrame:
    """One row a model, view of the chart and bet made."""
    tab = tmp / u
    tab.mkdir()
    for f in (f"offers_{u}.parquet", f"chances_{u}.parquet"):
        shutil.copy(audit / f, tab / f)
    shutil.copy(tabfm / f"chances_{u}_part2.parquet", tab)
    runs = ((audit, False, weights(f"edge_audit/v3_{u}_weights.csv"), None), (audit, True, weights(f"edge_audit/v3bp2_{u}_weights.csv"), None),
            (tab, True, weights(f"props_tabfm_price/tabfmp2_{u}_weights.csv"), "TabFM"))
    rows = []
    for where, part2, w, only in runs:
        ER.CACHE = where
        uni = ER.Universe(u, part2)
        for version in ("own", "mixed"):
            if version == "mixed":
                uni.names = ER.blend(uni, w)
            for _, n, g, b in ER.bets(uni, ("All props",)):
                model = n.removesuffix(ER.BLEND)
                if g not in G.GROUPS or n == "-" or (only and model != only):
                    continue
                first, last = ER.JUDGED.get(u, (2000, 2100))
                d = C.settle(b, y).filter(pl.col("result") != "void", pl.col("season").is_between(first, last))
                if d.height:
                    rows.append(G.made_rows(d, G.GROUPS[g], version, model))
    return pl.concat(rows)


def td_bets(view: str, td: Path, y: pl.DataFrame) -> pl.DataFrame:
    """The anytime touchdown test's "All" rule (any good price the model likes) and the model alone, on the files it was locked on."""
    lock = json.loads((ROOT / "docs/edge_audit/lock_anytime_td.json").read_text())["sha256"]
    for f in ("offers.parquet", "chances.parquet", "tabfm.parquet"):
        assert TD.sha(td / f) == lock[f"data/cache/edge_td/{f}"], f"{f} is not the file the touchdown test was locked on"
    TD.HERE = td
    offers = pl.read_parquet(td / "offers.parquet").filter(pl.col("season").is_in(TD.PERIODS["2024-2025" if view == "2025" else view]))
    rows = []
    for model, p in TD.chances().items():
        z = TD.with_model(offers, p).filter(pl.col("p").is_not_null())
        for group, name in G.GROUPS.items():
            b = C.settle(TD.pick(z, "All", group), y).filter(pl.col("result") != "void")
            if b.height:
                b = b.with_columns(pl.lit("tds").alias("market"), pl.lit(0.5).alias("line"), pl.lit("yes").alias("side"))
                rows.append(G.made_rows(b, name, "own", model))
    return pl.concat(rows)


def totals(x: pl.DataFrame) -> pl.DataFrame:
    """One row a square from made_rows: weeks, bets, wins, losses, units, and the sums over weeks of bets x bets, bets x units and units x units, which are all the
    week-clustered range needs. No week is listed by itself: a week with one bet would give away its price. "all" is every prop but anytime touchdowns, as on the chart."""
    who = ["group", "version", "model", "prop"]
    x = pl.concat([x.with_columns(pl.col("market").alias("prop")), x.filter(pl.col("market") != "tds").with_columns(pl.lit("all").alias("prop"))])
    w = x.group_by(*who, "week").agg(pl.len().cast(pl.Int64).alias("n"), (pl.col("result") == "win").sum().cast(pl.Int64).alias("wins"), (pl.col("result") == "loss").sum().cast(pl.Int64).alias("losses"), pl.col("profit").sum().alias("u"))
    n, u = pl.col("n"), pl.col("u")
    return w.sort(*who, "week").group_by(who, maintain_order=True).agg(pl.len().cast(pl.Int64).alias("weeks"), n.sum().alias("bets"), pl.col("wins").sum(), pl.col("losses").sum(), u.sum().alias("units"), (n * n).sum().alias("nn"), (n * u).sum().alias("nu"), (u * u).sum().alias("uu"))


def main(audit: Path, tabfm: Path, td: Path) -> None:
    import nflreadpy as nr
    names = dict(nr.load_players().filter(pl.col("gsis_id").is_not_null()).select("gsis_id", "display_name").iter_rows())
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for view, (u, seasons) in VIEWS.items():
            y = results(seasons)
            x = audit_bets(u, audit, tabfm, y, Path(tmp))
            x = pl.concat([x, td_bets(view, td, y).cast(x.schema)])
            bets, models = G.packed(x, names)
            if view == "2026":
                totals(x).write_parquet(OUT / "2026_totals.parquet", compression="zstd", compression_level=19)
            bets.write_parquet(OUT / f"{view}_bets.parquet", compression="zstd", compression_level=19)
            models.write_parquet(OUT / f"{view}_models.parquet", compression="zstd", compression_level=19)
            print(view, "bets", bets.height, "model views", models.height, flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))

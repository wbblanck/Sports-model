"""Simulator vs the Tuesday opening line (docs/gamesim_open_preregistration.md).

Stages (each is its own command; the audit stage reads no outcome column):
  audit    <cache> <lines.csv>              coverage, joins, sign check -> docs/gamesim_open_audit.md
  simulate <cache> <out.pkl> [--heldout]    G2 and G3 fair margin and total for the registered samples (no outcome used)
  analyze  <cache> <lines.csv> <sim.pkl> [--heldout]   outcome join, tests, tables -> docs/gamesim_open_results*.md
The lines file is read from where it was cloned and is never copied into this repository."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).parent))
from nflbet import config  # noqa: E402
from nflbet.gamesim import open_compare as O  # noqa: E402

ROOT = config.ROOT
SAMPLES = {"2024": (2024, range(2, 19)), "2025": (2025, range(2, 19)), "2026a": (2026, range(2, 13))}
HELD = {"2026h": (2026, range(14, 19))}
MARKET_COLS = ["game_id", "season", "week", "home_team", "away_team", "home_spread_open", "home_spread_last",
               "home_spread_open_source", "home_spread_last_source", "home_spread_open_timestamp",
               "total_line_open", "total_line_last", "total_line_open_source", "total_line_last_source",
               "home_spread_open_price", "away_spread_open_price", "under_price_open", "over_price_open"]


def sample_of(season, week, held):
    for name, (s, wk) in (HELD if held else SAMPLES).items():
        if season == s and week in wk:
            return name
    return None


def load_lines(path, held=False):
    x = pl.read_csv(path, infer_schema_length=20000, null_values=["", "NA"]).select(
        [c for c in MARKET_COLS if c in pl.read_csv(path, n_rows=0).columns]).filter(pl.col("season") >= 2024)
    x = x.with_columns(pl.struct(["season", "week", "home_team", "away_team"]).map_elements(
        lambda r: O.game_key(r["season"], r["week"], r["home_team"], r["away_team"]), return_dtype=pl.Utf8).alias("key"))
    return x.with_columns(pl.struct(["season", "week"]).map_elements(
        lambda r: sample_of(r["season"], r["week"], held), return_dtype=pl.Utf8).alias("sample")).filter(pl.col("sample").is_not_null())


def schedule(cache, with_outcome=False):
    cols = ["game_id", "season", "week", "game_type", "home_team", "away_team", "spread_line", "total_line", "location"]
    if with_outcome:
        cols += ["result", "total"]
    return pl.read_parquet(f"{cache}/schedules.parquet").filter(pl.col("game_type") == "REG").select(cols)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def audit(cache, lines_path, held=False):
    ln = load_lines(lines_path, held)
    sc = schedule(cache).with_columns(pl.struct(["season", "week", "home_team", "away_team"]).map_elements(
        lambda r: O.game_key(r["season"], r["week"], r["home_team"], r["away_team"]), return_dtype=pl.Utf8).alias("key"))
    sc = sc.filter(pl.struct(["season", "week"]).map_elements(lambda r: sample_of(r["season"], r["week"], held) is not None, return_dtype=pl.Boolean))
    j = sc.join(ln.select("key", "home_spread_last", "home_spread_open", "home_spread_open_timestamp", "total_line_open",
                          "home_spread_open_source", "home_spread_last_source"), on="key", how="left")
    L = ["# Opening-line test: data audit (no outcome column read)", "",
         f"- lines file sha256 `{sha256(lines_path)}`, size {Path(lines_path).stat().st_size} bytes (never committed)",
         f"- schedule games in the registered samples: {sc.height}; joined to a lines row: {sc.filter(pl.col('key').is_in(ln['key'].implode())).height}",
         ""]
    bad = j.filter(pl.col("home_spread_last").is_null() & pl.col("home_spread_open").is_null())
    L += [f"- games with no lines row or no values: {bad.height}"] + [f"  - {g}" for g in bad["game_id"].to_list()[:40]]
    both = j.drop_nulls(["home_spread_last", "spread_line"])
    exact = float((both["home_spread_last"] == both["spread_line"]).mean())
    neg = float((both["home_spread_last"] == -both["spread_line"]).mean())
    L += ["", f"- sign check: home_spread_last equals nflverse spread_line exactly on {exact:.3f} of {both.height} games; equals its negative on {neg:.3f}"]
    L += ["", "| sample | eligible schedule games | open spread | open timestamp | open total | close spread | close total |", "|---|---|---|---|---|---|---|"]
    j = j.with_columns(pl.struct(["season", "week"]).map_elements(lambda r: sample_of(r["season"], r["week"], held), return_dtype=pl.Utf8).alias("sample"))
    lj = ln.select("key", "home_spread_last", "total_line_last").rename({"home_spread_last": "cs", "total_line_last": "ct"})
    j = j.join(lj, on="key", how="left")
    for name, g in j.group_by("sample", maintain_order=True):
        L.append(f"| {name[0]} | {g.height} | {g['home_spread_open'].is_not_null().sum()} | {g['home_spread_open_timestamp'].is_not_null().sum()} | "
                 f"{g['total_line_open'].is_not_null().sum()} | {g['cs'].is_not_null().sum()} | {g['ct'].is_not_null().sum()} |")
    L += ["", "Open source counts (eligible games): " + json.dumps(j["home_spread_open_source"].value_counts().sort("home_spread_open_source").rows(), default=str)]
    L += ["Close source counts: " + json.dumps(j["home_spread_last_source"].value_counts().sort("home_spread_last_source").rows(), default=str)]
    ts = j.drop_nulls("home_spread_open_timestamp")["home_spread_open_timestamp"].str.slice(0, 10).str.to_date(strict=False).dt.weekday()
    L += ["Open timestamp weekday counts (1=Mon): " + json.dumps(sorted(ts.value_counts().rows()))]
    out = "\n".join(L) + "\n"
    (ROOT / "docs" / "gamesim_open_audit.md").write_text(out)
    print(out)


if __name__ == "__main__":
    stage = sys.argv[1]
    held = "--heldout" in sys.argv
    args = [a for a in sys.argv[2:] if not a.startswith("--")]
    if stage == "audit":
        audit(args[0], args[1], held)
    else:
        raise SystemExit(f"stage {stage} not implemented yet")

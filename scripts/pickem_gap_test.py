"""Underdog line-gap test (docs/pickem_line_gap_preregistration.md).

  python scripts/pickem_gap_test.py --run-once      # the pre-registered test, weeks 8-18; only after the last week-18 kickoff; refuses a second run
  python scripts/pickem_gap_test.py --interim       # descriptive look at weeks 8-18 so far; writes nothing, not a test
  python scripts/pickem_gap_test.py --counts        # snapshot counts only, no outcome is read

The result goes to data/live/pickem_gap_result.json and is printed. Manual runs only; no schedule."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import polars as pl

from nflbet import config
from nflbet.props import core as P, pickem_gap as G

SNAPS = sorted((config.ROOT / "data" / "live" / "parlay").glob("*.json.gz"))
WEEKS = range(8, 19)
LAST_KICKOFF_WEEK = 18
OUT = config.ROOT / "data" / "live"


def legs_for() -> list[dict]:
    return G.build_legs([p for p in SNAPS if G.snapshot_week(p) in WEEKS])


def season_over(season: int = 2026) -> bool:
    """True once every week-18 game has finished (schedule result filled in)."""
    import nflreadpy as nfl

    g = nfl.load_schedules(seasons=[season]).filter(pl.col("game_type") == "REG", pl.col("week") == LAST_KICKOFF_WEEK)
    return g.height > 0 and g["result"].null_count() == 0


def attach_actuals(legs: list[dict], season: int = 2026) -> list[dict]:
    """Add `actual` (None = void, unmatched or ambiguous) with props.core.join; count what was excluded."""
    if not legs:
        return legs
    lines = pl.DataFrame({"week": [x["week"] for x in legs], "team": [None] * len(legs), "home": [x["home"] for x in legs],
                          "away": [x["away"] for x in legs], "player": [x["player"] for x in legs],
                          "market": [x["market"] for x in legs], "line": [x["line"] for x in legs]},
                         schema_overrides={"team": pl.Utf8})
    d = P.join(lines, P.load_stats(season), P.load_snaps(season))
    for x, a, m in zip(legs, d["actual"].to_list(), d["match"].to_list()):
        x["actual"] = None if a is None else float(a)
        x["match"] = m
    return legs


def summary(legs: list[dict]) -> dict:
    res = G.evaluate(legs)
    bins = {}
    for thr in (0.0, 0.03, 0.08, 0.10, 0.15):                                   # descriptive only
        s = [x for x in legs if x.get("gap") is not None and x["gap"] >= thr and x["gap"] > 0 and x.get("actual") is not None]
        r = [G.leg_return(x["side"], x["line"], x["cost"], x["actual"]) for x in s]
        bins[f">={thr:g}"] = {"n": len(s), "mean_return": sum(r) / len(r) if r else None}
    for name, keep in (("control_same_line", lambda g: g == 0), ("control_worse_5pct", lambda g: g <= -G.GAP)):
        s = [x for x in legs if x.get("gap") is not None and keep(x["gap"]) and x.get("actual") is not None]
        r = [G.leg_return(x["side"], x["line"], x["cost"], x["actual"]) for x in s]
        bins[name] = {"n": len(s), "mean_return": sum(r) / len(r) if r else None}
    excl = {}
    for x in legs:
        if x.get("gap") is not None and x["gap"] >= G.GAP and x.get("actual") is None:
            excl[x.get("match", "?")] = excl.get(x.get("match", "?"), 0) + 1
    return {"primary": res, "descriptive": bins, "eligible_without_actual_by_match": excl}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-once", action="store_true")
    ap.add_argument("--interim", action="store_true")
    ap.add_argument("--counts", action="store_true")
    a = ap.parse_args()
    if a.counts:
        legs = legs_for()
        print("legs", len(legs), "with a book line", sum(x["gap"] is not None for x in legs),
              "gap>=5%", sum(x["gap"] is not None and x["gap"] >= G.GAP for x in legs))
        return 0
    if not (a.run_once or a.interim):
        ap.error("give --run-once, --interim or --counts")
    out = OUT / "pickem_gap_result.json"
    if a.run_once:
        if out.exists():
            sys.exit(f"{out.name} exists: the test is run once (docs/pickem_line_gap_preregistration.md)")
        if not season_over():
            sys.exit("week 18 is not finished: the test runs once, after the last week-18 game")
        import subprocess
        if subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True, cwd=config.ROOT).stdout.strip():
            sys.exit("uncommitted changes: commit first so the result matches committed code")
    res = summary(attach_actuals(legs_for()))
    if a.run_once:
        out.write_text(json.dumps(res, indent=1, default=str))
    else:
        res = {"INTERIM_DESCRIPTIVE_NOT_A_TEST": True, **res}
    print(json.dumps(res, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())

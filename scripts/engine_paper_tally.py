"""Descriptive W-L and ROI of the engines' paper fills per week, per prop, all lines and main lines (docs/engine/paper_tally_2026-12-10.md).

  python scripts/engine_paper_tally.py        reads data/live/engine_paper/*/fills.csv and data/live/novig_books; changes nothing

Same definitions as the dashboard's Prop types tab (ui/proptypes.py: game-clustered 95% range) and Engine tab main lines (ui/mainline.py).
"""
import sys, json
from pathlib import Path
import polars as pl
from nflbet import dashboard as D
from nflbet.ui import proptypes as P
live = Path("data/live")
f = D.engine_fills_main(D.engine_fills(live/"engine_paper"), live/"novig_books")
f = f.with_columns(pl.col("week").cast(pl.Int64))
print("main flag counts:", f.group_by("week","engine","main").len().sort("week","engine","main").to_pandas().to_string())
out = {}
def run(weeks, main):
    d = f.filter(pl.col("week").is_in(weeks))
    if main: d = d.filter(pl.col("main"))
    res = P.fill_rows(d, None)
    return {e: P.breakdown(res[e]) for e in "AB"}
def fmt(c):
    if not c["n"]: return "none"
    rng = f'[{c["lo"]*100:+.1f}%, {c["hi"]*100:+.1f}%]' if c["lo"] is not None else "no range"
    return f'{c["W"]}-{c["L"]} (n={c["n"]}, void {c["void"]}, games {c["games"]}) profit ${c["profit"]:+,.0f} ROI {c["roi"]*100:+.1f}% {rng}'
present = sorted(f["week"].unique().to_list())
for weeks in ([[w] for w in present] + ([present] if len(present) > 1 else [])):   # every week with fills, then all of them; every market (tenth exception included)
    for main in (False, True):
        b = run(weeks, main)
        print(f"\n=== weeks {weeks} {'MAIN LINES' if main else 'ALL LINES'}")
        for e in "AB":
            print(f" Engine {e} ALL: {fmt(b[e]['all'])}")
            for m, c in b[e]["by_market"].items():
                print(f"    {m:9s} {fmt(c)}")

"""Download DraftKings' prop prices once more, right after the Novig books were read (one ParlayAPI call, about 3 of 1,000 a month).

  python scripts/fetch/dk_after_novig.py

"Refresh all" saves DraftKings first and Novig minutes later, so test N1 (docs/novig_dk_preregistration.md), which counts a prop only if
Novig was read before DraftKings was downloaded, got almost none. This writes data/live/parlay_after_novig/<UTC stamp, to the second>.json.gz:
the raw answer, as data/live/parlay/ holds it, stamped just before the request so that the stamp is never later than the prices.

It has its own folder on purpose. D1, D2, Engine Test M, the T-props price test and the Agreement tab's TabPFN sides read the last file in
data/live/parlay/ before kickoff, so a second file there would change the prices those frozen rules use. Only N1 reads this folder.

Makes no call, and is not a failure, when the newest Novig run saved no books (no game was close enough), or when the trackers last
recorded fewer than FLOOR calls left this month. Exits 1 if the call fails or the answer holds no DraftKings prices.
"""
from __future__ import annotations

import csv
import datetime as dt
import gzip
import json
import sys
from pathlib import Path

import polars as pl

from nflbet import config
from nflbet.sources import parlay

LIVE = config.ROOT / "data" / "live"
FLOOR = 200                                        # as PARLAY_FLOOR in scripts/props_close.py
LOW = "DraftKings not downloaded again"            # execution/refresh.py shows this as EMPTY, not as a failure


def calls_left(live: Path, now: dt.datetime) -> int | None:
    """The fewest calls left that the S1 run or the close snapshot recorded this calendar month, or None if neither did."""
    seen = []
    f = live / "parlay_compare_2026.csv"
    if f.exists():
        with f.open(newline="") as h:
            seen = [int(r["credits_left"]) for r in csv.DictReader(h) if r["run_utc"][:7] == f"{now:%Y-%m}" and (r["credits_left"] or "").isdigit()]
    low = live / "close" / "PARLAY_LOW"                              # "<month> <calls left>", written by scripts/props_close.py
    if low.exists():
        month, _, left = low.read_text().strip().partition(" ")
        seen += [int(left)] if month == f"{now:%Y-%m}" and left.isdigit() else []
    return min(seen, default=None)


def novig_books(live: Path) -> int:
    """Books saved by the newest Novig run."""
    runs = sorted((live / "novig_books").glob("*/summary.json"))
    return json.loads(runs[-1].read_text())["books_saved"] if runs else 0


def main(live: Path = LIVE) -> int:
    now = dt.datetime.now(dt.timezone.utc)
    if not novig_books(live):
        print(f"{LOW}: the Novig run saved no books")
        return 0
    left = calls_left(live, now)
    if left is not None and left < FLOOR:
        print(f"{LOW}: fewer than {FLOOR} free calls this month, kept for the live trackers")
        return 0
    try:
        rows, _ = parlay.fetch()
    except Exception as e:  # noqa: BLE001  the address holds the key, so only the kind of error is printed
        print(f"DraftKings download failed: {type(e).__name__}")
        return 1
    n = parlay.parse(rows).filter(pl.col("book") == "dk").height
    if not n:
        print("the answer held no DraftKings props; nothing saved")
        return 1
    path = live / "parlay_after_novig" / f"{now:%Y%m%dT%H%M%SZ}.json.gz"
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt") as f:
        json.dump(rows, f)
    print(f"{path.name}: {n} DraftKings props")
    return 0


if __name__ == "__main__":
    sys.exit(main())

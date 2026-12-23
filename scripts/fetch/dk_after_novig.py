"""Download DraftKings' prop prices once more, right after the Novig books were read (one ParlayAPI call, about 3 of 1,000 a month).

  python scripts/fetch/dk_after_novig.py

"Refresh all" saves DraftKings first and Novig minutes later, so test N1 (docs/novig_dk_preregistration.md), which counts a prop only if
Novig was read before DraftKings was downloaded, got almost none. This writes data/live/parlay_after_novig/<UTC stamp, to the second>.json.gz:
the raw answer, as data/live/parlay/ holds it, stamped just before the request so that the stamp is never later than the prices.

It has its own folder on purpose. D1, D2, Engine Test M, the T-props price test and the Agreement tab's TabPFN sides read the last file in
data/live/parlay/ before kickoff, so a second file there would change the prices those frozen rules use. Only N1 reads this folder.

Saves nothing, and is not a failure, when fewer than FLOOR calls are left this month (the live trackers need them). Exits 1 if the call
fails or the answer holds no DraftKings prices.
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
    """Calls left as the S1 run last saw them this calendar month, or None if it has not said."""
    f = live / "parlay_compare_2026.csv"
    if not f.exists():
        return None
    with f.open(newline="") as h:
        rows = [r for r in csv.DictReader(h) if r["run_utc"][:7] == f"{now:%Y-%m}" and (r["credits_left"] or "").isdigit()]
    return int(max(rows, key=lambda r: r["run_utc"])["credits_left"]) if rows else None


def main(live: Path = LIVE) -> int:
    now = dt.datetime.now(dt.timezone.utc)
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

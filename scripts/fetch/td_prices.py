"""Save every book's anytime touchdown "yes" price, for the anytime touchdown paper rule (one ParlayAPI call, about 3 of 1,000 a month).

  python scripts/fetch/td_prices.py

The S1 download (data/live/parlay/) does not ask for anytime touchdown, and frozen rules read the last file there, so this has its own folder:
data/live/parlay_td/<UTC stamp, to the second>.json.gz, the raw answer, stamped just before the request so that the stamp is never later than the
prices. Books file the bet under two keys (MARKETS; the feed's own list of 2026-12-03, docs/evidence/parlay/20261203T225921Z).

Makes no call, and is not a failure, when the trackers last recorded fewer than FLOOR calls left this month. Exits 1 if the call fails or fewer
than two books answer.
"""
from __future__ import annotations

import datetime as dt
import gzip
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dk_after_novig import FLOOR, LIVE, calls_left  # noqa: E402

from nflbet.sources import parlay  # noqa: E402

MARKETS = ("player_anytime_td", "player_anytime_touchdown_scorer")
BOOKS = ("draftkings", "fanduel", "betmgm", "betrivers", "bovada", "hardrock", "novig", "prophetx")
CAP = 10_000                                       # the feed cuts an answer off here
LOW = "anytime TD prices not downloaded"           # execution/refresh.py shows this as EMPTY, not as a failure


def fetch(key: str | None = None) -> list:
    q = {"apiKey": key or os.environ["PARLAY_API_KEY"], "bookmakers": ",".join(BOOKS), "markets": ",".join(MARKETS), "limit": CAP, "oddsFormat": "american"}
    req = urllib.request.Request(f"{parlay.URL}?{urllib.parse.urlencode(q)}", headers={"User-Agent": "nfl-betting-model/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def yes_prices(rows: list) -> dict:
    """Full-game yes prices at 1+ touchdowns, counted by book."""
    n: dict = {}
    for r in rows:
        if r.get("bookmaker") in BOOKS and r.get("market_key") in MARKETS and (r.get("period") or "FULL") == "FULL" and r.get("line") in (None, 0.5) \
                and r.get("over_price") is not None and r.get("player"):
            n[r["bookmaker"]] = n.get(r["bookmaker"], 0) + 1
    return n


def main(live: Path = LIVE) -> int:
    now = dt.datetime.now(dt.timezone.utc)
    left = calls_left(live, now)
    if left is not None and left < FLOOR:
        print(f"{LOW}: fewer than {FLOOR} free calls this month, kept for the live trackers")
        return 0
    try:
        rows = fetch()
    except Exception as e:  # noqa: BLE001  the address holds the key, so only the kind of error is printed
        print(f"anytime TD download failed: {type(e).__name__}")
        return 1
    n = yes_prices(rows)
    if len(n) < 2:
        print(f"anytime TD yes prices from {len(n)} book(s); two are needed, nothing saved")
        return 1
    path = live / "parlay_td" / f"{now:%Y%m%dT%H%M%SZ}.json.gz"
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt") as f:
        json.dump(rows, f)
    print(f"{path.name}: anytime TD yes prices", ", ".join(f"{b} {k}" for b, k in sorted(n.items())), "(answer cut off at the cap)" if len(rows) >= CAP else "")
    return 0


if __name__ == "__main__":
    sys.exit(main())

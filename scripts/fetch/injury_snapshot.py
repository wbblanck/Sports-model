"""Save ESPN's current injury list, one request, no key. Free and fast (about 5 seconds).

  python scripts/fetch/injury_snapshot.py

Writes data/live/injuries/<UTC stamp>_w<week>.json.gz, the same file the S1 run saves, so the engine forecasts, the
engine paper fills and the agreement ledger find it by the usual rule (engine.forecast.snapshot_before / _at_or_before:
latest stamp before kickoff, at most 72 hours earlier). ESPN keeps no history, so a status is only on record if a
snapshot was taken while it stood. Exits 1 if ESPN cannot be read or the answer holds no injuries (an empty file would
look like "nobody hurt"). Started by the Novig books workflow before every recorder run, and by hand through
.github/workflows/injury-snapshot.yml.
"""
from __future__ import annotations

import datetime as dt
import gzip
import json
import sys

from nflbet.props import live as Lv
from nflbet.sources import injuries as Inj

SEASON = 2026


def main() -> int:
    body = Inj.fetch()
    n = Inj.parse(body).height
    if n == 0:
        print("ESPN returned no injury rows; nothing saved")
        return 1
    try:
        week = Lv.current_week(SEASON) or 0
    except Exception as e:  # noqa: BLE001  the week is only a label in the file name
        print(f"week unavailable ({type(e).__name__}); labelled w0")
        week = 0
    when = dt.datetime.now(dt.timezone.utc)
    path = Lv.LIVE / "injuries" / f"{when.strftime('%Y%m%dT%H%M')}Z_w{week}.json.gz"
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt") as f:
        json.dump(body, f)
    print(f"saved {path.name}: {n} injury rows")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Novig's public trade files, NFL prop trades only (docs/maker_preregistration.md). One parquet per day in data/cache/novig_trades.

    python scripts/maker_fetch.py 2026-11-09 2026-12-21
"""
import datetime as dt
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor

import polars as pl

from nflbet import config
from nflbet.engine import registry

BASE = "https://data.novig.com/reporting/trade-data"
OUT = config.ROOT / "data/cache/novig_trades"
SIX = ("pass_yds", "rush_yds", "rec_yds", "rec", "pass_att", "rush_att")


def day(d: str) -> str:
    out = OUT / f"{d}.parquet"
    if out.exists():
        return f"{d} cached"
    types = [t for t, m in registry.by_novig_type().items() if m.key in SIX]
    with tempfile.NamedTemporaryFile(suffix=".csv") as f:
        subprocess.run(["curl", "-sSf", "--compressed", "--retry", "3", "--max-time", "300", f"{BASE}/{d}/trades.csv",
                        "-o", f.name], check=True)
        t = (pl.scan_csv(f.name, infer_schema=False)
             .filter(pl.col("league") == "NFL", pl.col("tradeType") == "STRAIGHT", pl.col("marketType").is_in(types))
             .select("timestamp", "marketId", "outcomeId", "marketType", "side", pl.col("cost").cast(pl.Float64),
                     pl.col("qty").cast(pl.Float64)).collect())
    t.write_parquet(out)
    return f"{d} {t.height} rows"


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    a, b = (dt.date.fromisoformat(x) for x in sys.argv[1:3])
    days = [str(a + dt.timedelta(n)) for n in range((b - a).days + 1)]
    with ThreadPoolExecutor(3) as ex:
        for line in ex.map(day, days):
            print(line, flush=True)

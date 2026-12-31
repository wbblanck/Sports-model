"""Paper record of the simulators' interception calls (docs/int_forward_rules.md). Paper only: no stakes, no orders.

    python scripts/int_forward.py run      simulate the games not yet started, read the prices, save both, grade what has finished
    python scripts/int_forward.py grade    rebuild data/live/int_forward/calls.csv from the saved files
    python scripts/int_forward.py judge    once, after the last week of 2028's regular season

Saves data/live/int_forward/{chances,quotes,calls}.csv and each price answer under data/live/parlay_int/ (its own folder: frozen rules read
the last file elsewhere).
"""
from __future__ import annotations

import datetime as dt
import gzip
import json
import os
import subprocess
import sys
import urllib.parse
import urllib.request
from pathlib import Path

import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent / "fetch"))
from dk_after_novig import FLOOR, calls_left  # noqa: E402

from nflbet import config  # noqa: E402
from nflbet.engine import novig_capture as C  # noqa: E402
from nflbet.gamesim import int_forward as I, mix_v2 as M, starters as ST  # noqa: E402
from nflbet.props import live as Lv  # noqa: E402
from nflbet.sources import parlay, venues as V  # noqa: E402

LOW = "interception prices not downloaded"        # execution/refresh.py shows this as EMPTY, not as a failure


def home(live: Path = Lv.LIVE) -> Path:
    return live / "int_forward"


def read(path: Path, schema: dict) -> pl.DataFrame:
    return pl.read_csv(path, schema=schema) if path.exists() else pl.DataFrame(schema=schema)


def code() -> str:
    got = subprocess.run(["git", "rev-parse", "HEAD"], cwd=config.ROOT, capture_output=True, text=True, check=False)
    return (got.stdout.strip() or os.environ.get("GITHUB_SHA", ""))[:7]


def fetch(live: Path, now: dt.datetime) -> list | None:
    """ParlayAPI's answer for the interception markets (one call, about 3 of the month's 1,000), saved as it came; None if not read."""
    left = calls_left(live, now)
    if left is not None and left < FLOOR:
        print(f"{LOW}: fewer than {FLOOR} free calls this month, kept for the live trackers")
        return None
    q = {"apiKey": os.environ["PARLAY_API_KEY"], "bookmakers": ",".join(I.BOOKS), "markets": ",".join(I.MARKETS), "limit": 10_000,
         "oddsFormat": "american"}
    req = urllib.request.Request(f"{parlay.URL}?{urllib.parse.urlencode(q)}", headers={"User-Agent": "nfl-betting-model/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            rows = json.loads(r.read())
    except Exception as e:  # noqa: BLE001  the address holds the key, so only the kind of error is printed
        print(f"::error::interception price download failed: {type(e).__name__}")
        return None
    path = live / "parlay_int" / f"{now:%Y%m%dT%H%M%SZ}.json.gz"
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt") as f:
        json.dump(rows, f)
    return rows


def novig(live: Path, qbs: dict, now: dt.datetime) -> list[dict]:
    """Novig's interception books for these quarterbacks, read now (no key; read only), saved as they came and priced."""
    lo, hi = C.window_ms(now)
    try:
        events = V.nv_get("/v3/public/catalog/events", league="NFL", startsAfter=lo, startsBefore=hi, limit=500).get("items", [])
        markets = V.nv_get("/v3/public/catalog/markets", league="NFL", marketType="INTERCEPTIONS_THROWN", startsAfter=lo, startsBefore=hi,
                           limit=5000).get("items", [])
        catalog = Lv.now_utc().isoformat()
        by_id = {e["eventId"]: e for e in events}
        markets = [m for m in markets if I.novig_who(m, by_id, qbs)[1]]
        books = {}
        for m in markets:
            book = V.nv_get(f"/v3/public/catalog/markets/{m['marketId']}/book", depth=C.MAX_DEPTH)
            books[m["marketId"]] = {"fetched_utc": Lv.now_utc().isoformat(), **book}
    except Exception as e:  # noqa: BLE001  the run goes on with the sportsbooks' prices, and says so
        print(f"interception record: Novig could not be read ({type(e).__name__})")
        return []
    snap = {"events": events, "markets": markets, "books": books, "summary": {"catalog_fetched_utc": catalog}}
    path = home(live) / "novig" / f"{now:%Y%m%dT%H%M%SZ}.json.gz"
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt") as f:
        json.dump(snap, f, separators=(",", ":"))
    return I.novig_quotes(snap, qbs)


def grade(live: Path = Lv.LIVE) -> int:
    """Rebuild calls.csv; the number of graded calls."""
    import nflreadpy as nfl

    chance, quotes = read(home(live) / "chances.csv", I.CHANCE_COLS), read(home(live) / "quotes.csv", I.QUOTE_COLS)
    c = I.calls(chance, quotes)
    if not c.height:
        return 0
    seasons = sorted(set(c["season"].to_list()))
    d = I.graded(c, nfl.load_player_stats(seasons=seasons).filter(pl.col("season_type") == "REG"),
                 nfl.load_snap_counts(seasons=seasons).filter(pl.col("game_type") == "REG"))
    d.write_csv(home(live) / "calls.csv")
    return d.filter(pl.col("result").is_not_null()).height


def run(live: Path = Lv.LIVE) -> int:
    season, week = M.SEASON, Lv.current_week(M.SEASON)
    if week is None or not I.FIRST <= (season, week) <= I.LAST:
        print(f"interception record: nothing to record for {season} week {week}")
        print(f"graded calls: {grade(live)}")
        return 0
    started = Lv.now_utc()
    data = M.load_inputs()
    chance, qbs, own = I.chances(data, season, week, started)
    if not chance:
        print(f"interception record: no game left to start in week {week}; graded calls: {grade(live)}")
        return 0
    rows = fetch(live, Lv.now_utc())
    quotes = (I.book_quotes(rows, qbs, Lv.now_utc()) if rows is not None else []) + novig(live, qbs, Lv.now_utc())
    now = Lv.now_utc()                                  # the run is stamped when its prices are in hand, never before them
    chance, quotes = I.stamped(chance, quotes, now, code())
    open_games = {r["game_id"] for r in chance}
    home(live).mkdir(parents=True, exist_ok=True)
    for name, new, schema in (("chances", chance, I.CHANCE_COLS), ("quotes", quotes, I.QUOTE_COLS)):
        path = home(live) / f"{name}.csv"
        pl.concat([read(path, schema), pl.DataFrame(new, schema=schema)]).write_csv(path)
    # the extra versions only now that the judged rows and the prices are on disk: same stamp, kickoffs and prices
    kick = {r["game_id"]: r["kickoff_utc"] for r in chance}
    more = [{**r, "run_utc": stamp, "code": commit, "kickoff_utc": kick[r["game_id"]]} for stamp, commit in {(r["run_utc"], r["code"]) for r in chance}
            for r in own() if r["game_id"] in kick]
    if more:
        path = home(live) / "chances.csv"
        pl.concat([read(path, I.CHANCE_COLS), pl.DataFrame(more, schema=I.CHANCE_COLS)]).write_csv(path)
    n = grade(live)
    c = I.calls(pl.DataFrame(chance + more, schema=I.CHANCE_COLS), pl.DataFrame(quotes, schema=I.QUOTE_COLS))
    books = sorted({r["venue"] for r in quotes})
    print(f"interception record, week {week}: {len(open_games)} games, {c.filter(pl.col('version').is_in(I.VERSIONS)).height} calls on paper "
          f"and {c.filter(pl.col('version').is_in(list(I.OWN))).height} beside them with the starter's own numbers, "
          f"books: {', '.join(books) or 'none'}; graded calls so far: {n}")
    return 0


def judge(live: Path = Lv.LIVE) -> int:
    import nflreadpy as nfl

    last = nfl.load_schedules(seasons=[I.LAST[0]]).filter(pl.col("game_type") == "REG", pl.col("week") == I.LAST[1])
    if not last.height or last["result"].null_count():
        print("not judged yet: the 2028 regular season has not finished")
        return 1
    grade(live)
    d = pl.read_csv(home(live) / "calls.csv", infer_schema_length=None)
    print(json.dumps(I.judge(d), indent=1))
    return 0


def main(argv: list[str]) -> int:
    if argv == ["run"]:
        return run()
    if argv == ["grade"]:
        print(f"graded calls: {grade()}")
        return 0
    if argv == ["judge"]:
        return judge()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

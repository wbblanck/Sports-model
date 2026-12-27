"""What each open side has cost since the week began, by sportsbook, and the orders resting at Novig. Read only from the snapshots the trackers saved in
data/live; a snapshot that is missing or unreadable is left out. Display only: nothing here feeds a pick or a grade."""
from __future__ import annotations

import csv
import datetime as dt
import functools
import gzip
import json
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

from nflbet.engine import contracts, pricing, registry
from nflbet.engine import quotes as Q
from nflbet.sources import parlay

BOOK = {"dk": "DraftKings", "fd": "FanDuel"}
MIN_SIZE = 10            # dollars behind an exchange price before it counts, as in props/bestprice


def _cost(odds: float) -> float:
    return -odds / (100 - odds) if odds < 0 else 100 / (100 + odds)


def _at(stamp: str) -> int:
    f = "%Y%m%dT%H%M%SZ" if len(stamp) == 16 else "%Y%m%dT%H%MZ"
    return int(dt.datetime.strptime(stamp, f).replace(tzinfo=dt.timezone.utc).timestamp())


def _files(folder: Path, pattern: str, since: int) -> list[tuple[int, Path]]:
    out = []
    for p in folder.glob(pattern) if folder.is_dir() else ():
        try:
            t = _at(p.name.split(".")[0].split("_")[0])
        except ValueError:
            continue
        if t >= since:
            out.append((t, p))
    return sorted(out)


def _parlay(live: Path, week: int, since: int, put) -> None:
    for t, p in sorted(_files(live / "parlay", f"*_w{week}.json.gz", 0) + _files(live / "parlay_after_novig", "*.json.gz", since)):
        with gzip.open(p, "rt") as f:
            x = parlay.parse(json.load(f))
        for r in x.iter_rows(named=True):
            if r["book"] in BOOK and r["over"] is not None and r["under"] is not None:
                put((r["nkey"], r["game"], r["market"], r["line"]), BOOK[r["book"]], t, _cost(r["over"]), _cost(r["under"]))


def _kalshi(live: Path, week: int, put) -> None:
    for t, p in _files(live / "openmarkets", f"*_w{week}.csv.gz", 0):
        with gzip.open(p, "rt") as f:
            for r in csv.DictReader(f):
                if r["venue"] == "kalshi":
                    v = lambda side: float(r[f"p_{side}"]) if r[f"p_{side}"] and float(r[f"avail_{side}"] or 0) >= MIN_SIZE else None
                    put((r["nkey"], r["game"], r["market"], float(r["line"])), "Kalshi", t, v("over"), v("under"))


def _novig(live: Path, since: int, put, book: dict) -> None:
    by = registry.by_novig_type()
    for _, d in _files(live / "novig_books", "*", since):
        if not json.loads((d / "summary.json").read_text())["books_saved"]:
            continue
        s = Q.load(d)
        ev = {e["eventId"]: e for e in s["events"]}
        for m in s["markets"]:
            if m.get("marketType") not in by or m["marketId"] not in s["books"]:
                continue
            c, _why = contracts.match_novig(m, ev.get(m.get("eventId")), by)
            if c is None:
                continue
            b = s["books"][m["marketId"]]
            at = dt.datetime.fromisoformat(b["fetched_utc"].replace("Z", "+00:00"))
            side = {}
            for name, other in (("over", c.under_id), ("under", c.over_id)):       # a side is bought from the other side's resting orders
                size: dict[Decimal, int] = {}
                for o in b["orders"].get(other) or []:
                    cost = 1 - Decimal(str(o["price"]))
                    size[cost] = size.get(cost, 0) + int(o["qty"])
                side[name] = []
                for cost, qty in sorted(size.items()):
                    paid = float(cost) + float(pricing.taker_fee(m.get("fee"), Fraction(cost), live=False, at=at))
                    side[name].append([round(paid, 5), round(qty * 0.01 * paid, 2)])          # price with the fee, dollars to buy the level
            k, t = (c.player_key, c.game, c.market, float(c.line)), int(at.timestamp())
            top = lambda name: next((p for p, z in side[name] if z >= MIN_SIZE), None)
            put(k, "Novig", t, top("over"), top("under"))
            book[k] = {"t": t, **side}


@functools.lru_cache(maxsize=2)
def snapshots(live: Path, week: int, since: int) -> tuple[dict, dict]:
    """(player, game, market, line) -> sportsbook -> [[time, cost of the over, cost of the under]], and the latest Novig book for the same key."""
    hist: dict = {}
    book: dict = {}

    def put(k, venue, t, over, under):
        hist.setdefault(k, {}).setdefault(venue, []).append([t, over, under])
    for read in (lambda: _parlay(live, week, since, put), lambda: _kalshi(live, week, put), lambda: _novig(live, since, put, book)):
        try:
            read()
        except Exception as e:  # noqa: BLE001 - the chart shows fewer sportsbooks; the pick and its price are unaffected
            print(f"price history incomplete: {type(e).__name__}: {e}")
    return hist, book

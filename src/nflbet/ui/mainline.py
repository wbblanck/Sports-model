"""Main lines on the Engine tab: which Novig prop markets are a player's "main line" (presentation only).

A player's main line for a stat is the open two-sided market in the same snapshot whose midpoint is closest to 50/50,
the way a book picks the line it features. Midpoint = (best Over bid + (1 - best Under bid)) / 2. Markets with a missing
side, a closed market or a different stat never compete. Nothing here changes a forecast, a price or a record.
"""
from __future__ import annotations

import functools
import gzip
import json
import re
from pathlib import Path

_TAIL = re.compile(r"\s+-?\d+(?:\.\d+)?\s+[A-Z_]+$")


def _bid(orders: list[dict] | None) -> float | None:
    p = [float(o["price"]) for o in (orders or []) if int(o.get("qty", 0)) > 0]
    return max(p) if p else None


def main_market_ids(markets: list[dict], books: dict[str, dict]) -> set[str]:
    """market_id of each (event, stat type, player) group's market nearest 50/50. books: marketId -> book."""
    best: dict[tuple, tuple[float, float, str]] = {}
    for m in markets:
        if m.get("status") != "OPEN":
            continue
        b = books.get(m["marketId"])
        if not b:
            continue
        oc = {o["name"].split()[0]: o["outcomeId"] for o in m.get("outcomes", []) if o.get("name")}
        if "Over" not in oc or "Under" not in oc:
            continue
        over, under = _bid(b["orders"].get(oc["Over"])), _bid(b["orders"].get(oc["Under"]))
        if over is None or under is None:
            continue
        mid = (over + 1 - under) / 2
        try:
            strike = float(m["strike"])
        except (KeyError, TypeError, ValueError):
            continue
        key = (m.get("eventId"), m.get("marketType"), _TAIL.sub("", m.get("description", "")).strip().lower())
        rank = (abs(mid - 0.5), strike, m["marketId"])
        if key not in best or rank < best[key]:
            best[key] = rank
    return {r[2] for r in best.values()}


@functools.lru_cache(maxsize=64)
def _snapshot(folder: str) -> tuple[list[dict], list[dict]]:
    """One saved Novig folder's markets and books, read once per process: the engine views share most of their folders."""
    with gzip.open(Path(folder) / "markets.json.gz", "rt") as fh:
        mk = json.load(fh)
    with gzip.open(Path(folder) / "books.jsonl.gz", "rt") as fh:
        bk = []
        for line in fh:
            if line.strip():
                b = json.loads(line)
                if "marketId" in b:             # keep only each side's best bid: the rest of the book is not used here
                    best = {k: _bid(o) for k, o in (b.get("orders") or {}).items()}
                    bk.append({"marketId": b["marketId"], "orders": {k: [{"price": p, "qty": 1}] for k, p in best.items() if p is not None}})
        return mk, bk


def main_ids_for_snapshots(folders: list[Path]) -> set[str]:
    """Main-line market ids over saved Novig snapshot folders, oldest first; a later snapshot's book for a market replaces an
    earlier one, as the pre-game view keeps each market's latest book. Unreadable folders are skipped."""
    markets: dict[str, dict] = {}
    books: dict[str, dict] = {}
    for f in folders:
        f = Path(f)
        try:
            mk, bk = _snapshot(str(f))
        except (OSError, ValueError):
            continue
        markets.update({m["marketId"]: m for m in mk if "marketId" in m})
        books.update({b["marketId"]: b for b in bk if "marketId" in b})
    return main_market_ids(list(markets.values()), books)

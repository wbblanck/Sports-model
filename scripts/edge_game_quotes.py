"""Spread, total and moneyline prices by book for past NFL games, from ESPN's public odds records (docs/edge_audit/methodology_v1.md).
ESPN keeps one record per book and game with no time on it; live-odds records are left out. No result is read.

    python scripts/edge_game_quotes.py fetch [first] [last]     -> data/cache/edge_audit/espn_odds.jsonl (never committed)
"""
from __future__ import annotations

import json
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import polars as pl

from nflbet.config import ROOT
from nflbet.engine.data import nflverse as N

OUT = ROOT / "data" / "cache" / "edge_audit" / "espn_odds.jsonl"
URL = "https://sports.core.api.espn.com/v2/sports/football/leagues/nfl/events/{0}/competitions/{0}/odds?limit=100"


def get(row):
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(URL.format(row[1]), headers={"User-Agent": "research"}), timeout=30) as r:
                items = json.loads(r.read()).get("items", [])
            break
        except Exception as e:  # noqa: BLE001 - recorded below
            err = str(e)[:80]
            time.sleep(1 + 2 * k)
    else:
        return {"game_id": row[0], "error": err}
    keep = []
    for i in items:
        side = {s: {p: {x: ((i.get(f"{s}TeamOdds") or {}).get(p) or {}).get(x, {}).get("american") for x in ("pointSpread", "spread", "moneyLine")}
                    for p in ("open", "close", "current")} for s in ("home", "away")}
        tot = {p: {x: ((i.get(p) or {}).get(x) or {}).get("american") for x in ("total", "over", "under")} for p in ("open", "close", "current")}
        keep.append({"id": i["provider"]["id"], "book": i["provider"]["name"], "spread": i.get("spread"), "total": i.get("overUnder"),
                     "over": i.get("overOdds"), "under": i.get("underOdds"), "home": (i.get("homeTeamOdds") or {}).get("spreadOdds"),
                     "away": (i.get("awayTeamOdds") or {}).get("spreadOdds"), "home_ml": (i.get("homeTeamOdds") or {}).get("moneyLine"),
                     "away_ml": (i.get("awayTeamOdds") or {}).get("moneyLine"), "sides": side, "totals": tot})
    return {"game_id": row[0], "books": keep}


def main() -> int:
    first, last = (int(x) for x in (sys.argv[2:4] or (2014, 2026)))
    g = N.read("schedules").filter(pl.col("season").is_between(first, last), pl.col("game_type") == "REG", pl.col("home_score").is_not_null())
    have = {json.loads(x)["game_id"] for x in OUT.open()} if OUT.exists() else set()
    todo = [r for r in g.select("game_id", "espn").iter_rows() if r[0] not in have and r[1]]
    print(len(todo), "games to read", flush=True)
    with ThreadPoolExecutor(8) as ex, OUT.open("a") as f:
        for r in ex.map(get, todo):
            if "error" in r:
                print(r, flush=True)
                continue
            f.write(json.dumps(r) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())

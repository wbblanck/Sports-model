"""Download Kalshi's past anytime touchdown prices once (docs/props_tabfm_kalshi_preregistration.md). Public market data,
read only. 2025: series KXNFLANYTD. 2026: series KXNFLTD, the "1+" strike. For each market, the hourly candles from 24 hours
before kickoff to kickoff. Resumes where it stopped. Price rows stay out of the repo.

    PYTHONPATH=src python scripts/fetch/kalshi_td.py OUT_DIR [--seconds 540]"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import polars as pl

from nflbet.engine.data import nflverse as N
from nflbet.gamesim.starter_prob import kickoff_utc

BASE = "https://external-api.kalshi.com/trade-api/v2"
ALIAS = {"JAX": ("JAX", "JAC"), "LA": ("LA", "LAR"), "WAS": ("WAS", "WSH"), "ARI": ("ARI", "ARZ"), "LV": ("LV", "LVR")}
MONTHS = {m: i + 1 for i, m in enumerate("JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC".split())}
PACE, LAST = 0.26, [0.0]
SEEN: dict[str, int] = {}                     # answers by kind, printed as it goes


def get(path: str, tries: int = 60):
    """Kalshi's rate limit is a bucket of 600 that refills in about 3 seconds, and a candle request costs 50: one request every PACE seconds."""
    for i in range(tries):
        time.sleep(max(0.0, LAST[0] + PACE - time.time()))
        LAST[0] = time.time()
        try:
            req = urllib.request.Request(BASE + path, headers={"User-Agent": "research-client"})
            with urllib.request.urlopen(req, timeout=20) as r:
                body = json.load(r)
                SEEN["ok"] = SEEN.get("ok", 0) + 1
                return body
        except urllib.error.HTTPError as e:
            SEEN[str(e.code)] = SEEN.get(str(e.code), 0) + 1
            if e.code == 404:
                return None
            time.sleep(0.5 if e.code == 429 else min(20.0, 2.0 + i))
        except Exception as e:  # noqa: BLE001 - network: retried
            SEEN[type(e).__name__] = SEEN.get(type(e).__name__, 0) + 1
            time.sleep(min(20.0, 2.0 + i))
    raise RuntimeError(f"gave up on {path}")


def paged(path: str) -> list[dict]:
    out, cursor = [], ""
    while True:
        d = get(path + (f"&cursor={cursor}" if cursor else ""))
        out += d["markets"]
        cursor = d.get("cursor")
        if not cursor:
            return out


def games() -> dict[tuple[str, str], tuple[str, int, int, dt.datetime]]:
    """(date, away+home as Kalshi writes it) -> game id, season, week, kickoff."""
    s = N.read("schedules").filter(pl.col("game_type") == "REG", pl.col("season").is_in((2025, 2026)))
    out = {}
    for r in s.iter_rows(named=True):
        ko = kickoff_utc(r["gameday"], r["gametime"])
        for a in ALIAS.get(r["away_team"], (r["away_team"],)):
            for h in ALIAS.get(r["home_team"], (r["home_team"],)):
                out[str(r["gameday"])[:10], a + h] = (r["game_id"], r["season"], r["week"], ko)
    return out


def markets() -> list[dict]:
    seen = {}
    for series in ("KXNFLANYTD", "KXNFLTD"):
        for where, q in (("historical", f"/historical/markets?series_ticker={series}&limit=1000"),
                         ("live", f"/markets?series_ticker={series}&status=settled&limit=1000")):
            for m in paged(q):
                t = m["ticker"]
                if series == "KXNFLTD" and not t.endswith("-1"):
                    continue
                seen.setdefault(t, {"ticker": t, "series": series, "where": where, "title": m.get("title"),
                                    "event": m.get("event_ticker"), "close_time": m.get("close_time"), "result": m.get("result")})
    return list(seen.values())


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out")
    ap.add_argument("--seconds", type=float, default=540)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    start = time.time()
    listing = out / "markets.json"
    if not listing.exists():
        listing.write_text(json.dumps(markets()))
    ms, g = json.loads(listing.read_text()), games()
    rows = out / "candles.jsonl"
    done = {json.loads(line)["ticker"] for line in rows.read_text().splitlines()} if rows.exists() else set()
    todo, unmatched = [], 0
    for m in ms:
        e = re.match(r"^[A-Z]+-(\d\d)([A-Z]{3})(\d\d)([A-Z]+)$", m["event"] or "")
        key = e and (f"20{e[1]}-{MONTHS[e[2]]:02d}-{int(e[3]):02d}", e[4])
        if not e or key not in g:
            unmatched += 1
            continue
        if m["ticker"] not in done:
            todo.append((m, g[key]))
    print(f"{len(ms)} markets, {unmatched} not a regular-season game, {len(done)} done, {len(todo)} to fetch", flush=True)
    with rows.open("a") as fh:
        def save(m, gid, season, week, k, sticks):
            candles = [{"t": c["end_period_ts"], "bid": (c.get("yes_bid") or {}).get("close"), "bid_d": (c.get("yes_bid") or {}).get("close_dollars"),
                        "ask": (c.get("yes_ask") or {}).get("close"), "ask_d": (c.get("yes_ask") or {}).get("close_dollars"),
                        "volume": c.get("volume_fp", c.get("volume"))} for c in sticks]
            fh.write(json.dumps({**m, "game_id": gid, "season": season, "week": week, "kickoff": k, "candles": candles}) + "\n")
            fh.flush()

        live: dict[tuple, list] = {}
        for m, info in todo:
            if m["where"] == "live":
                live.setdefault(info, []).append(m)
        for (gid, season, week, ko), group in live.items():          # current markets: one request for a whole game
            k = int(ko.timestamp())
            for at in range(0, len(group), 100):
                part = group[at:at + 100]
                d = get(f"/markets/candlesticks?market_tickers={','.join(m['ticker'] for m in part)}&start_ts={k - 86400}&end_ts={k}&period_interval=60")
                got = {x["market_ticker"]: x.get("candlesticks", []) for x in d["markets"]}
                for m in part:
                    if m["ticker"] in got:
                        save(m, gid, season, week, k, got[m["ticker"]])
        old = [(m, info) for m, info in todo if m["where"] != "live"]
        for n, (m, (gid, season, week, ko)) in enumerate(old):
            if time.time() - start > a.seconds:
                print(f"MORE LEFT: {len(old) - n}")
                return 0
            k = int(ko.timestamp())
            if n % 100 == 0:
                print(f"{n} of {len(old)} in {time.time() - start:.0f}s: {SEEN}", flush=True)
            d = get(f"/historical/markets/{m['ticker']}/candlesticks?start_ts={k - 86400}&end_ts={k}&period_interval=60")
            save(m, gid, season, week, k, (d or {}).get("candlesticks", []))
    print("DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())

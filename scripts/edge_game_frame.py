"""One table of two-sided spread and total prices by independent price maker (docs/edge_audit/methodology_v1.md). No result of a game is read.

    python scripts/edge_game_frame.py <schedules.parquet>    -> data/cache/edge_audit/game_quotes.parquet (never committed)

Columns as in the props table: season, week, game_id, player_id ("game"), market ("spread" or "total"), line, venue, over, under (decimal, after
exchange fees), t, src. A spread's `line` is the home margin that must be passed, so "over" is the home side and "under" the away side.
Sources: ESPN's saved prices by sportsbook (2014-26, no times), the Australian archive's closing prices (Pinnacle 2014 to Feb 2018, bet365 Sep 2018 to
Feb 2025), and Novig's order book in 2026 (the last saved look before kickoff, $10 or more on offer).
Sportsbook feeds whose spread prices are the same in 60%+ of shared games of an era count as one price maker."""
from __future__ import annotations

import datetime as dt
import glob
import gzip
import itertools
import json
import sys
from collections import defaultdict
from fractions import Fraction

import polars as pl

from nflbet.config import ROOT
from nflbet.engine import pricing
from nflbet.quant.odds import american_to_decimal as dec
from nflbet.sources import asb
from nflbet.sources.ids import TEAMS

CACHE = ROOT / "data" / "cache" / "edge_audit"
NOT_BOOKS = ("teamrankings", "numberfire", "accuscore", "consensus", "live odds", "opening", "unknown", "insights")
ERAS = ((2014, 2016), (2017, 2020), (2021, 2026))
SAME, MIN_SHARED, MIN_QTY, OFF = 0.60, 20, 10_000, 3.0          # Novig quantities are in cents of payout
UTC = dt.timezone.utc


def makers(rows: list) -> dict:
    """(era, book) -> price maker: books joined, in a chain, when their spread quotes agree in 60%+ of 20+ shared games of the era."""
    out = {}
    for a, z in ERAS:
        q = defaultdict(dict)
        for g, book, sp, h, aw, *_ in rows:
            if a <= int(g[:4]) <= z:
                q[book][g] = (sp, h, aw)
        boss = {b: b for b in q}

        def root(b):
            while boss[b] != b:
                b = boss[b]
            return b
        for x, y in itertools.combinations(sorted(q, key=lambda b: (-len(q[b]), b)), 2):
            g = q[x].keys() & q[y].keys()
            if len(g) >= MIN_SHARED and sum(q[x][i] == q[y][i] for i in g) >= SAME * len(g) or x.split(" ")[0].strip("'s").lower() == y.split(" ")[0].strip("'s").lower():
                boss[root(y)] = root(x)
        out |= {((a, z), b): root(b) for b in q}
    return out


def main() -> int:
    sched = pl.read_parquet(sys.argv[1]).filter(pl.col("game_type") == "REG", pl.col("season").is_between(2014, 2026))
    info = {r["game_id"]: r for r in sched.select("game_id", "season", "week", "home_team", "away_team", "gameday", "gametime").iter_rows(named=True)}
    raw = []
    for x in (CACHE / "espn_odds.jsonl").open():
        r = json.loads(x)
        for b in r["books"]:
            v = [b[k] for k in ("spread", "home", "away", "total", "over", "under")]
            if r["game_id"] in info and not any(n in b["book"].lower() for n in NOT_BOOKS) and all(v[i] is not None for i in (0, 1, 2)):
                raw.append((r["game_id"], b["book"], *v))
    who = makers(raw)
    era = lambda g: next(e for e in ERAS if e[0] <= int(g[:4]) <= e[1])  # noqa: E731
    size = defaultdict(int)
    for g, b, *_ in raw:
        size[(era(g), b)] += 1
    raw.sort(key=lambda r: (r[0], -size[(era(r[0]), r[1])], r[1]))                # a maker's quote in a game is its most often seen book's
    rows, seen = [], set()

    def add(g, market, line, venue, over, under, t, src):
        if over and under and over > 1 and under > 1 and (g, market, venue, line if src == "novig" else None) not in seen:
            seen.add((g, market, venue, line if src == "novig" else None))
            rows.append((info[g]["season"], info[g]["week"], g, "game", market, float(line), venue, float(over), float(under), t, src))
    for g, b, sp, h, a, tot, o, u in raw:
        m = "Pinnacle" if b.startswith("Pinnacle") else who[(era(g), b)]
        if abs(h) >= 100 and abs(a) >= 100:
            add(g, "spread", -sp, m, dec(h), dec(a), None, "espn")
        if None not in (tot, o, u) and abs(o) >= 100 and abs(u) >= 100:
            add(g, "total", tot, m, dec(o), dec(u), None, "espn")
    days = defaultdict(list)
    for g, r in info.items():
        days[frozenset(OLD_NAMES.get(x, x) for x in (r["home_team"], r["away_team"]))].append((dt.date.fromisoformat(r["gameday"]), g))
    for r in asb.raw():
        d = r["Date"].date() if isinstance(r["Date"], dt.datetime) else r["Date"]
        if not dt.date(2014, 8, 1) <= d <= dt.date(2025, 3, 1):
            continue
        venue = "Pinnacle" if d < dt.date(2018, 3, 1) else "bet365"
        h, a = (asb.TEAMS.get(r[f"{s} Team"]) or asb.OLD.get(r[f"{s} Team"]) for s in ("Home", "Away"))
        h, a = OLD_NAMES.get(h, h), OLD_NAMES.get(a, a)
        g = next((g for names in (frozenset((h, a)),) for day, g in days.get(names, []) if abs((day - d).days) <= 1), None)
        if g is None:
            continue
        home = OLD_NAMES.get(info[g]["home_team"], info[g]["home_team"]) == h
        s = "Home" if home else "Away"
        o = "Away" if home else "Home"
        line, hp, ap = (asb._f(r[k]) for k in (f"{s} Line Close", f"{s} Line Odds Close", f"{o} Line Odds Close"))
        if None not in (line, hp, ap):
            add(g, "spread", -line, venue, hp, ap, None, "asb")
        tot, over, under = (asb._f(r[f"Total Score {k}"]) for k in ("Close", "Over Close", "Under Close"))
        if None not in (tot, over, under):
            add(g, "total", tot, venue, over, under, None, "asb")
    now = {(r["home_team"], r["away_team"]): g for g, r in info.items() if r["season"] == 2026}
    for path in sorted(glob.glob(str(ROOT / "data/live/novig_books/*")), reverse=True):     # newest first: the last look before kickoff is kept
        try:
            mk = json.load(gzip.open(f"{path}/markets.json.gz"))
            ev = json.load(gzip.open(f"{path}/events.json.gz"))
            t = pricing_time(path)
        except (EOFError, FileNotFoundError):                            # the 2026-12-12 10:09 look was cut short when it was saved
            continue
        mk, ev = (list(x.values()) if isinstance(x, dict) else x for x in (mk, ev))
        names = {e["eventId"]: tuple(TEAMS.get(x) for x in e["description"].split(" @ ")) for e in ev if " @ " in e.get("description", "")}
        for m in mk:
            if m["marketType"] not in ("SPREAD", "TOTAL") or m["status"] != "OPEN" or m["startsTs"] / 1000 <= t.timestamp() or len(m["outcomes"]) != 2:
                continue
            a, h = names.get(m["eventId"], (None, None))
            g = now.get((h, a))
            bids = [x.get("bid") or {} for x in m["outcomes"]]
            if g is None or any(not b.get("price") or b["qty"] < MIN_QTY for b in bids):
                continue
            cost = []
            for b in reversed(bids):                                     # buying a side fills the other side's resting bids
                p = 1 - Fraction(b["price"])
                cost.append(float(p + pricing.taker_fee(m["fee"], p, live=False, at=t)))
            first = m["outcomes"][0]["name"]
            if m["marketType"] == "TOTAL":
                over, line = first.startswith("Over"), float(m["strike"])
                add(g, "total", line, "Novig", *(1 / c for c in (cost if over else cost[::-1])), t, "novig")
            else:
                team, num = first.rsplit(" ", 1)
                team = FIX.get(team, team)
                if team not in (h, a):
                    raise ValueError(f"unknown team {team} in {m['description']}")
                line = -float(num) if team == h else float(num)
                add(g, "spread", line, "Novig", *(1 / c for c in (cost if team == h else cost[::-1])), t, "novig")
    q = pl.DataFrame(rows, schema=["season", "week", "game_id", "player_id", "market", "line", "venue", "over", "under", "t", "src"], orient="row",
                     schema_overrides={"t": pl.Datetime("us", "UTC")})
    mid = pl.col("line").filter(pl.col("src") != "novig").median().over("game_id", "market")
    bad = q.filter((pl.col("line") - mid).abs() > OFF, pl.col("src") != "novig")
    q = q.filter(((pl.col("line") - mid).abs() <= OFF) | mid.is_null())
    q.write_parquet(CACHE / "game_quotes.parquet")
    print("price makers:", {f"{e[0]}-{e[1]}": sorted({m for (x, _), m in who.items() if x == e}) for e in ERAS})
    print("dropped, more than 3 points from the game's middle line:", bad.height)
    print(q.filter(pl.col("src") != "novig").group_by("season", "market", "src").agg(pl.len(), pl.col("game_id").n_unique().alias("games")).sort("season", "market", "src").write_csv())
    print(q.filter(pl.col("src") == "novig").group_by("market").agg(pl.len(), pl.col("game_id").n_unique()).write_csv())
    return 0


def pricing_time(path: str) -> dt.datetime:
    s = json.load(open(f"{path}/summary.json"))
    return dt.datetime.fromisoformat(s["catalog_fetched_utc"].replace("Z", "+00:00"))


OLD_NAMES = {"STL": "LA", "SD": "LAC", "OAK": "LV", "LAR": "LA"}
FIX = {"LAR": "LA", "JAC": "JAX", "WSH": "WAS", "ARZ": "ARI", "BLT": "BAL", "CLV": "CLE", "HST": "HOU"}

if __name__ == "__main__":
    sys.exit(main())

"""Rule N1: DraftKings price vs Novig (docs/novig_dk_preregistration.md). When Novig's no-vig chance of a side is at least 3 points above
DraftKings' at the same line, bet that side at DraftKings' price. The same idea as E1 and E2 (scripts/sharp_soft.py), with Novig.

    python scripts/novig_dk_rule.py counts     # matched props and flagged sides per week; reads no result
    python scripts/novig_dk_rule.py interim    # descriptive: 2026 weeks 10-15 (look-back) and the test weeks so far
    python scripts/novig_dk_rule.py confirm    # once, after 2027 week 18
"""
from __future__ import annotations

import datetime as dt
import gzip
import json
import sys
from zoneinfo import ZoneInfo

import numpy as np
import polars as pl
from scipy.stats import t as student

from nflbet import config
from nflbet.engine import contracts as K, quotes as Q, registry
from nflbet.quant.odds import DEVIG, devig_over, implied
from nflbet.sources import parlay
from nflbet.sources.ids import TEAMS, game_key, norm_name

LIVE = config.ROOT / "data" / "live"
REPORT, VERDICT = config.ROOT / "docs" / "novig_dk_report.md", config.ROOT / "docs" / "novig_dk_verdict.md"
UTC, ET = dt.timezone.utc, ZoneInfo("America/New_York")
STAT = {"rec": ("receptions",), "rec_yds": ("receiving_yards",), "rush_yds": ("rushing_yards",), "rush_att": ("carries",),
        "pass_yds": ("passing_yards",), "pass_att": ("attempts",), "pass_cmp": ("completions",),
        "pass_rush_yds": ("passing_yards", "rushing_yards"), "rush_rec_yds": ("rushing_yards", "receiving_yards")}
STAT_COLS = sorted({c for cols in STAT.values() for c in cols})
GAP = 3.0                                   # points
SIZE = 2_000                                # contracts: $20 of payout, fillable on both sides
NOVIG_HOLD = (-0.02, 0.10)                  # Novig's two-side cost minus 1, before fees
APART = dt.timedelta(minutes=30)            # DraftKings' own update time vs the Novig book's fetch time
LEVEL = 0.025 / 4                           # one-sided; fourth venue tried for the same idea (Kalshi, ProphetX, BettorEdge, Novig)
MIN_BETS, MIN_WEEKS = 30, 5
LOOKBACK = [(2026, w) for w in range(10, 16)]
TEST = [(2026, w) for w in range(16, 19)] + [(2027, w) for w in range(1, 19)]


# ---------------------------------------------------------------- prices

def schedule(seasons) -> pl.DataFrame:
    import nflreadpy as nfl

    s = nfl.load_schedules(sorted(seasons)).filter(pl.col("game_type") == "REG")
    return s.select("season", "week", "game_id", "gameday", "gametime", "home_team", "away_team", "result")


def schedule_index(s: pl.DataFrame) -> dict:
    """(game key, Eastern date) -> (season, week, kickoff UTC)."""
    out = {}
    for r in s.iter_rows(named=True):
        k = dt.datetime.fromisoformat(f"{r['gameday']}T{r['gametime'] or '13:00'}").replace(tzinfo=ET).astimezone(UTC)
        out[(game_key(r["home_team"], r["away_team"]), r["gameday"])] = (r["season"], r["week"], k)
    return out


def find_game(idx: dict, game: str, start: dt.datetime):
    """The scheduled game of these two teams within a day of the start the venue lists, or None."""
    d = start.astimezone(ET).date()
    for off in (0, -1, 1):
        g = idx.get((game, (d + dt.timedelta(days=off)).isoformat()))
        if g:
            return g
    return None


def novig_quotes(snap: dict, idx: dict) -> list[dict]:
    """Two-sided Novig prices in the nine markets: the average cost of $20 of payout on each side, before fees."""
    by_type = registry.by_novig_type()
    events = {e["eventId"]: e for e in snap["events"]}
    cat, out = snap["summary"]["catalog_fetched_utc"], []
    for m in snap["markets"]:
        if m.get("marketType") not in by_type:
            continue
        c, _ = K.match_novig(m, events.get(m.get("eventId")), by_type)
        if c is None or c.market not in STAT or not c.starts_ms:
            continue
        book = snap["books"].get(m["marketId"])
        if not Q.fresh(book, m, cat)[0]:
            continue
        o, u = (Q.side_quote(book, m, c, s, SIZE) for s in ("Over", "Under"))
        if o["unfilled"] or u["unfilled"] or o["avg_cost"] is None or u["avg_cost"] is None:
            continue
        tot = o["avg_cost"] + u["avg_cost"]
        g = find_game(idx, c.game, dt.datetime.fromtimestamp(c.starts_ms / 1000, UTC))
        if g and NOVIG_HOLD[0] <= tot - 1 < NOVIG_HOLD[1]:
            out.append({"season": g[0], "week": g[1], "kick": g[2], "game": c.game, "nkey": c.player_key, "market": c.market, "line": float(c.line),
                        "novig_t": Q._utc(book["fetched_utc"]), "cost_o": o["avg_cost"], "cost_u": u["avg_cost"]})
    return out


def dk_quotes(raw: list, read_t: dt.datetime, idx: dict) -> list[dict]:
    """DraftKings' two-sided full-game prices of one download, timed by DraftKings' own last update (never later than the download)."""
    start = {}
    for r in raw:
        h, a = TEAMS.get(r.get("home_team")), TEAMS.get(r.get("away_team"))
        if h and a and r.get("commence_time"):
            start[game_key(h, a)] = dt.datetime.fromisoformat(r["commence_time"].replace("Z", "+00:00"))
    out = []
    for r in parlay.parse(raw).filter(pl.col("book") == "dk", pl.col("market").is_in(list(STAT))).iter_rows(named=True):
        g = find_game(idx, r["game"], start[r["game"]]) if r["game"] in start else None
        if g is None or not r["last_update"]:
            continue
        t = min(dt.datetime.fromisoformat(r["last_update"].replace("Z", "+00:00")).astimezone(UTC), read_t)
        out.append({"season": g[0], "week": g[1], "kick": g[2], "game": r["game"], "nkey": r["nkey"], "market": r["market"], "line": r["line"],
                    "dk_t": t, "read_t": read_t, "over": r["over"], "under": r["under"]})
    return out


def pair(dk: list[dict], nov: list[dict], apart: dt.timedelta = APART, method: str = "proportional") -> list[dict]:
    """One row per season, week, game, player, market and line: the latest DraftKings price before kickoff that has a Novig book on the same line,
    also before kickoff and no more than `apart` away in time (the closest such book). `method` removes the house cut from both prices."""
    books: dict = {}
    for n in nov:
        if n["novig_t"] < n["kick"]:
            books.setdefault((n["season"], n["week"], n["game"], n["nkey"], n["market"], n["line"]), []).append(n)
    best: dict = {}
    for d in dk:
        if d["dk_t"] >= d["kick"] or d["read_t"] >= d["kick"]:
            continue
        key = (d["season"], d["week"], d["game"], d["nkey"], d["market"], d["line"])
        near = [n for n in books.get(key, []) if abs(n["novig_t"] - d["dk_t"]) <= apart]
        if not near:
            continue
        n = min(near, key=lambda x: (abs(x["novig_t"] - d["dk_t"]), x["novig_t"]))
        if key not in best or (d["read_t"], d["dk_t"]) > (best[key]["read_t"], best[key]["dk_t"]):
            p_dk = devig_over(implied(d["over"]), implied(d["under"]), method)
            p_novig = devig_over(n["cost_o"], n["cost_u"], method)
            gap = round((p_novig - p_dk) * 100, 9)          # so that exactly 3 points is 3 under every method
            side = "over" if gap > 0 else "under"
            best[key] = {**d, "novig_t": n["novig_t"], "p_novig": p_novig, "p_dk": p_dk, "side": side, "gap": abs(gap), "odds": d[side]}
    return [best[k] for k in sorted(best)]


def load(idx: dict, since: dt.datetime = dt.datetime(2026, 11, 10, tzinfo=UTC)) -> tuple[list[dict], list[dict]]:
    """Every saved DraftKings and Novig price. A Novig folder whose books file is cut short is left out and named."""
    dk, nov = [], []
    for f in sorted((LIVE / "parlay").glob("*.json.gz")):
        t = dt.datetime.strptime(f.name[:14], "%Y%m%dT%H%MZ").replace(tzinfo=UTC)
        if t >= since:
            dk += dk_quotes(json.loads(gzip.open(f).read()), t, idx)
    for d in sorted((LIVE / "novig_books").iterdir()):
        if (d / "books.jsonl.gz").exists():
            try:
                nov += novig_quotes(Q.load(d), idx)
            except EOFError:
                print(f"left out, file cut short: {d.name}", file=sys.stderr)
    return dk, nov


def bets(pairs: list[dict]) -> list[dict]:
    return [r for r in pairs if r["gap"] >= GAP]


def closing(rows: list[dict], dk: list[dict], method: str) -> list[dict]:
    """Adds `clv` and `moved` to each bet, from DraftKings' last download before kickoff that has the player and stat, if it came after the one bet.
    Same line there: clv = fair chance of the side / break-even chance of the price taken - 1. Only another line there: clv is None and moved is
    +1 if the line moved the bet's way (up for an over), -1 if against it. No later download: both None."""
    last: dict = {}
    for d in dk:
        if d["read_t"] < d["kick"]:
            last.setdefault((d["season"], d["week"], d["game"], d["nkey"], d["market"]), {}).setdefault(d["read_t"], {})[d["line"]] = d
    out = []
    for r in rows:
        reads = last.get((r["season"], r["week"], r["game"], r["nkey"], r["market"]), {})
        t, clv, moved = max(reads, default=None), None, None
        if t and t > r["read_t"]:
            c = reads[t].get(r["line"])
            if c:
                p = devig_over(implied(c["over"]), implied(c["under"]), method)
                clv = (p if r["side"] == "over" else 1 - p) / implied(r["odds"]) - 1
            else:
                near = min(reads[t], key=lambda x: (abs(x - r["line"]), x))
                moved = 1 if (near > r["line"]) == (r["side"] == "over") else -1
        out.append({**r, "clv": clv, "moved": moved})
    return out


# ---------------------------------------------------------------- results

def grade(rows: list[dict], stats: pl.DataFrame, snaps: pl.DataFrame) -> list[dict]:
    """As E1 and E2: actual from player stats by normalized name and team; no stat row but offensive snaps = 0; neither = void (dropped).
    stats: season, week, team, nkey and STAT_COLS. snaps: season, week, team, nkey, only players with offensive snaps."""
    st: dict = {}
    for r in stats.iter_rows(named=True):
        st.setdefault((r["season"], r["week"], r["nkey"]), []).append(r)
    sn = {(r["season"], r["week"], r["nkey"], r["team"]) for r in snaps.iter_rows(named=True)}
    out = []
    for r in rows:
        teams, key = r["game"].split("|"), (r["season"], r["week"], r["nkey"])
        hit = [s for s in st.get(key, []) if s["team"] in teams]
        if len(hit) == 1:
            v = float(sum(hit[0][c] or 0 for c in STAT[r["market"]]))
        elif not hit and any((*key, t) in sn for t in teams):
            v = 0.0
        else:
            continue
        if v == r["line"]:
            continue
        won = (v > r["line"]) == (r["side"] == "over")
        out.append({**r, "actual": v, "won": won, "units": (r["odds"] / 100 if r["odds"] > 0 else 100 / -r["odds"]) if won else -1.0})
    return out


def results(seasons) -> tuple[pl.DataFrame, pl.DataFrame]:
    import nflreadpy as nfl

    key = pl.col("name").map_elements(norm_name, return_dtype=pl.Utf8).alias("nkey")
    st = nfl.load_player_stats(sorted(seasons)).filter(pl.col("season_type") == "REG").rename({"player_display_name": "name"})
    sn = nfl.load_snap_counts(sorted(seasons)).filter(pl.col("game_type") == "REG", pl.col("offense_snaps") > 0).rename({"player": "name"})
    return (st.with_columns(key).select("season", "week", "team", "nkey", *STAT_COLS), sn.with_columns(key).select("season", "week", "team", "nkey"))


def roi(g: list[dict], level: float = LEVEL) -> dict:
    """Return per unit bet and its range, one-sided `level` in each tail: weeks are the independent units (week-clustered standard error of
    total units / total bets, t distribution with weeks - 1 degrees of freedom)."""
    u = np.array([r["units"] for r in g])
    _, inv = np.unique([r["season"] * 100 + r["week"] for r in g], return_inverse=True)
    tot, cnt = np.bincount(inv, weights=u), np.bincount(inv).astype(float)
    out = {"bets": len(u), "weeks": len(tot), "won": float(np.mean([r["won"] for r in g])), "roi": float(u.mean()), "lo": -np.inf, "hi": np.inf,
           "p_win": 1.0, "p_lose": 1.0}
    if len(tot) > 1:
        se = np.sqrt(len(tot) / (len(tot) - 1) * np.sum((tot - u.mean() * cnt) ** 2)) / len(u)
        half = float(student.ppf(1 - level, len(tot) - 1) * se)
        z = out["roi"] / se if se > 0 else np.sign(out["roi"]) * np.inf
        out |= {"lo": out["roi"] - half, "hi": out["roi"] + half, "p_win": float(student.sf(z, len(tot) - 1)), "p_lose": float(student.cdf(z, len(tot) - 1))}
    return out


def verdicts(by: dict[str, dict]) -> dict[str, str]:
    """One verdict per house-cut method: Holm over the methods at LEVEL, separately for winning and losing. A method with too few bets or weeks
    cannot be judged but still counts in the correction."""
    enough = {m: r["bets"] >= MIN_BETS and r["weeks"] >= MIN_WEEKS for m, r in by.items()}
    out = {m: "NOT SHOWN" if enough[m] else "CANNOT BE JUDGED" for m in by}
    for tail, word in (("p_win", "PASS"), ("p_lose", "LOSES")):
        p = {m: r[tail] if enough[m] else 1.0 for m, r in by.items()}
        for i, m in enumerate(sorted(p, key=p.get)):
            if p[m] > LEVEL / (len(p) - i):
                break
            out[m] = word
    return out


def run(final: bool) -> int:
    s = schedule({y for y, _ in LOOKBACK + TEST if y <= dt.datetime.now(UTC).year})
    if final:
        done = {(r["season"], r["week"]) for r in s.iter_rows(named=True)} - {(r["season"], r["week"]) for r in s.filter(pl.col("result").is_null()).iter_rows(named=True)}
        if not set(TEST) <= done:
            raise SystemExit("confirm runs once, after every 2027 regular-season game is final")
        if VERDICT.exists():
            raise SystemExit("already judged")
    dk, nov = load(schedule_index(s))
    by = {m: closing(bets(pair(dk, nov, method=m)), dk, m) for m in DEVIG}
    stats, snaps = results({r["season"] for b in by.values() for r in b})
    L = [f"# Rule N1, DraftKings price vs Novig: {'confirm' if final else 'INTERIM (descriptive only)'}", "",
         "Rules: docs/novig_dk_preregistration.md. Range: weeks as the independent units, one-sided 0.025/4 in each tail, before "
         "Holm over the four house-cut methods.", "",
         "| Weeks | House-cut method | Bets | Weeks with bets | Won | Return per unit bet | Range |", "|---|---|---|---|---|---|---|"]
    judged = {}
    for name, weeks in (("2026 weeks 10-15 (look-back, never judged)", LOOKBACK), ("Test: 2026 weeks 16-18 and 2027 weeks 1-18", TEST)):
        for m in DEVIG:
            x = [r for r in grade(by[m], stats, snaps) if (r["season"], r["week"]) in weeks]
            r = roi(x) if x else {"bets": 0, "weeks": 0, "p_win": 1.0, "p_lose": 1.0}
            L.append(f"| {name} | {m} | {r['bets']} | {r['weeks']} | {r['won']:.1%} | {r['roi']:+.1%} | {r['lo']:+.1%} to {r['hi']:+.1%} |" if r["weeks"] > 1
                     else f"| {name} | {m} | {r['bets']} | {r['weeks']} | | | |")
            if weeks is TEST:
                judged[m] = r
    L += ["", "**Reported, not judged.** \"Novig seen first\" keeps the bets whose Novig price was read before DraftKings' prices were downloaded. "
          "Closing-line value compares the price taken with DraftKings' last saved price on the same line, when that line was still the one offered; otherwise the line's move is counted.", "",
          "| Weeks | House-cut method | Novig seen first: bets | Return | Later price, same line | Closing-line value | Line moved the bet's way | against it |", "|---|---|---|---|---|---|---|---|"]
    for name, weeks in (("2026 weeks 10-15", LOOKBACK), ("Test weeks", TEST)):
        for m in DEVIG:
            here = [r for r in by[m] if (r["season"], r["week"]) in weeks]
            first = grade([r for r in here if r["novig_t"] <= r["read_t"]], stats, snaps)
            clv = [r["clv"] for r in here if r["clv"] is not None]
            L.append(f"| {name} | {m} | {len(first)} | {f'{np.mean([r["units"] for r in first]):+.1%}' if first else ''} | {len(clv)} | {f'{np.mean(clv):+.1%}' if clv else ''} | "
                     f"{sum(r['moved'] == 1 for r in here)} | {sum(r['moved'] == -1 for r in here)} |")
    if final:
        L += ["", *(f"**{m}: {v}**  " for m, v in verdicts(judged).items())]
    (VERDICT if final else REPORT).write_text("\n".join(L) + "\n")
    print("\n".join(L))
    return 0


def counts() -> int:
    s = schedule({2026})
    dk, nov = load(schedule_index(s))
    for mins in (15, 30, 60):
        by = {m: pair(dk, nov, dt.timedelta(minutes=mins), m) for m in DEVIG}
        print(f"within {mins} minutes, sides flagged:", {m: len(bets(p)) for m, p in by.items()})
        p = by["proportional"]
        d = pl.DataFrame([{"week": r["week"], "matched": 1, "flag": int(r["gap"] >= GAP), "over": int(r["gap"] >= GAP and r["side"] == "over"),
                           "before": (r["kick"] - r["read_t"]).total_seconds() / 60} for r in p])
        print(d.group_by("week").agg(pl.sum("matched"), pl.sum("flag"), pl.sum("over"), pl.median("before")).sort("week"))
    return 0


if __name__ == "__main__":
    sys.exit({"counts": counts, "interim": lambda: run(False), "confirm": lambda: run(True)}[sys.argv[1]]())

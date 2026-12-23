"""N1: DraftKings price vs Novig (docs/novig_dk_preregistration.md, Amendment 2). Judged: does Novig's price say anything about the result beyond
DraftKings' own price, over every prop both have at the same line? Reported beside it: the bets of the first version's rule (Novig's fair chance of a
side at least 3 points above DraftKings', bet at DraftKings), taken at the first gap a bettor could have seen.

    python scripts/novig_dk_rule.py counts     # matched props and flagged sides per week; reads no result
    python scripts/novig_dk_rule.py power      # made-up results on the saved prices; reads no result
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

from nflbet import config
from nflbet.engine import contracts as K, quotes as Q, registry
from nflbet.quant import line_test as LT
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
MIN_PROPS, MIN_WEEKS = 1_000, 5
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


def looks(dk: list[dict], nov: list[dict], apart: dt.timedelta = APART) -> dict:
    """Every look a bettor could have had, by prop (season, week, game, player, stat, line), in time order: a DraftKings download and the closest
    Novig book on the same line that was read before that download, at most `apart` from DraftKings' own update time, all before kickoff."""
    books: dict = {}
    for n in nov:
        if n["novig_t"] < n["kick"]:
            books.setdefault((n["season"], n["week"], n["game"], n["nkey"], n["market"], n["line"]), []).append(n)
    out: dict = {}
    for d in sorted(dk, key=lambda x: (x["read_t"], x["dk_t"])):
        if d["read_t"] >= d["kick"]:
            continue
        key = (d["season"], d["week"], d["game"], d["nkey"], d["market"], d["line"])
        near = [n for n in books.get(key, []) if abs(n["novig_t"] - d["dk_t"]) <= apart and n["novig_t"] <= d["read_t"]]
        if near:
            n = min(near, key=lambda x: (abs(x["novig_t"] - d["dk_t"]), x["novig_t"]))
            out.setdefault(key, []).append({**d, "novig_t": n["novig_t"], "cost_o": n["cost_o"], "cost_u": n["cost_u"]})
    return out


def priced(r: dict, method: str) -> dict:
    """Both fair chances of the over by one house-cut method, and the side Novig likes more."""
    p_dk, p_novig = devig_over(implied(r["over"]), implied(r["under"]), method), devig_over(r["cost_o"], r["cost_u"], method)
    gap = round((p_novig - p_dk) * 100, 9)          # so that exactly 3 points is 3 under every method
    side = "over" if gap > 0 else "under"
    return {**r, "p_novig": p_novig, "p_dk": p_dk, "side": side, "gap": abs(gap), "odds": r[side]}


def last_looks(seen: dict, method: str) -> list[dict]:
    """One row per prop: the last look before kickoff."""
    return [priced(seen[k][-1], method) for k in sorted(seen)]


def bets(seen: dict, method: str) -> list[dict]:
    """One bet per prop: the first look whose gap is at least GAP."""
    out = []
    for k in sorted(seen):
        hit = next((r for r in (priced(x, method) for x in seen[k]) if r["gap"] >= GAP), None)
        if hit:
            out.append(hit)
    return out


def download_time(name: str) -> dt.datetime:
    """From the file name: to the minute in data/live/parlay/, to the second in data/live/parlay_after_novig/ (Amendment 3)."""
    stamp = name.split("Z")[0]
    return dt.datetime.strptime(stamp, "%Y%m%dT%H%M%S" if len(stamp) == 15 else "%Y%m%dT%H%M").replace(tzinfo=UTC)


def load(idx: dict, since: dt.datetime = dt.datetime(2026, 11, 10, tzinfo=UTC)) -> tuple[list[dict], list[dict]]:
    """Every saved DraftKings and Novig price. A Novig folder whose books file is cut short is left out and named."""
    dk, nov = [], []
    for f in [*sorted((LIVE / "parlay").glob("*.json.gz")), *sorted((LIVE / "parlay_after_novig").glob("*.json.gz"))]:
        t = download_time(f.name)
        if t >= since:
            dk += dk_quotes(json.loads(gzip.open(f).read()), t, idx)
    for d in sorted((LIVE / "novig_books").iterdir()):
        if (d / "books.jsonl.gz").exists():
            try:
                nov += novig_quotes(Q.load(d), idx)
            except EOFError:
                print(f"left out, file cut short: {d.name}", file=sys.stderr)
    return dk, nov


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


def intercepts(stat: np.ndarray) -> np.ndarray:
    """One intercept per stat; stats with under 50 props share the one of the smallest stat that has 50."""
    names, n = np.unique(stat, return_counts=True)
    big = [m for _, m in sorted(zip(n, names)) if n[names == m][0] >= 50]
    return np.where(np.isin(stat, big), stat, big[0] if big else "all")


def regression(rows: list[dict]) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Controls (`intercepts`, one slope on DraftKings' log-odds), Novig's log-odds minus DraftKings', the over result, the week, the weeks."""
    p, q = np.array([r["p_dk"] for r in rows]), np.array([r["p_novig"] for r in rows])
    week = np.array([r["season"] * 100 + r["week"] for r in rows])
    return (LT.controls(p, intercepts(np.array([r["market"] for r in rows])), own_slope=False), LT.logit(q) - LT.logit(p),
            np.array([float(r["won"] == (r["side"] == "over")) for r in rows]), week, np.unique(week))


def novig_adds(by: dict[str, list[dict]]) -> dict:
    """The judged test. by: house-cut method -> graded last looks. A prop counts only where every method graded it (they always share the props)."""
    out = {}
    for m, rows in by.items():
        r = {"props": len(rows), "weeks": len({(x["season"], x["week"]) for x in rows}), "c": None, "p": 1.0}
        if r["weeks"] > 1 and len(rows) >= 100:
            Z, v, y, week, weeks = regression(rows)
            r |= {"c": LT.weight(Z, v, y), "p": float(LT.p_value(LT.week_scores(Z, v, y, week, weeks)))}
        out[m] = r
    return out


def verdict(res: dict) -> str:
    if min(r["props"] for r in res.values()) < MIN_PROPS or min(r["weeks"] for r in res.values()) < MIN_WEEKS:
        return "CANNOT BE JUDGED"
    return "NOVIG ADDS TO DRAFTKINGS' PRICE" if max(r["p"] for r in res.values()) <= LEVEL else "NOT SHOWN"


def under_return(rows: list[dict]) -> float:
    """Return per unit from betting the under on the same props at the same DraftKings prices."""
    return float(np.mean([(r["under"] / 100 if r["under"] > 0 else 100 / -r["under"]) if r["won"] == (r["side"] == "under") else -1.0 for r in rows]))


def run(final: bool) -> int:
    s = schedule({y for y, _ in LOOKBACK + TEST if y <= dt.datetime.now(UTC).year})
    if final:
        done = {(r["season"], r["week"]) for r in s.iter_rows(named=True)} - {(r["season"], r["week"]) for r in s.filter(pl.col("result").is_null()).iter_rows(named=True)}
        if not set(TEST) <= done:
            raise SystemExit("confirm runs once, after every 2027 regular-season game is final")
        if VERDICT.exists():
            raise SystemExit("already judged")
    dk, nov = load(schedule_index(s))
    seen = looks(dk, nov)
    stats, snaps = results({k[0] for k in seen})
    every = {m: grade(last_looks(seen, m), stats, snaps) for m in DEVIG}
    flagged = {m: closing(bets(seen, m), dk, m) for m in DEVIG}
    won = {m: grade(flagged[m], stats, snaps) for m in DEVIG}
    spans = (("2026 weeks 10-15 (look-back, never judged)", LOOKBACK), ("Test: 2026 weeks 16-18 and 2027 weeks 1-18", TEST))
    within = lambda rows, weeks: [r for r in rows if (r["season"], r["week"]) in weeks]
    L = [f"# N1, DraftKings price vs Novig: {'confirm' if final else 'INTERIM (descriptive only)'}", "",
         "Rules: docs/novig_dk_preregistration.md, Amendment 2. Weight: how much of Novig's difference from DraftKings shows up in results (0 = none, 1 = all).",
         f"Judged on the largest p-value of the four house-cut methods against {LEVEL}.", "",
         "| Weeks | House-cut method | Props | Weeks | Weight on Novig | p (one-sided) |", "|---|---|---|---|---|---|"]
    for name, weeks in spans:
        res = novig_adds({m: within(every[m], weeks) for m in DEVIG})
        L += [f"| {name} | {m} | {r['props']} | {r['weeks']} | {'' if r['c'] is None else format(r['c'], '+.2f')} | {'' if r['c'] is None else format(r['p'], '.4f')} |"
              for m, r in res.items()]
    if final:
        L += ["", f"**Verdict: {verdict(res)}**"]
    L += ["", "**Reported, not judged: betting the gaps of 3+ points.** First gap a bettor could have seen, 1 unit at DraftKings. \"Under on the same props\" is the "
          "return from ignoring Novig and betting every one of those props under. \"If Novig is exactly right\" is what the bets would return on average.", "",
          "| Weeks | House-cut method | Bets | Unders | Won | Return | Under on the same props | If Novig is exactly right |", "|---|---|---|---|---|---|---|---|"]
    for name, weeks in spans:
        for m in DEVIG:
            x = within(won[m], weeks)
            L.append(f"| {name} | {m} | {len(x)} | {sum(r['side'] == 'under' for r in x)} | {np.mean([r['won'] for r in x]):.1%} | {np.mean([r['units'] for r in x]):+.1%} | "
                     f"{under_return(x):+.1%} | {np.mean([worth(r) for r in x]):+.1%} |" if x else f"| {name} | {m} | 0 | | | | | |")
    L += ["", "Closing-line value compares the price taken with DraftKings' last saved price on the same line, when that line was still the one offered; otherwise the "
          "line's move is counted.", "",
          "| Weeks | House-cut method | Later price, same line | Closing-line value | Line moved the bet's way | against it |", "|---|---|---|---|---|---|"]
    for name, weeks in spans:
        for m in DEVIG:
            here = within(flagged[m], weeks)
            clv = [r["clv"] for r in here if r["clv"] is not None]
            L.append(f"| {name} | {m} | {len(clv)} | {f'{np.mean(clv):+.1%}' if clv else ''} | {sum(r['moved'] == 1 for r in here)} | {sum(r['moved'] == -1 for r in here)} |")
    (VERDICT if final else REPORT).write_text("\n".join(L) + "\n")
    print("\n".join(L))
    return 0


def worth(r: dict) -> float:
    """Average return of the bet if Novig's fair chance is exactly right."""
    p = r["p_novig"] if r["side"] == "over" else 1 - r["p_novig"]
    return p / implied(r["odds"]) - 1


def counts() -> int:
    s = schedule({2026})
    dk, nov = load(schedule_index(s))
    for mins in (15, 30, 60):
        seen = looks(dk, nov, dt.timedelta(minutes=mins))
        by = {m: bets(seen, m) for m in DEVIG}
        print(f"within {mins} minutes: {len(seen)} props; sides flagged {({m: len(b) for m, b in by.items()})}")
        if mins == APART.seconds // 60:
            for name, rows in (("props", last_looks(seen, "proportional")), ("flagged, proportional", by["proportional"])):
                d = pl.DataFrame([{"week": r["week"], "stat": r["market"], "under": r["side"] == "under"} for r in rows])
                print(name, "by week", dict(sorted(d.group_by("week").len().rows())), "by stat", dict(sorted(d.group_by("stat").len().rows())), "Novig higher on the under", d["under"].sum())
            print("if Novig is exactly right, average return", {m: round(100 * float(np.mean([worth(r) for r in b])), 2) for m, b in by.items()})
    return 0


def power(sims: int = 400, n_weeks: int = 21) -> int:
    """How often the judged test passes when results are drawn with weight c on Novig's difference, props drawn from the saved ones."""
    seen = looks(*load(schedule_index(schedule({2026}))))
    by = {m: last_looks(seen, m) for m in DEVIG}
    x, d = (np.array([[f(r) for r in by[m]] for m in DEVIG]) for f in (lambda r: LT.logit(r["p_dk"]), lambda r: LT.logit(r["p_novig"]) - LT.logit(r["p_dk"])))
    stat, rng = np.array([r["market"] for r in by[DEVIG[0]]]), np.random.default_rng(0)
    print("saved props", len(stat), "sd of Novig minus DraftKings, log-odds", d.std(1).round(3))
    for n in (3000, 5000, 7000):
        for c in (0.0, 0.5, 1.0):
            hits = np.zeros(2)
            for _ in range(sims):
                i, week = rng.integers(0, len(stat), n), rng.integers(0, n_weeks, n)
                y = (rng.random(n) < LT.expit(x[0, i] + c * d[0, i])).astype(float)
                p = max(LT.p_value(LT.week_scores(LT.controls(LT.expit(x[k, i]), intercepts(stat[i]), False), d[k, i], y, week, np.arange(n_weeks))) for k in range(len(DEVIG)))
                hits += [p <= LEVEL, p <= 0.025]
            print(f"props {n}, true weight {c}: passes {hits[0] / sims:.0%}, at 0.025 {hits[1] / sims:.0%}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit({"counts": counts, "power": power, "interim": lambda: run(False), "confirm": lambda: run(True)}[sys.argv[1]]())

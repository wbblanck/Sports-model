"""Underdog line-gap test (docs/pickem_line_gap_preregistration.md): do Underdog legs whose line is better for the side than the
DK/FanDuel line by 5% or more return more than nothing at Underdog's own per-pick price? Pure functions plus snapshot reading; the
real run is scripts/pickem_gap_test.py. Written after the rules were committed and validated on synthetic data before any outcome was read."""
from __future__ import annotations

import datetime as dt
import gzip
import json
import math
import random
from pathlib import Path

from nflbet.sources import parlay as Pa
from nflbet.sources.ids import TEAMS, game_key, norm_name

GAP = 0.05                      # favourable gap, as a share of the book line (pre-registered)
BOOKS = {"draftkings", "fanduel"}


def snapshot_time(path: Path) -> dt.datetime:
    return dt.datetime.strptime(path.name.split("_")[0], "%Y%m%dT%H%MZ").replace(tzinfo=dt.timezone.utc)


def snapshot_week(path: Path) -> int:
    return int(path.name.split("_w")[-1].split(".")[0])


def favourable_gap(side: str, ud_line: float, book_line: float) -> float | None:
    """Share of the book line by which Underdog's line is better for the side (negative = worse); None if the book line is not above 0."""
    if book_line <= 0:
        return None
    return ((ud_line - book_line) if side == "under" else (book_line - ud_line)) / book_line


def legs_from_rows(rows: list, week: int, taken: dt.datetime) -> dict:
    """{(game, nkey, market, side): leg} for Underdog legs whose DK/FanDuel books all show one and the same line. Snapshot rows at or
    after the game's `commence_time` are skipped (a leg is only ever seen before kickoff)."""
    book_lines: dict = {}
    for r in rows:
        m = Pa.KEYS.get(r.get("market_key"))
        if r.get("bookmaker") in BOOKS and m and (r.get("period") or "FULL") == "FULL" and r.get("line") is not None and r.get("player"):
            h, a = TEAMS.get(r.get("home_team")), TEAMS.get(r.get("away_team"))
            if h and a:
                book_lines.setdefault((game_key(h, a), norm_name(r["player"]), m), set()).add(float(r["line"]))
    out = {}
    for r in rows:
        if r.get("bookmaker") != "underdog" or (r.get("period") or "FULL") != "FULL" or r.get("line") is None or not r.get("player"):
            continue
        m = Pa.PICKEM_KEYS["underdog"].get(r.get("market_key"))
        h, a = TEAMS.get(r.get("home_team")), TEAMS.get(r.get("away_team"))
        ko = r.get("commence_time")
        if not (m and h and a and ko) or taken >= dt.datetime.fromisoformat(ko.replace("Z", "+00:00")):
            continue
        key = (game_key(h, a), norm_name(r["player"]), m)
        bl = book_lines.get(key)
        for side in r.get("available_sides") or ("over", "under"):
            c = Pa.pickem_cost(r, side)
            if c is None:
                continue
            gap = favourable_gap(side, float(r["line"]), next(iter(bl))) if bl and len(bl) == 1 else None
            out[(*key, side)] = {"game": key[0], "home": h, "away": a, "player": r["player"], "market": m, "side": side, "week": week,
                                 "line": float(r["line"]), "cost": c, "book_line": next(iter(bl)) if bl and len(bl) == 1 else None,
                                 "gap": gap, "seen": taken.strftime("%Y-%m-%dT%H:%M:%SZ")}
    return out


def build_legs(snapshots: list[Path]) -> list[dict]:
    """One leg per (game, player, market, side): the last pre-kickoff snapshot in which the leg is eligible (Underdog leg priced and
    the DK/FanDuel line unanimous) replaces earlier ones. A leg never eligible is kept from its last snapshot with gap None."""
    legs: dict = {}
    for p in sorted(snapshots, key=snapshot_time):
        with gzip.open(p, "rt") as f:
            for k, leg in legs_from_rows(json.load(f), snapshot_week(p), snapshot_time(p)).items():
                if leg["gap"] is not None or legs.get(k, {}).get("gap") is None:
                    legs[k] = leg
    return list(legs.values())


def leg_return(side: str, line: float, cost: float, actual: float | None) -> float | None:
    """Per-pick return at the app's cost: win 1/cost - 1, loss -1, push 0; None when the player is void (no actual)."""
    if actual is None:
        return None
    if actual == line:
        return 0.0
    won = actual > line if side == "over" else actual < line
    return (1 / cost - 1) if won else -1.0


def boot_p(rets: list[float], games: list[str], reps: int = 10_000, seed: int = 0) -> float:
    """One-sided p that the mean return is not above 0: share of game-clustered bootstrap resamples with mean <= 0."""
    by: dict = {}
    for r, g in zip(rets, games):
        by.setdefault(g, []).append(r)
    cl = [(sum(v), len(v)) for v in by.values()]
    rng, k, below = random.Random(seed), len(cl), 0
    for _ in range(reps):
        s = n = 0
        for _ in range(k):
            a, b = cl[rng.randrange(k)]
            s += a; n += b
        below += (s / n if n else 0.0) <= 0
    return below / reps


def evaluate(legs: list[dict], reps: int = 10_000, seed: int = 0) -> dict:
    """Pre-registered statistic on graded legs: mean return, p, n, weeks, for legs with a favourable gap of GAP or more.
    `legs` need keys side, line, cost, gap, actual, game, week. Void legs (actual None) are dropped."""
    sel = [x for x in legs if x.get("gap") is not None and x["gap"] >= GAP and x.get("actual") is not None]
    rets = [leg_return(x["side"], x["line"], x["cost"], x["actual"]) for x in sel]
    n = len(sel)
    mean = sum(rets) / n if n else float("nan")
    p = boot_p(rets, [x["game"] for x in sel], reps, seed) if n else 1.0
    weeks = len({x["week"] for x in sel})
    return {"n": n, "weeks": weeks, "mean_return": mean, "p": p, "pass": bool(n >= 300 and weeks >= 4 and mean > 0 and p < 0.05)}

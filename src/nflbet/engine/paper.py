"""Engine paper fills at Novig (docs/engine/paper_rules.md; CLAUDE.md fifth exception). Paper only: no order is
placed and nothing here can place one. Reads an engine's P(over) and a recorded book's costs; writes a record.
"""
from __future__ import annotations

import datetime as dt

EDGE_MIN = 0.03          # $ per $1 of payout, frozen in the rules before any comparison
SIZE = 1_000             # contracts: $10 of payout
PAYOUT = SIZE / 100      # dollars paid on a win

# Amendment 2026-12-22 (docs/engine/paper_rules.md, Will's decision): from week 16 the live Engine B portfolio takes these two markets
# from Engine B-1.2. Every other market, Engine A and Test M are unchanged.
LIVE_B12_FROM_WEEK = 16
# The eight event and combined markets are recorded only for games that kick off after their rules reached main (PR #65), never for weeks
# 11-14 (docs/engine/paper_rules_events.md, "Which games").
EVENTS_FROM = dt.datetime(2026, 12, 18, 1, 47, 14, tzinfo=dt.timezone.utc)
EVENTS_FROM_WEEK = 15
LIVE_B12_MARKETS = ("pass_att", "pass_yds")


def portfolios(week: int, market: str) -> tuple[tuple[str, str], ...]:
    """(engine key written in the record, engine key in the forecast file) for one contract. Where B-1.2 is live, B-1.1's side is
    still written, as "B11": the Agreement tracker's B flag is frozen on B-1.1 (docs/agreement_rules.md) and reads that key. "B11" is
    in no total, table or tab."""
    if week >= LIVE_B12_FROM_WEEK and market in LIVE_B12_MARKETS:
        return ("A", "A"), ("B", "B12"), ("B11", "B")
    return ("A", "A"), ("B", "B")


def forecast_flags(week: int) -> list[str]:
    """Extra options for scripts/engine_forecast.py in a paper run of `week`."""
    return (["--events"] if week >= EVENTS_FROM_WEEK else []) + (["--live-b12"] if week >= LIVE_B12_FROM_WEEK else [])


def choose(over: dict, under: dict, p_over: float) -> dict | None:
    """over / under: quotes.side_quote rows at SIZE for one contract's book. Returns the fill or None.
    A side counts only if all SIZE contracts fill; the side with the larger edge is taken if edge >= EDGE_MIN."""
    best = None
    for q, p in ((over, p_over), (under, 1.0 - p_over)):
        if q is None or q.get("unfilled") != 0 or q.get("all_in") is None or q.get("size") != SIZE or p != p:
            continue
        edge = p - q["all_in"]
        if best is None or edge > best["edge"]:
            best = {"side": q["side"], "p": p, "all_in": q["all_in"], "edge": edge, "cost": q["all_in"] * PAYOUT}
    return best if best is not None and best["edge"] >= EDGE_MIN else None


def settle(side: str, line: float, y: int | None, cost: float) -> tuple[str, float]:
    """(result, profit in dollars). y None = the player did not play: void, cost returned."""
    if y is None:
        return "void", 0.0
    won = (y > line) if side == "Over" else (y < line)
    return ("win", PAYOUT - cost) if won else ("loss", -cost)

"""Novig's price from its public trades (Amendment 2 of docs/fair_price_preregistration.md). Research only: no pick list, no orders."""
from __future__ import annotations

import bisect
from collections import defaultdict

from nflbet.fairprice import core as F

NOT_BET = 99.0          # cost of a side nobody bet at that moment, so it can never be flagged
APART = 900             # seconds: prices this far apart share no trade


def price_rows(bets: list[tuple], min_stake=0.0):
    """bets: (time, 'Over'/'Under', price, dollars staked) of TAKER rows in one market, in time order.
    Yields (time, cost over, cost under, over price, under price) at each bet with both sides bet in the last 15 minutes."""
    last = {}
    for t, side, p, stake in bets:
        last[side] = (t, p)
        other = last.get("Under" if side == "Over" else "Over")
        if other is None or (t - other[0]).total_seconds() > F.WINDOW:
            continue
        o, u = (p, other[1]) if side == "Over" else (other[1], p)
        cost = p + F.fee_now(p) if stake >= min_stake else NOT_BET
        yield (t, cost, NOT_BET, o, u) if side == "Over" else (t, NOT_BET, cost, o, u)


def fill_store(store: F.Store, cat: dict, bets: dict, min_stake=0.0) -> None:
    """cat: marketId -> (game, player, market, line, ...); bets: marketId -> list for price_rows."""
    for mid, rows in bets.items():
        key, line = cat[mid][:3], cat[mid][3]
        for t, co, cu, o, u in price_rows(rows, min_stake):
            store.add_novig(key, line, t, co, cu, o, u)


def matched(store: F.Store, recipe: F.Recipe) -> dict:
    """(game, player, market) -> {line: [(time, fair P(over), Novig P(over))]} at every Novig price with a fair price."""
    out = defaultdict(dict)
    for (gid, nkey, market, line), rows in store.novig.items():
        key, got = (gid, nkey, market), []
        times = [store.times(v, key) for v in recipe.venues]
        for t, _, _, o, u in rows:                       # already in time order
            fresh = 0
            for ts in times:
                i = bisect.bisect_right(ts, t) - 1
                fresh += i >= 0 and (t - ts[i]).total_seconds() <= F.WINDOW
            if fresh < recipe.need:
                continue
            g = F.fair(store, recipe, key, line, t)
            if g:
                got.append((t, g[0], o / (o + u)))
        if got:
            out[key][line] = got
    return out


def thin(rows: list[tuple]) -> list[tuple]:
    """Rows at least 15 minutes apart, starting with the first."""
    out = []
    for r in rows:
        if not out or (r[0] - out[-1][0]).total_seconds() >= APART:
            out.append(r)
    return out


def g1_rows(store: F.Store, m: dict) -> list[dict]:
    """Gap at the first fair moment; move from the next price 15+ minutes later to the last, 15+ minutes after that."""
    rows = []
    for key, lines in m.items():
        best = None
        for line, got in lines.items():
            t, f, nv = got[0]
            later = [r for r in store.novig[(*key, line)] if (r[0] - t).total_seconds() >= APART]
            if not later or (later[-1][0] - later[0][0]).total_seconds() < APART:
                continue
            a, b = (r[3] / (r[3] + r[4]) for r in (later[0], later[-1]))
            cand = (abs(nv - .5), line, {"game_id": key[0], "week": store.week[key[0]], "market": key[2], "gap": f - nv, "clean": b - a, "same": b - nv,
                                         "hours": (later[-1][0] - t).total_seconds() / 3600})
            if best is None or cand[:2] < best[:2]:
                best = cand
        if best:
            rows.append(best[2])
    return rows


def offers(store: F.Store, recipe: F.Recipe, cat: dict, bets: dict, edge: float, ticks: list[float]) -> list[dict]:
    """One resting offer per player, market, side and game: the first sportsbook read with a fair price on a listed line."""
    listed = defaultdict(dict)
    for mid, c in cat.items():
        listed[c[:3]][c[3]] = mid
    out = []
    for key, lines in listed.items():
        for t in sorted({t for v in recipe.venues for t in store.times(v, key)}):
            got = [(abs(g[0] - .5), line, g[0]) for line in lines if (g := F.fair(store, recipe, key, line, t))]
            if not got:
                continue
            _, line, p_over = min(got)
            mid = lines[line]
            for side, oid in (("over", cat[mid][4]), ("under", cat[mid][5])):
                p = F.side_p(p_over, side)
                i = bisect.bisect_right(ticks, p - edge + 1e-9) - 1
                recent = [x[2] for x in bets.get(mid, ()) if x[1].lower() == side and 0 <= (t - x[0]).total_seconds() <= F.WINDOW]
                if i < 0 or (recent and recent[-1] <= ticks[i] + 1e-9):
                    continue
                out.append({"key": key, "game_id": key[0], "line": line, "t": t, "side": side, "price": ticks[i], "fair": p, "marketId": mid, "outcomeId": oid})
            break
    return out

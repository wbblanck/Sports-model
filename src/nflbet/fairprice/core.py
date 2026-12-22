"""Fair-price edge test (docs/fair_price_preregistration.md). Research only: no pick list, no orders.

A Novig prop price is compared with a fair price built from other venues' latest reads. Pure functions work on a
`Store`; loaders fill it from the repo's saved files. Game ids and kickoffs come from the nflverse schedule.
"""
from __future__ import annotations

import bisect
import datetime as dt
import glob
import gzip
import json
import math
import re
from collections import defaultdict
from dataclasses import dataclass, field, replace
from pathlib import Path
from statistics import NormalDist
from zoneinfo import ZoneInfo

import numpy as np
import polars as pl

from nflbet.engine import contracts as K, quotes as Q, registry
from nflbet.sources import parlay
from nflbet.sources.ids import TEAMS, game_key, norm_name

UTC = dt.timezone.utc
NORM = NormalDist()
SIX = ("pass_yds", "rush_yds", "rec_yds", "rec", "pass_att", "rush_att")
HOLD_LO, HOLD_HI = -0.02, 0.10
WINDOW = 900                      # seconds: how old a venue's read may be at the Novig book
CLOSE_MIN = 30                    # minutes before kickoff
THRESHOLD, CAP = 0.03, 0.14
SIZE = 1_000                      # contracts: $10 of payout


@dataclass(frozen=True)
class Recipe:
    name: str
    venues: tuple[str, ...] = ("dk", "fd", "pinn")
    need: int = 2
    method: str = "prop"          # how the house cut is removed: one of METHODS, or 'worst' (lowest of all, per side)
    weighted: bool = False        # by 1/hold and quote age


RECIPES = (
    Recipe("R1"),
    Recipe("R2", ("dk",), 1),
    Recipe("R3", ("dk", "fd"), 2),
    Recipe("R4", ("pinn",), 1),
    Recipe("R5", method="power"),
    Recipe("R6", weighted=True),
)
# Amendment 1: Will's four house-cut methods (R1 proportional, R5 power, R7 additive, R8 Shin) and three more
RECIPES_A1 = (*RECIPES, Recipe("R7", method="additive"), Recipe("R8", method="shin"), Recipe("R9", method="odds_ratio"),
              Recipe("R10", method="probit"), Recipe("R11", method="worst"))
METHODS = ("prop", "power", "additive", "shin", "odds_ratio", "probit")
FEE_NOW = 0.03                    # Novig's pregame taker fee since 2026-12-01: 0.03 x P x (1 - P) per $1 contract


@dataclass
class Store:
    kick: dict = field(default_factory=dict)        # game_id -> kickoff UTC
    week: dict = field(default_factory=dict)        # game_id -> NFL week
    # venue -> (game_id, nkey, market) -> {read time: {line: [(over_dec, under_dec), ...]}}
    reads: dict = field(default_factory=lambda: defaultdict(lambda: defaultdict(dict)))
    # (game_id, nkey, market, line) -> [(time, cost_over, cost_under, avg_over, avg_under)]
    novig: dict = field(default_factory=lambda: defaultdict(list))
    _times: dict = field(default_factory=dict)

    def add_read(self, venue, key, t, line=None, over_dec=None, under_dec=None):
        """Record that `venue` was read for `key` at `t`; keep the line only if its house cut passes the screen.
        A read with no usable line still counts, so an older price is not carried past it."""
        if t >= self.kick[key[0]]:
            return
        lines = self.reads[venue][key].setdefault(t, {})
        self._times.pop((venue, key), None)
        if line is None or not over_dec or not under_dec or over_dec <= 1 or under_dec <= 1:
            return
        if not HOLD_LO <= 1 / over_dec + 1 / under_dec - 1 < HOLD_HI:
            return
        lines.setdefault(float(line), []).append((float(over_dec), float(under_dec)))

    def add_novig(self, key, line, t, cost_o, cost_u, avg_o, avg_u):
        if t >= self.kick[key[0]] or not HOLD_LO <= avg_o + avg_u - 1 < HOLD_HI:
            return
        self.novig[(*key, float(line))].append((t, cost_o, cost_u, avg_o, avg_u))

    def times(self, venue, key):
        k = (venue, key)
        if k not in self._times:
            self._times[k] = sorted(self.reads.get(venue, {}).get(key, {}))
        return self._times[k]

    def latest(self, venue, key, t, window=WINDOW):
        """(read time, lines) of the venue's latest read at or before t and no more than `window` seconds before it."""
        ts = self.times(venue, key)
        i = bisect.bisect_right(ts, t) - 1
        if i < 0 or (t - ts[i]).total_seconds() > window:
            return None
        return ts[i], self.reads[venue][key][ts[i]]


# ---------------------------------------------------------------- prices

def devig(over_dec: float, under_dec: float, method: str = "prop") -> float:
    """Fair P(over) from two decimal prices."""
    a, b = 1 / over_dec, 1 / under_dec
    if method == "prop":
        return a / (a + b)
    if method == "additive":
        return min(max(a - (a + b - 1) / 2, 1e-6), 1 - 1e-6)
    if method == "probit":
        return NORM.cdf((NORM.inv_cdf(a) - NORM.inv_cdf(b)) / 2)
    if method == "shin":
        t = a + b
        if t <= 1:                            # Shin's share of insiders is 0 at best; nothing to remove
            return a / t
        def p(z, q):
            return (math.sqrt(z * z + 4 * (1 - z) * q * q / t) - z) / (2 * (1 - z))
        z = _root(lambda z: p(z, a) + p(z, b) - 1, 0.0, 0.5)
        return p(z, a)
    if method == "odds_ratio":
        def q(c, x):
            return x / (c + x - c * x)
        return q(_root(lambda c: q(c, a) + q(c, b) - 1, 0.01, 100.0), a)
    if method != "power":
        raise ValueError(method)
    return a ** _root(lambda k: a ** k + b ** k - 1, 0.01, 100.0)


def _root(f, lo: float, hi: float) -> float:
    """Where f, falling in its argument, crosses zero."""
    for _ in range(100):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) > 0 else (lo, mid)
    return (lo + hi) / 2


def venue_price(pairs: list, method: str) -> tuple[float, float]:
    p = sum(devig(o, u, method) for o, u in pairs) / len(pairs)
    hold = sum(1 / o + 1 / u - 1 for o, u in pairs) / len(pairs)
    return p, hold


def combine(parts: list, recipe: Recipe, at: dt.datetime) -> float:
    """parts: [(venue, p_over, hold, read time)]."""
    if not recipe.weighted:
        return sum(p for _, p, _, _ in parts) / len(parts)
    w = [1 / max(h, 0.01) * 0.5 ** ((at - t).total_seconds() / 600) for _, _, h, t in parts]
    return sum(wi * p for wi, (_, p, _, _) in zip(w, parts)) / sum(w)


def fair(store: Store, recipe: Recipe, key, line: float, at: dt.datetime, window=WINDOW, screen=False):
    """(fair P(over), venues used) from each venue's latest read, or None if fewer than `need` carry this line."""
    parts = []
    for v in recipe.venues:
        got = store.latest(v, key, at, window)
        if got is None or line not in got[1]:
            continue
        p, hold = venue_price(got[1][line], recipe.method)
        if screen and not 0.35 <= p <= 0.65:
            continue
        parts.append((v, p, hold, got[0]))
    if len(parts) < recipe.need:
        return None
    return combine(parts, recipe, at), tuple(v for v, *_ in parts)


def fair_sides(store: Store, recipe: Recipe, key, line, at, window=WINDOW, screen=False):
    """(fair P(over), fair P(under), venues used). They add to 1 except for the worst-case recipe."""
    if recipe.method != "worst":
        got = fair(store, recipe, key, line, at, window, screen)
        return None if got is None else (got[0], 1 - got[0], got[1])
    got = [fair(store, replace(recipe, method=m), key, line, at, window, screen) for m in METHODS]
    if any(g is None for g in got):
        return None
    return min(g[0] for g in got), min(1 - g[0] for g in got), got[0][1]


def side_p(p_over: float, side: str) -> float:
    return p_over if side == "over" else 1 - p_over


# ---------------------------------------------------------------- flags and closes

def flags(store: Store, recipe: Recipe, threshold=THRESHOLD, cap=CAP, window=WINDOW, screen=False):
    """(flagged, set aside): one row per game, player, market and side, at the first Novig book reaching `threshold`."""
    books = sorted(((t, key, co, cu, ao, au) for key, rows in store.novig.items() for t, co, cu, ao, au in rows),
                   key=lambda r: (r[0], r[1]))
    seen, out, aside = set(), [], []
    for t, (gid, nkey, market, line), co, cu, ao, au in books:
        got = fair_sides(store, recipe, (gid, nkey, market), line, t, window, screen)
        if got is None:
            continue
        p_o, p_u, used = got
        for side, cost, avg, p in (("over", co, ao, p_o), ("under", cu, au, p_u)):
            edge = p / cost - 1
            if edge < threshold or (gid, nkey, market, side) in seen:
                continue
            seen.add((gid, nkey, market, side))
            row = {"game_id": gid, "week": store.week[gid], "nkey": nkey, "market": market, "line": line, "side": side,
                   "flag_utc": t, "minutes_before": (store.kick[gid] - t).total_seconds() / 60, "cost": cost,
                   "novig_p": avg / (ao + au), "ref_p": p, "venues": "+".join(used), "edge": edge}
            (aside if edge > cap else out).append(row)
    return out, aside


def close_window(store: Store, gid: str, after: dt.datetime):
    kick = store.kick[gid]
    return max(kick - dt.timedelta(minutes=CLOSE_MIN), after + dt.timedelta(seconds=1)), kick


def close_read(store: Store, venue: str, key, after: dt.datetime):
    lo, kick = close_window(store, key[0], after)
    ts = store.times(venue, key)
    if not ts or not lo <= ts[-1] < kick:
        return None
    return ts[-1], store.reads[venue][key][ts[-1]]


def line_move(store: Store, row: dict) -> str:
    """For a flag with no close: which way the sportsbooks' line went by the close, seen from the flagged side."""
    key = (row["game_id"], row["nkey"], row["market"])
    lines = []
    for v in ("dk", "fd", "pinn"):
        got = close_read(store, v, key, row["flag_utc"])
        if got and got[1]:
            lines.append(min(got[1], key=lambda ln: abs(venue_price(got[1][ln], "prop")[0] - 0.5)))
    if not lines:
        return "no read"
    d = float(np.median(lines)) - row["line"]
    if d == 0:
        return "same line, a venue missing"
    return "for the side" if (d > 0) == (row["side"] == "over") else "against the side"


def add_closes(store: Store, recipe: Recipe, rows: list[dict]) -> list[dict]:
    for r in rows:
        key = (r["game_id"], r["nkey"], r["market"])
        parts = []
        for v in r["venues"].split("+"):
            got = close_read(store, v, key, r["flag_utc"])
            if got and r["line"] in got[1]:
                p, hold = venue_price(got[1][r["line"]], recipe.method)
                parts.append((v, p, hold, got[0]))
        complete = len(parts) == len(r["venues"].split("+"))
        r["close_p"] = side_p(combine(parts, recipe, max(x[3] for x in parts)), r["side"]) if complete else None
        r["clv"] = r["close_p"] / r["cost"] - 1 if complete else None
        lo, kick = close_window(store, r["game_id"], r["flag_utc"])
        late = [b for b in store.novig.get((*key, r["line"]), []) if lo <= b[0] < kick]
        nov = None
        if late:
            _, _, _, ao, au = max(late)
            nov = side_p(ao / (ao + au), r["side"])
        r["novig_close_p"] = nov
        if complete and nov is not None:
            r["ref_move"] = r["ref_p"] - r["close_p"]
            r["novig_move"] = nov - r["novig_p"]
            r["t2"] = r["novig_move"] - r["ref_move"]
        else:
            r["ref_move"] = r["novig_move"] = r["t2"] = None
        r["line_move"] = None if complete else line_move(store, r)
    return rows


# ---------------------------------------------------------------- statistics

def week_boot(values, weeks, n=10_000, seed=0) -> dict | None:
    """Mean with a week-block bootstrap: 95% interval and one-sided p for 'mean is above zero'."""
    if not len(values):
        return None
    by = defaultdict(list)
    for v, w in zip(values, weeks):
        by[w].append(v)
    s = np.array([sum(by[w]) for w in sorted(by)])
    c = np.array([len(by[w]) for w in sorted(by)])
    i = np.random.default_rng(seed).integers(0, len(s), (n, len(s)))
    m = s[i].sum(1) / c[i].sum(1)
    return {"n": len(values), "weeks": len(s), "mean": float(s.sum() / c.sum()), "lo": float(np.quantile(m, 0.025)),
            "hi": float(np.quantile(m, 0.975)), "p": float((1 + (m <= 0).sum()) / (n + 1))}


def diff_boot(values, weeks, liked, n=10_000, seed=0) -> dict | None:
    """mean(liked) - mean(rest), weeks resampled together."""
    wk = sorted(set(weeks))
    cell = np.zeros((len(wk), 4))                  # sum liked, n liked, sum rest, n rest
    for v, w, lk in zip(values, weeks, liked):
        j = wk.index(w)
        cell[j, 0 if lk else 2] += v
        cell[j, 1 if lk else 3] += 1
    tot = cell.sum(0)
    if not len(values) or tot[1] == 0 or tot[3] == 0:
        return None
    t = cell[np.random.default_rng(seed).integers(0, len(wk), (n, len(wk)))].sum(1)
    t = t[(t[:, 1] > 0) & (t[:, 3] > 0)]
    d = t[:, 0] / t[:, 1] - t[:, 2] / t[:, 3]
    return {"n": len(values), "liked": int(tot[1]), "weeks": len(wk), "mean": float(tot[0] / tot[1] - tot[2] / tot[3]),
            "lo": float(np.quantile(d, 0.025)), "hi": float(np.quantile(d, 0.975)),
            "p": float((1 + (d <= 0).sum()) / (len(d) + 1))}


def holm(pvals: dict, alpha=0.05) -> dict:
    out, alive = {}, True
    for i, (k, p) in enumerate(sorted(pvals.items(), key=lambda kv: kv[1])):
        alive = alive and p <= alpha / (len(pvals) - i)
        out[k] = alive
    return out


def log_loss(p: float, y: int) -> float:
    p = min(max(p, 1e-6), 1 - 1e-6)
    return -math.log(p if y else 1 - p)


# ---------------------------------------------------------------- recipe comparison

def common_moments(store: Store, venues: tuple[str, ...]) -> list[dict]:
    """One row per player, market and game: the latest moment before kickoff where every venue carries one same line.
    If several lines are common, the one whose first venue is closest to 50%."""
    keys = set(store.reads.get(venues[0], {}))
    for v in venues[1:]:
        keys &= set(store.reads.get(v, {}))
    out = []
    for key in sorted(keys):
        if key[2] not in SIX:
            continue
        for t in sorted({t for v in venues for t in store.times(v, key)}, reverse=True):
            got = [store.latest(v, key, t) for v in venues]
            if any(g is None for g in got):
                continue
            lines = set(got[0][1])
            for g in got[1:]:
                lines &= set(g[1])
            if lines:
                line = min(sorted(lines), key=lambda ln: abs(venue_price(got[0][1][ln], "prop")[0] - 0.5))
                out.append({"key": key, "line": line, "t": t, "week": store.week[key[0]]})
                break
    return out


def novig_near(store: Store, key, line, t, before_only=False) -> float | None:
    """Novig's no-vig P(over) from the book nearest to t within 15 minutes (only books at or before t if asked)."""
    near = [b for b in store.novig.get((*key, line), []) if abs((b[0] - t).total_seconds()) <= WINDOW
            and not (before_only and b[0] > t)]
    if not near:
        return None
    _, _, _, ao, au = min(near, key=lambda b: abs((b[0] - t).total_seconds()))
    return ao / (ao + au)


def close_target(store: Store, recipes) -> list[dict]:
    """For each player-market: the earliest moment (30+ minutes before kickoff) where DraftKings and FanDuel share a
    line that both still carry at the close; each recipe's miss against the close average of the two."""
    out = []
    keys = set(store.reads.get("dk", {})) & set(store.reads.get("fd", {}))
    ref = Recipe("close", ("dk", "fd"), 2)
    for key in sorted(keys):
        if key[2] not in SIX:
            continue
        kick = store.kick[key[0]]
        early_end = kick - dt.timedelta(minutes=CLOSE_MIN)
        closes = [close_read(store, v, key, early_end - dt.timedelta(seconds=1)) for v in ("dk", "fd")]
        if any(c is None for c in closes):
            continue
        found = None
        for t in sorted({t for v in ("dk", "fd") for t in store.times(v, key) if t < early_end}):
            for line in sorted(set(closes[0][1]) & set(closes[1][1])):
                if fair(store, ref, key, line, t):
                    found = (t, line)
                    break
            if found:
                break
        if not found:
            continue
        t, line = found
        target = sum(venue_price(c[1][line], "prop")[0] for c in closes) / 2
        row = {"week": store.week[key[0]]}
        for r in recipes:
            got = fair(store, r, key, line, t)
            row[r.name] = None if got is None else abs(got[0] - target)
        out.append(row)
    return out


# ---------------------------------------------------------------- loaders

def _ts(s: str) -> dt.datetime:
    t = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    return t.astimezone(UTC) if t.tzinfo else t.replace(tzinfo=UTC)


class Schedule:
    def __init__(self, sched: pl.DataFrame, weeks: tuple[int, int]):
        self.games = defaultdict(list)
        self.kick, self.week = {}, {}
        for r in sched.filter(pl.col("week").is_between(*weeks)).iter_rows(named=True):
            local = dt.datetime.fromisoformat(f"{r['gameday']}T{r['gametime']}").replace(tzinfo=ZoneInfo("America/New_York"))
            self.kick[r["game_id"]], self.week[r["game_id"]] = local.astimezone(UTC), r["week"]
            self.games[game_key(r["home_team"], r["away_team"])].append(r["game_id"])

    def game_id(self, pair: str, start: dt.datetime, days=3) -> str | None:
        """The one game of this team pair that kicks off within `days` days of the venue's start time."""
        near = [g for g in self.games.get(pair, []) if abs((self.kick[g] - start).total_seconds()) <= days * 86400]
        return near[0] if len(near) == 1 else None


def _amer_dec(a: float) -> float:
    return 1 + (a / 100 if a > 0 else 100 / -a)


def load_books(store: Store, sch: Schedule, root: Path, real_times=False, close_file=True) -> None:
    """DraftKings, FanDuel and Pinnacle reads from every saved prop file. real_times: time a ParlayAPI price by its own
    `last_update` (Amendment 1), not by the download. close_file: use books_2026.csv, which saved no price time."""
    for f in sorted(glob.glob(str(root / "data/live/parlay/*.json.gz"))):
        t = dt.datetime.strptime(Path(f).name[:14], "%Y%m%dT%H%MZ").replace(tzinfo=UTC)
        for r in json.load(gzip.open(f, "rt")):
            v, m = parlay.BOOKS.get(r.get("bookmaker")), parlay.KEYS.get(r.get("market_key"))
            h, a = TEAMS.get(r.get("home_team")), TEAMS.get(r.get("away_team"))
            if not (v in ("dk", "fd") and m in SIX and h and a and r.get("player") and r.get("commence_time")):
                continue
            if (r.get("period") or "FULL") != "FULL":
                continue
            gid = sch.game_id(game_key(h, a), _ts(r["commence_time"]))
            if gid is None:
                continue
            o, u = r.get("over_price"), r.get("under_price")
            two = r.get("line") is not None and o and u
            at = min(_ts(r["last_update"]), t) if real_times and r.get("last_update") else t
            if real_times and not r.get("last_update"):
                continue
            store.add_read(v, (gid, norm_name(r["player"]), m), at, r["line"] if two else None,
                           _amer_dec(o) if two else None, _amer_dec(u) if two else None)
    close = root / "data/live/close"
    for name, venue in (("books_2026.csv", None), ("pinnacle_runs_2026.csv", "pinn"), ("pinnacle_2026.csv", "pinn")):
        for r in pl.read_csv(close / name, infer_schema_length=None).iter_rows(named=True):
            v = venue or r["source"]
            if v not in ("dk", "fd", "pinn") or r["market"] not in SIX or (venue is None and not close_file):
                continue
            gid = sch.game_id(r["game"], _ts(r["kickoff"]))
            if gid:
                store.add_read(v, (gid, r["nkey"], r["market"]), _ts(r["snap_utc"]), r["line"], r["over_dec"], r["under_dec"])
    load_radar(store, sch, root / "data/pinnacle/radar/tidy/specials.csv.gz")


RADAR_UNITS = {"Passing Yards": "pass_yds", "Rushing Yards": "rush_yds", "Receiving Yards": "rec_yds",
               "Receptions": "rec", "Passing Attempts": "pass_att", "Pass Attempts": "pass_att",
               "Rushing Attempts": "rush_att", "Carries": "rush_att"}


def load_radar(store: Store, sch: Schedule, path: Path) -> None:
    rad = pl.read_csv(path, infer_schema_length=0).filter(
        (pl.col("category") == "Player Props") & (pl.col("mkt_type") == "total"))
    pairs = defaultdict(dict)
    for r in rad.iter_rows(named=True):
        m = RADAR_UNITS.get(r["units"])
        mt = re.match(r"^(.*?)\s+Total\s+" + re.escape(str(r["units"])) + r"\s*$", r["special"] or "")
        h, a = TEAMS.get(r["home"]), TEAMS.get(r["away"])
        if m and mt and h and a and r["points"]:
            k = (game_key(h, a), r["starts"], norm_name(mt.group(1)), m, float(r["points"]), r["t"])
            pairs[k][r["outcome"].lower()] = float(r["price"])
    for (pair, start, nkey, m, line, t), px in pairs.items():
        gid = sch.game_id(pair, _ts(start))
        if gid and "over" in px and "under" in px:
            at = dt.datetime.strptime(t, "%Y%m%dT%H%M%SZ").replace(tzinfo=UTC)
            store.add_read("pinn", (gid, nkey, m), at, line, px["over"], px["under"])


def novig_snapshots(root: Path):
    for d in sorted(glob.glob(str(root / "data/live/novig_books/*"))):
        if Path(d, "summary.json").exists():
            yield Q.load(Path(d))


def main_line(points: list[tuple[float, float]]) -> float | None:
    """points: (strike, P) with P rising in strike. The strike where P crosses 50%, interpolated."""
    pts = sorted(points)
    for (x0, p0), (x1, p1) in zip(pts, pts[1:]):
        if p0 <= 0.5 <= p1 and p1 > p0:
            return x0 + (0.5 - p0) * (x1 - x0) / (p1 - p0)
    return None


def implied_points(snap: dict, sch: Schedule) -> dict:
    """game_id -> {home team: points, away team: points} from Novig's main spread and total in one snapshot.
    The recorder saves no order books for game lines, so prices are the catalog's best bids: P(A) is halfway between
    A's bid and 1 - the other side's bid. The market's description and strike belong to the home team."""
    events = {e["eventId"]: e for e in snap["events"]}
    spread, total, teams = defaultdict(list), defaultdict(list), {}
    for m in snap["markets"]:
        kind = m.get("marketType")
        if kind not in ("SPREAD", "TOTAL") or m.get("status") != "OPEN" or len(m.get("outcomes") or []) != 2:
            continue
        ev = events.get(m.get("eventId"))
        if not ev or " @ " not in ev.get("description", ""):
            continue
        away, home = (TEAMS.get(x.strip()) for x in ev["description"].split(" @ "))
        if not (away and home) or not m.get("startsTs"):
            continue
        gid = sch.game_id(game_key(home, away), dt.datetime.fromtimestamp(m["startsTs"] / 1000, UTC))
        if kind == "SPREAD":
            first = [o for o in m["outcomes"] if o.get("name") == m.get("description")]
        else:
            first = [o for o in m["outcomes"] if str(o.get("name", "")).startswith("Over ")]
        if gid is None or len(first) != 1:
            continue
        other = next(o for o in m["outcomes"] if o is not first[0])
        if not (first[0].get("bid") and other.get("bid")):
            continue
        a, b = float(first[0]["bid"]["price"]), float(other["bid"]["price"])
        if not HOLD_LO <= 1 - a - b < HOLD_HI:
            continue
        p = (a + 1 - b) / 2
        teams[gid] = (home, away)
        if kind == "SPREAD":
            spread[gid].append((float(m["strike"]), p))           # P(home covers) rises with the home handicap
        else:
            total[gid].append((float(m["strike"]), 1 - p))        # P(under) rises with the strike
    out = {}
    for gid, (home, away) in teams.items():
        h, t = main_line(spread.get(gid, [])), main_line(total.get(gid, []))
        if h is not None and t is not None:
            out[gid] = {home: t / 2 - h / 2, away: t / 2 + h / 2}
    return out


def fee_now(avg: float) -> float:
    return FEE_NOW * avg * (1 - avg)


def load_open_markets(store: Store, sch: Schedule, root: Path) -> None:
    """Kalshi, ProphetX and BettorEdge prices, used only as closes that did not create a flag (Amendment 1)."""
    for f in sorted(glob.glob(str(root / "data/live/openmarkets/*.csv.gz"))):
        t = dt.datetime.strptime(Path(f).name[:14], "%Y%m%dT%H%MZ").replace(tzinfo=UTC)
        for r in pl.read_csv(f, infer_schema_length=None).iter_rows(named=True):
            gid = sch.game_id(r["game"], t, days=8) if r["market"] in SIX else None
            if gid and r["p_over"] and r["p_under"] and 0 < r["p_over"] < 1 and 0 < r["p_under"] < 1:
                store.add_read(r["venue"], (gid, r["nkey"], r["market"]), t, r["line"], 1 / r["p_over"], 1 / r["p_under"])


def load_novig(store: Store, sch: Schedule, snap: dict, same_fee=False, extra: list | None = None) -> None:
    """same_fee: charge today's pregame fee in every week. extra: also collect ids and best resting bids per book."""
    by_type = registry.by_novig_type()
    events = {e["eventId"]: e for e in snap["events"]}
    cat = snap["summary"]["catalog_fetched_utc"]
    for m in snap["markets"]:
        if m.get("marketType") not in by_type:
            continue
        c, _ = K.match_novig(m, events.get(m.get("eventId")), by_type)
        if c is None or c.market not in SIX or not c.starts_ms:
            continue
        book = snap["books"].get(m["marketId"])
        if not Q.fresh(book, m, cat)[0]:
            continue
        o, u = (Q.side_quote(book, m, c, s, SIZE) for s in ("Over", "Under"))
        if o["unfilled"] or u["unfilled"] or o["all_in"] is None or u["all_in"] is None:
            continue
        gid = sch.game_id(c.game, dt.datetime.fromtimestamp(c.starts_ms / 1000, UTC))
        if gid:
            co, cu = ((x["avg_cost"] + fee_now(x["avg_cost"]) if same_fee else x["all_in"]) for x in (o, u))
            at = Q._utc(book["fetched_utc"])
            store.add_novig((gid, c.player_key, c.market), float(c.line), at, co, cu, o["avg_cost"], u["avg_cost"])
            if extra is not None:
                best = [max((float(x["price"]) for x in book["orders"].get(i) or []), default=None) for i in (c.over_id, c.under_id)]
                extra.append({"key": (gid, c.player_key, c.market), "line": float(c.line), "t": at, "marketId": m["marketId"],
                              "over_id": c.over_id, "under_id": c.under_id, "bid_over": best[0], "bid_under": best[1]})

"""Agreement tracker (docs/agreement_rules.md; CLAUDE.md seventh exception). Record only, unvalidated, no orders, no stakes.

Joins the sides that five existing trackers already recorded (props mix, Engine A, Engine B, outliers) plus the TabPFN
side rule frozen in the rules file, on the exact contract (game, player, stat, line, side), and grades each group on
closing-line value against Pinnacle's no-vig close. Pure functions where possible: the loaders read committed files,
nothing here fetches a price or a forecast.

Never guessed: a player is matched by full normalized name, else last name + first initial, among the game's two teams,
and a tie or a miss is left unmatched and counted.
"""
from __future__ import annotations

import datetime as dt
import math
import re
from zoneinfo import ZoneInfo

import numpy as np
import polars as pl

from nflbet.quant.odds import implied
from nflbet.sources.ids import TEAM_FIX, TEAMS, game_key, last_name, norm_name, same_first

SOURCES = ("M", "A", "B", "T", "O")          # props mix, Engine A, Engine B, TabPFN rule, outliers
SAMPLE_START = "2026-12-06T00:00:00Z"        # games kicking off at or after this are the pre-registered sample
B12_FROM_WEEK, B12_MARKETS = 16, ("pass_att", "pass_yds")   # live paper record on B-1.2 (engine.paper; this layer may not import it)
FIRST_WEEK = 11                              # earlier weeks are not in the ledger at all
T_EDGE_MIN = 0.03                            # TabPFN rule: model EV at the best DK/FD price (T1's cutoff, untuned)
CLOSE_MAX_LEAD_MIN = 30.0                    # a close counts only if its quote is at most this long before kickoff
HOLD_MAX = 0.10                              # Pinnacle two-way hold screen
MIN_ARM, MIN_WEEKS = 30, 5                   # the one look: CLV rows per arm, weeks with rows in the agree arm
HOLM_ALPHA = 0.025                           # family one-sided level
BOOT_REPS, BOOT_SEED = 10_000, 7

# market key -> nflverse player-week columns summed
MARKET_COLS = {"rec": ("receptions",), "rec_yds": ("receiving_yards",), "rush_yds": ("rushing_yards",),
               "rush_att": ("carries",), "pass_att": ("attempts",), "pass_yds": ("passing_yards",),
               "pass_cmp": ("completions",), "td": ("rushing_tds", "receiving_tds"), "int": ("passing_interceptions",),
               "pass_td": ("passing_tds",), "pass_rush_yds": ("passing_yards", "rushing_yards"),
               "rush_rec_yds": ("rushing_yards", "receiving_yards")}
# Amendment 2026-12-18 (docs/agreement_rules.md): the engines' paper fills now cover eight more markets (docs/engine/paper_rules_events.md).
# Engine registry keys are renamed to the ones this ledger and the outliers tracker use. Longest-play markets are graded from
# play-by-play columns (engine.outcomes.with_longest, added to the player-week table by the callers); a player with no such play is void, as how a book grades it is not confirmed.
ENGINE_ALIAS = {"tds": "td", "pass_int": "int"}
LONG_MARKETS = ("long_rec", "long_rush", "long_cmp")
NEW_ONLY = {"long_rec", "long_rush", "long_cmp", "pass_rush_yds", "rush_rec_yds"}     # markets only the engines flag
ENGINE_NEW = {"td", "int", "pass_td"}                                                  # engines newly flag these; outliers already did
KIND_MARKET = {"Prop Receptions": "rec", "Prop Receiving Yards": "rec_yds", "Prop Rushing Yards": "rush_yds",
               "Prop Rush Attempts": "rush_att", "Prop Passing Yards": "pass_yds", "Prop Pass Attempts": "pass_att",
               "Prop Pass Completions": "pass_cmp", "Prop Touchdowns": "td", "Prop Interceptions": "int",
               "Prop Touchdown Passes": "pass_td"}
SIDE_RE = re.compile(r"^(.+) (Over|Under) (\d+(?:\.\d+)?)$")

STD = {"src": pl.Utf8, "week": pl.Int64, "game": pl.Utf8, "kickoff": pl.Utf8, "player_id": pl.Utf8, "player": pl.Utf8,
       "market": pl.Utf8, "line": pl.Float64, "side": pl.Utf8, "cost": pl.Float64, "venue": pl.Utf8, "entry_utc": pl.Utf8}


def fix(team: str) -> str:
    return TEAM_FIX.get(team, team)


def utc(s: str) -> dt.datetime:
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))


def iso(t: dt.datetime) -> str:
    return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


WEEK11_TUESDAY = dt.date(2026, 11, 17)       # NFL weeks run Tuesday to Monday; week 11 began on this Tuesday


def week_of(kickoff: str) -> int:
    """NFL week of a game from its kickoff (US Eastern date). Used for every source instead of that source's own week
    label: the outliers tracker labeled some Thanksgiving-week rows as week 11."""
    d = utc(kickoff).astimezone(ZoneInfo("America/New_York")).date()
    return 11 + (d - WEEK11_TUESDAY).days // 7


def in_sample(kickoff: str) -> bool:
    return utc(kickoff) >= utc(SAMPLE_START)


def empty() -> pl.DataFrame:
    return pl.DataFrame(schema=STD)


def frame(rows: list[dict]) -> pl.DataFrame:
    return pl.DataFrame(rows, schema=STD) if rows else empty()


def cost_from_american(odds: float) -> float:
    return implied(float(odds))


# ------------------------------------------------------------------------------------------------ player matching

def resolve_player(name: str, teams: tuple[str, str], pool: list[dict]) -> tuple[str | None, str]:
    """(player_id, how). pool rows: {'player_id', 'name', 'team'}. Only the game's two teams are searched; full normalized
    name first, else last name + first initial with a first name that can be the same person's (`ids.same_first`). A tie
    at either step, or no hit, returns (None, reason)."""
    sub = [r for r in pool if r.get("team") in teams]
    for how, key, val in (("name", norm_name, norm_name(name)), ("last+initial", last_name, last_name(name))):
        hits = {r["player_id"] for r in sub if key(r["name"]) == val}
        if how == "last+initial" and len(hits) == 1:
            hits = {r["player_id"] for r in sub if r["player_id"] in hits and same_first(name, r["name"])}
        if len(hits) == 1:
            return hits.pop(), how
        if len(hits) > 1:
            return None, f"ambiguous ({how})"
    return None, "not on either roster"


def parse_outlier_side(kind: str, game: str, side: str) -> dict | None:
    """Outlier prop row -> {market, teams-free player name, side, line, away, home}; None for game lines or anything that
    does not read 'Player Over|Under line' in a known kind."""
    market = KIND_MARKET.get(kind)
    m = SIDE_RE.match(side or "")
    if not market or not m or " @ " not in (game or ""):
        return None
    return {"market": market, "name": m.group(1).strip(), "side": m.group(2), "line": float(m.group(3)),
            "away": game.split(" @ ")[0].strip(), "home": game.split(" @ ")[1].strip()}


# ------------------------------------------------------------------------------------------------ loaders

def load_mix(rec: pl.DataFrame) -> pl.DataFrame:
    """Props mix official picks (data/live/mix_record_2026.csv). Entry = the best recorded price (DK's if none)."""
    rows = []
    for r in rec.iter_rows(named=True):
        if not r.get("start_time") or week_of(iso(utc(r["start_time"]))) < FIRST_WEEK or not r.get("player_id") or not r.get("line"):
            continue
        cost = r.get("best_cost")
        cost = float(cost) if cost not in (None, "") else cost_from_american(r["odds"])
        rows.append({"src": "M", "week": week_of(iso(utc(r["start_time"]))), "game": game_key(fix(r["home"]), fix(r["away"])),
                     "kickoff": iso(utc(r["start_time"])), "player_id": r["player_id"], "player": r["player"],
                     "market": r["market"], "line": float(r["line"]), "side": r["side"].capitalize(), "cost": cost,
                     "venue": (r.get("best_venue") or "DraftKings").split(" (")[0], "entry_utc": r["run_utc"]})
    return frame(rows).sort("entry_utc").unique(["week", "game", "player_id", "market", "line", "side"], keep="last",
                                                maintain_order=True)


def load_engines(fills: pl.DataFrame, preview: pl.DataFrame) -> pl.DataFrame:
    """Engine A and B sides. A week with an official fills.csv uses it; a week without one uses the pre-game view
    (provisional). Entry = the all-in Novig cost of the 1,000-contract fill. Kickoff = book fetch + minutes before start.
    The B flag is frozen on Engine B-1.1. Where the live paper record takes B-1.2 (engine.paper.portfolios: week 16 on, two markets),
    the "B" row is skipped and B-1.1's own side, saved beside it as "B11", is the flag (docs/agreement_rules.md, note 2026-12-22)."""
    rows = []
    official = {int(w) for w in fills["week"].unique().to_list()} if fills.height else set()
    for df, skip in ((fills, set()), (preview, official)):
        for r in df.iter_rows(named=True):
            if int(r["week"]) < FIRST_WEEK or int(r["week"]) in skip or r["engine"] not in ("A", "B", "B11"):
                continue
            b12 = int(r["week"]) >= B12_FROM_WEEK and r["market"] in B12_MARKETS
            if (r["engine"] == "B" and b12) or (r["engine"] == "B11" and not b12):
                continue
            _, _, a, h = r["game_id"].split("_")
            fetched = utc(str(r["book_fetched_utc"]))
            ko = et_to_utc(r["kickoff_et"]) if r.get("kickoff_et") else \
                iso(fetched + dt.timedelta(minutes=float(r["minutes_before_start"])))   # fills.csv has no kickoff column
            rows.append({"src": r["engine"][0], "week": week_of(ko), "game": game_key(fix(a), fix(h)),
                         "kickoff": ko,
                         "player_id": r["player_id"], "player": r["player"], "market": ENGINE_ALIAS.get(r["market"], r["market"]),
                         "line": float(r["line"]), "side": r["side"], "cost": float(r["all_in"]), "venue": "Novig",
                         "entry_utc": iso(fetched)})
    return frame(rows).sort("entry_utc").unique(["src", "week", "game", "player_id", "market", "line", "side"], keep="last",
                                                maintain_order=True)


def load_outliers(rec: pl.DataFrame, pool: list[dict]) -> tuple[pl.DataFrame, list[dict]]:
    """Outlier prop rows (data/live/outliers/records_2026.csv). Game lines are not loaded. Returns (rows, unmatched);
    an unmatched player is listed with the reason and gets no row (never guessed)."""
    rows, miss = [], []
    for r in rec.iter_rows(named=True):
        if not r.get("starts") or week_of(iso(utc(r["starts"]))) < FIRST_WEEK:
            continue
        p = parse_outlier_side(r["kind"], r["game"], r["side"])
        if p is None:
            continue
        a, h = TEAMS.get(p["away"]), TEAMS.get(p["home"])
        if not a or not h:
            miss.append({"side_id": r["side_id"], "why": "unknown team"})
            continue
        pid, how = resolve_player(p["name"], (a, h), pool)
        if pid is None:
            miss.append({"side_id": r["side_id"], "why": how})
            continue
        rows.append({"src": "O", "week": week_of(iso(utc(r["starts"]))), "game": game_key(a, h), "kickoff": iso(utc(r["starts"])),
                     "player_id": pid, "player": p["name"], "market": p["market"], "line": p["line"], "side": p["side"],
                     "cost": float(r["best_cost"]), "venue": r["venue"], "entry_utc": r["first_utc"]})
    return frame(rows), miss


def tabpfn_sides(forecasts: pl.DataFrame, kickoffs: dict[str, str], snapshots: list[tuple[str, pl.DataFrame]],
                 edge_min: float = T_EDGE_MIN) -> pl.DataFrame:
    """TabPFN side rule (frozen in docs/agreement_rules.md). forecasts: one row per player and market with `cdf`
    (P(Y <= k), k = 0..K), game_id, player_name, team. kickoffs: game_id -> kickoff UTC. snapshots: (stamp 'YYYYMMDDTHHMMZ',
    parlay.parse() frame) sorted by stamp. For each prop, the newest snapshot saved before kickoff; per line quoted by
    DraftKings or FanDuel (two-sided, de-vigged P(over) in 0.35-0.65, hold under 10%) the cheapest cost per side;
    model EV = P_T(side) / cost - 1; the side and line with the largest EV; kept if it is at least `edge_min`."""
    rows = []
    for f in forecasts.iter_rows(named=True):
        ko = kickoffs.get(f["game_id"])
        if ko is None:
            continue
        _, wk, a, h = f["game_id"].split("_")
        gk = game_key(fix(a), fix(h))
        snap = [(s, d) for s, d in snapshots if utc(_stamp_iso(s)) < utc(ko)]
        if not snap:
            continue
        stamp, d = snap[-1]
        q = d.filter(pl.col("game") == gk, pl.col("market") == f["market"])
        hit = q.filter(pl.col("nkey") == norm_name(f["player_name"]))
        if not hit.height:
            lf = last_name(f["player_name"])
            cand = q.filter(pl.col("player").map_elements(lambda x: last_name(x) == lf, return_dtype=pl.Boolean))
            hit = cand if cand["nkey"].n_unique() == 1 and same_first(f["player_name"], cand["player"][0]) else q.head(0)
        best = None
        cdf = f["cdf"]
        lines = {}
        for r in hit.iter_rows(named=True):
            io, iu = implied(r["over"]), implied(r["under"])
            hold = io + iu - 1
            if not (0.35 <= io / (io + iu) <= 0.65) or hold >= HOLD_MAX or r["line"] % 1 != 0.5:
                continue
            lines.setdefault(r["line"], {})[r["book"]] = (io, iu)
        for line, books in lines.items():
            k = int(math.floor(line))
            p_over = 1.0 - (cdf[min(k, len(cdf) - 1)] if k >= 0 else 0.0)
            for side, p in (("Over", p_over), ("Under", 1.0 - p_over)):
                c, venue = min((v[0 if side == "Over" else 1], b) for b, v in books.items())
                ev = p / c - 1
                key = (ev, -line, side == "Over")
                if best is None or key > best[0]:
                    best = (key, line, side, c, venue)
        if best is not None and best[0][0] >= edge_min:
            _, line, side, c, venue = best
            rows.append({"src": "T", "week": week_of(ko), "game": gk, "kickoff": ko, "player_id": f["player_id"],
                         "player": f["player_name"], "market": f["market"], "line": float(line), "side": side,
                         "cost": float(c), "venue": {"dk": "DraftKings", "fd": "FanDuel"}[venue],
                         "entry_utc": _stamp_iso(stamp)})
    return frame(rows)


def _stamp_iso(stamp: str) -> str:
    m = re.match(r"(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})?Z", stamp)
    return f"{m.group(1)}-{m.group(2)}-{m.group(3)}T{m.group(4)}:{m.group(5)}:{m.group(6) or '00'}Z"


def et_to_utc(s: str) -> str:
    """'2026-12-06 13:00' (US Eastern) -> UTC ISO."""
    t = dt.datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=ZoneInfo("America/New_York"))
    return iso(t)


# ------------------------------------------------------------------------------------------------ ledger

KEY = ["week", "game", "player_id", "market", "line", "side"]
KICKOFF_PREF = ("O", "M", "T", "A", "B")


def phase_of(kickoff: str, market: str, srcs: list[str]) -> str:
    """'sample' = counted in the one look; 'descriptive' = before the sample; 'new_markets' = in the sample window but reported only
    (amendment 2026-12-18): a market only the engines flag, or an engine flag on a market where only the outliers tracker
    flagged before. The nine registered comparisons keep the rows they were registered on."""
    if not in_sample(kickoff):
        return "descriptive"
    if market in NEW_ONLY or (market in ENGINE_NEW and ("A" in srcs or "B" in srcs)):
        return "new_markets"
    return "sample"


def build_ledger(parts: list[pl.DataFrame]) -> pl.DataFrame:
    """One row per exact contract side flagged by at least one source. `srcs` = '+'-joined flags in SOURCES order,
    cost_X / venue_X / utc_X per source, `opp` = sources that took the other side of the same player, market and line."""
    allr = pl.concat([p for p in parts if p.height] or [empty()], how="vertical_relaxed")
    if not allr.height:
        return pl.DataFrame(schema={**{k: STD[k] for k in KEY}, "player": pl.Utf8, "kickoff": pl.Utf8, "srcs": pl.Utf8,
                                    "n_src": pl.Int64, "opp": pl.Utf8, "phase": pl.Utf8})
    out = []
    by = {}
    for r in allr.iter_rows(named=True):
        by.setdefault(tuple(r[k] for k in KEY), []).append(r)
    for key, rs in by.items():
        srcs = [s for s in SOURCES if any(r["src"] == s for r in rs)]
        row = dict(zip(KEY, key))
        first = min(rs, key=lambda r: KICKOFF_PREF.index(r["src"]))      # the source whose kickoff is exact to the second
        row.update({"player": first["player"], "kickoff": first["kickoff"], "srcs": "+".join(srcs), "n_src": len(srcs)})
        for s in SOURCES:
            r = next((r for r in rs if r["src"] == s), None)
            row[f"cost_{s}"], row[f"venue_{s}"], row[f"utc_{s}"] = (r["cost"], r["venue"], r["entry_utc"]) if r else (None, None, None)
        other = "Under" if row["side"] == "Over" else "Over"
        opp = by.get(key[:5] + (other,), [])
        row["opp"] = "+".join(s for s in SOURCES if any(r["src"] == s for r in opp))
        row["phase"] = phase_of(row["kickoff"], row["market"], srcs)
        out.append(row)
    cols = {**{k: STD[k] for k in KEY}, "player": pl.Utf8, "kickoff": pl.Utf8, "srcs": pl.Utf8, "n_src": pl.Int64,
            **{f"cost_{s}": pl.Float64 for s in SOURCES}, **{f"venue_{s}": pl.Utf8 for s in SOURCES},
            **{f"utc_{s}": pl.Utf8 for s in SOURCES}, "opp": pl.Utf8, "phase": pl.Utf8}
    return pl.DataFrame(out, schema=cols).sort(["week", "kickoff", "game", "player", "market", "line", "side"])


# ------------------------------------------------------------------------------------------------ grading

def settle(side: str, line: float, y: float | None) -> str:
    """win / loss / push; void when y is None (a player with no stat row and no offensive snap)."""
    if y is None:
        return "void"
    if y == line:
        return "push"
    return "win" if (y > line) == (side == "Over") else "loss"


def profit_unit(result: str, cost: float | None) -> float | None:
    """Profit per 1u staked at an all-in cost per $1 of payout: win (1-c)/c, loss -1, push or void 0."""
    if cost is None or result in ("pending", None):
        return None
    return (1 - cost) / cost if result == "win" else -1.0 if result == "loss" else 0.0


def power_fair(this_dec: float, other_dec: float) -> float:
    """Power no-vig probability of the side priced `this_dec` (decimal), as the outliers tracker computes it."""
    a, b = 1 / this_dec, 1 / other_dec
    lo, hi = 1.0, 3.0
    for _ in range(60):
        k = (lo + hi) / 2
        lo, hi = (lo, k) if a ** k + b ** k < 1 else (k, hi)
    return a ** k


def find_close(pin: pl.DataFrame, game: str, kickoff: str, player: str, market: str, line: float) -> dict | None:
    """Pinnacle's last quote for the same game, player, market and line taken at most 30 minutes before kickoff, hold under
    10%. pin columns: snap_utc, game, kickoff, nkey, player, market, line, over_dec, under_dec. A moved line is no close."""
    ko = utc(kickoff)
    q = pin.filter(pl.col("game") == game, pl.col("market") == market)
    if not q.height:
        return None
    nk = norm_name(player)
    hit = q.filter(pl.col("nkey") == nk)
    if not hit.height:
        lf = last_name(player)
        cand = q.filter(pl.col("player").map_elements(lambda x: last_name(x) == lf, return_dtype=pl.Boolean))
        hit = cand if cand["nkey"].n_unique() == 1 and same_first(player, cand["player"][0]) else q.head(0)
    best = None
    for r in hit.iter_rows(named=True):
        t = utc(r["snap_utc"])
        lead = (ko - t).total_seconds() / 60
        if lead < 0 or lead > CLOSE_MAX_LEAD_MIN or abs(float(r["line"]) - line) > 1e-9:
            continue
        if 1 / r["over_dec"] + 1 / r["under_dec"] - 1 >= HOLD_MAX:
            continue
        if best is None or t > best[0]:
            best = (t, r)
    if best is None:
        return None
    r = best[1]
    return {"close_utc": iso(best[0]), "over_dec": float(r["over_dec"]), "under_dec": float(r["under_dec"])}


def clv(side: str, cost: float | None, close: dict | None) -> float | None:
    """Pinnacle closing fair (power) of the side / entry cost - 1."""
    if cost is None or close is None:
        return None
    a, b = (close["over_dec"], close["under_dec"]) if side == "Over" else (close["under_dec"], close["over_dec"])
    return power_fair(a, b) / cost - 1


# ------------------------------------------------------------------------------------------------ summary and the one look

def game_clustered_diff(a: np.ndarray, ga: np.ndarray, b: np.ndarray, gb: np.ndarray, reps: int = BOOT_REPS,
                        seed: int = BOOT_SEED) -> tuple[float, float, float, float]:
    """mean(a) - mean(b) with whole games resampled (the same games for both arms). Returns (diff, lo, hi, p) where
    (lo, hi) is the 95% interval and p the one-sided share of resamples with diff <= 0."""
    games = np.unique(np.concatenate([ga, gb]))
    ix = {g: i for i, g in enumerate(games)}
    ia, ib = np.array([ix[g] for g in ga]), np.array([ix[g] for g in gb])
    sa, na = np.bincount(ia, weights=a, minlength=len(games)), np.bincount(ia, minlength=len(games)).astype(float)
    sb, nb = np.bincount(ib, weights=b, minlength=len(games)), np.bincount(ib, minlength=len(games)).astype(float)
    rng = np.random.default_rng(seed)
    diffs = np.empty(reps)
    for i in range(reps):
        pick = rng.integers(0, len(games), len(games))
        da, db = na[pick].sum(), nb[pick].sum()
        diffs[i] = np.nan if da == 0 or db == 0 else sa[pick].sum() / da - sb[pick].sum() / db
    diffs = diffs[~np.isnan(diffs)]
    return (float(a.mean() - b.mean()), float(np.quantile(diffs, 0.025)), float(np.quantile(diffs, 0.975)),
            float((diffs <= 0).mean()))


MODELS = ("M", "A", "B", "T")


def arms(d: pl.DataFrame, ref: str, kind: str) -> tuple[pl.DataFrame, pl.DataFrame]:
    """(agree arm, alone arm) for reference source `ref` and agreement kind: 'model' = ref plus at least one other model
    source and no outlier; 'O' = ref plus the outlier flag (any models besides). Alone = flagged by ref only. Rows need
    the reference's own entry cost and a CLV."""
    x = d.filter(pl.col(f"cost_{ref}").is_not_null(), pl.col(f"clv_{ref}").is_not_null())
    others_model = [m for m in MODELS if m != ref]
    n_model = sum((pl.col(f"cost_{m}").is_not_null()).cast(pl.Int64) for m in others_model)
    has_o = pl.col("cost_O").is_not_null()
    alone = x.filter(pl.col("n_src") == 1)
    if kind == "O":
        return x.filter(has_o), alone
    if ref == "O":                                   # outlier with at least one model
        return x.filter(n_model >= 1), alone
    return x.filter(~has_o, n_model >= 1), alone


COMPARISONS = tuple((r, "model") for r in MODELS) + tuple((r, "O") for r in MODELS) + (("O", "model"),)


def one_look(led: pl.DataFrame, phase: str = "sample") -> dict:
    """The pre-registered comparisons: for each (reference source R, agreement kind), mean CLV of R's own entry price on
    R's sides in the agree arm minus R's sides flagged by R alone, whole games resampled. The family is the comparisons with
    MIN_ARM rows in both arms and MIN_WEEKS weeks in the agree arm (decided from counts, not from CLV); Holm over it at
    HOLM_ALPHA one-sided."""
    from nflbet.quant.stats import holm_levels
    d = led.filter(pl.col("phase") == phase) if led.height else led
    res, p, ok = {}, {}, {}
    for ref, kind in COMPARISONS:
        name = f"{ref}:{kind}"
        if not d.height or f"clv_{ref}" not in d.columns:
            continue
        ag, al = arms(d, ref, kind)
        r = {"ref": ref, "kind": kind, "agree_n": ag.height, "alone_n": al.height,
             "agree_weeks": int(ag["week"].n_unique()) if ag.height else 0,
             "agree_clv": float(ag[f"clv_{ref}"].mean()) if ag.height else None,
             "alone_clv": float(al[f"clv_{ref}"].mean()) if al.height else None}
        r["eligible"] = ag.height >= MIN_ARM and al.height >= MIN_ARM and r["agree_weeks"] >= MIN_WEEKS
        if ag.height and al.height:
            diff, lo, hi, pv = game_clustered_diff(ag[f"clv_{ref}"].to_numpy(), (ag["week"].cast(pl.Utf8) + ag["game"]).to_numpy(),
                                                   al[f"clv_{ref}"].to_numpy(), (al["week"].cast(pl.Utf8) + al["game"]).to_numpy())
            r.update({"diff": diff, "lo": lo, "hi": hi, "p": pv})
            if r["eligible"]:
                p[name], ok[name] = pv, True
        res[name] = r
    h = holm_levels(p, HOLM_ALPHA, ok) if p else {}
    for name, (level, rej) in h.items():
        res[name]["holm_level"], res[name]["pass"] = level, bool(rej)
    for name in res:
        res[name].setdefault("pass", False)
    return {"comparisons": res, "family": sorted(p), "any_pass": any(r["pass"] for r in res.values())}


# ------------------------------------------------------------------------------------------------ enrichment and tables

def played_index(pw: pl.DataFrame | None) -> tuple[set, dict]:
    """(done, stat) from the nflverse player-week table: done = {(week, team)} with any row; stat = {(player_id, week): row}."""
    if pw is None or not pw.height:
        return set(), {}
    done = {(int(w), t) for w, t in pw.select("week", "team").unique().iter_rows()}
    return done, {(r["player_id"], int(r["week"])): r for r in pw.iter_rows(named=True)}


def result_of(r: dict, done: set, stat: dict, now: dt.datetime) -> tuple[float | None, str]:
    """(y, result) of one ledger row. A game counts as played when the table has a row for either team that week; then a player
    with no row is a void (no stat row, no offensive snap). Before kickoff or before the game is in the table: pending."""
    a, h = r["game"].split("|")
    played = (r["week"], a) in done or (r["week"], h) in done
    if r["market"] in LONG_MARKETS:
        cols = (r["market"],)
    else:
        cols = MARKET_COLS.get(r["market"])
    if utc(r["kickoff"]) > now or not played or cols is None:
        return None, "pending"
    row = stat.get((r["player_id"], r["week"]))
    if row is not None and any(c not in row for c in cols):
        return None, "pending"                       # the table lacks this market's columns (longest plays need with_longest)
    y = None if row is None or any(row[c] is None for c in cols) else float(sum(row[c] for c in cols))
    return y, settle(r["side"], r["line"], y)


def grade_pending(led: pl.DataFrame, pw: pl.DataFrame | None, now: dt.datetime, only_pending: bool = True) -> tuple[pl.DataFrame, int]:
    """The ledger with its pending rows graded against the nflverse table `pw` (same rules as `enrich`). A row already graded is
    kept exactly as saved. Returns (ledger, rows newly graded). only_pending=False regrades every row (used by tests to check that
    the rules reproduce a saved ledger)."""
    if not led.height or pw is None or not pw.height:
        return led, 0
    done, stat = played_index(pw)
    rows, n = [], 0
    for r in led.iter_rows(named=True):
        if r["result"] == "pending" or not only_pending:
            y, res = result_of(r, done, stat, now)
            if res != "pending" and r["result"] == "pending":
                n += 1
            r["y"], r["result"] = y, res
            for s in SOURCES:
                r[f"profit_{s}"] = profit_unit(res, r[f"cost_{s}"])
        rows.append(r)
    return pl.DataFrame(rows, schema=led.schema), n



def enrich(led: pl.DataFrame, pin: pl.DataFrame, pw: pl.DataFrame | None, now: dt.datetime) -> pl.DataFrame:
    """Add the Pinnacle close, each source's CLV, the result and each source's profit per unit.
    pw: nflverse player-week table (engine.data.player_week.build) with player_id, week, team and the stat columns, or
    None (nothing is graded). A game counts as played when pw has a row for either team that week; then a player with
    no row is a void (no stat row, no offensive snap). Before kickoff or before the game is in pw: pending."""
    if not led.height:
        return led
    done, stat = played_index(pw)
    rows = []
    for r in led.iter_rows(named=True):
        close = find_close(pin, r["game"], r["kickoff"], r["player"], r["market"], r["line"]) if pin.height else None
        r["close_utc"] = close["close_utc"] if close else None
        r["close_over_dec"], r["close_under_dec"] = (close["over_dec"], close["under_dec"]) if close else (None, None)
        for s in SOURCES:
            r[f"clv_{s}"] = clv(r["side"], r[f"cost_{s}"], close)
        r["y"], r["result"] = result_of(r, done, stat, now)
        for s in SOURCES:
            r[f"profit_{s}"] = profit_unit(r["result"], r[f"cost_{s}"])
        rows.append(r)
    return pl.DataFrame(rows, infer_schema_length=None)


def label_table(led: pl.DataFrame, phase: str) -> list[dict]:
    """Per label (which sources flagged the side): rows, results, and per source leg its mean CLV (rows with a close),
    share of CLV above zero, and ROI at that leg's own entry cost. Descriptive."""
    d = led.filter(pl.col("phase") == phase) if led.height else led
    out = []
    if not d.height:
        return out
    for (label,), g in d.group_by(["srcs"], maintain_order=True):
        r = {"label": label, "n": g.height, "n_src": g["n_src"][0],
             **{k: int((g["result"] == k).sum()) for k in ("win", "loss", "push", "void", "pending")}, "legs": {}}
        for s in label.split("+"):
            c = g.filter(pl.col(f"clv_{s}").is_not_null()) if f"clv_{s}" in g.columns else g.head(0)
            gl = g.filter(pl.col("result").is_in(["win", "loss"]), pl.col(f"cost_{s}").is_not_null())
            r["legs"][s] = {"clv_n": c.height, "clv_mean": float(c[f"clv_{s}"].mean()) if c.height else None,
                            "clv_pos": float((c[f"clv_{s}"] > 0).mean()) if c.height else None,
                            "roi_n": gl.height, "roi": float(gl[f"profit_{s}"].sum() / gl.height) if gl.height else None}
        out.append(r)
    return sorted(out, key=lambda r: (-r["n_src"], r["label"]))


def summarize(led: pl.DataFrame, unmatched: int = 0) -> dict:
    """summary.json: counts, label tables per phase, and the pre-registered one look (sample phase only)."""
    d = led if led.height else led
    ph = {p: (d.filter(pl.col("phase") == p) if d.height else d) for p in ("sample", "descriptive", "new_markets")}
    return {"rows": d.height, "unmatched_outliers": unmatched,
            "phases": {p: {"rows": x.height, "with_close": int(x["close_utc"].is_not_null().sum()) if x.height and "close_utc" in x.columns else 0,
                           "weeks": sorted(int(w) for w in x["week"].unique().to_list()) if x.height else [],
                           "labels": label_table(d, p)} for p, x in ph.items()},
            "one_look": one_look(d) if d.height and "clv_O" in d.columns else {"comparisons": {}, "family": [], "any_pass": False}}

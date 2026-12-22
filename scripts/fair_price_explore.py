"""Explore step of the fair-price edge test (docs/fair_price_preregistration.md): 2026 weeks 10-15, saved files only.

  python scripts/fair_price_explore.py

Writes docs/fair_price_explore_tables.md and data/research/fair_price_flags_2026.csv. Exploratory: nothing here is a
result. It reads 2026 weeks 10-15 only.
"""
from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import nflreadpy as nfl
import numpy as np
import polars as pl

from nflbet import config
from nflbet.fairprice import core as F
from nflbet.props import core
from nflbet.sources.ids import norm_name

ROOT = config.ROOT
WEEKS = (10, 15)
OUT_MD = ROOT / "docs" / "fair_price_explore_tables.md"
OUT_CSV = ROOT / "data" / "research" / "fair_price_flags_2026.csv"


NOTES = """**CORRECTION (2026-12-22): do not rely on the tables below.** DraftKings and FanDuel prices were timed by download, but
ParlayAPI can serve a price up to 60 minutes old (each row's `last_update` says how old), and weeks 10-12 predate Novig's
pregame fee of December 1. With both fixed the default rule has 16 flags and 2 closes, not 53 and 22
(`scripts/fair_price_review.py`). The pre-registered rule is unchanged; a dated amendment and a rerun are proposed.

## Choices made in code that the pre-registration did not spell out

- Game lines: the recorder saves no order books for Novig spreads and totals, so their prices are the catalog's best
  bids, with the same 10% width screen. Checked against nflverse closing lines on 44 games read within 3 hours of
  kickoff: mean miss 0.26 points on the spread, 0.29 on the total. The first run read order books, found none and
  left the lag table empty; only that table changed with the fix.
- When DraftKings and FanDuel share more than one line, the log-loss comparison uses the one closest to 50% at the
  first venue.
- Added after the first run and logged here: Novig's log loss using only books at or before the reference read."""


# ---------------------------------------------------------------- outcomes

class Outcomes:
    """Graded stat per (game_id, nkey, market): stat row; else 0 with an offensive snap; else void (None)."""

    def __init__(self, sched: pl.DataFrame):
        st = nfl.load_player_stats(seasons=[2026]).filter(pl.col("season_type") == "REG")
        st = st.with_columns([core.STAT[m].alias(f"y_{m}") for m in F.SIX])
        self.teams = {r["game_id"]: (r["week"], {r["home_team"], r["away_team"]}) for r in sched.iter_rows(named=True)}
        self.stat = defaultdict(list)
        for r in st.iter_rows(named=True):
            self.stat[(r["week"], norm_name(r["player_display_name"]))].append(r)
        sn = nfl.load_snap_counts(seasons=[2026]).filter(pl.col("game_type") == "REG", pl.col("offense_snaps") > 0)
        self.snaps = {(r["week"], norm_name(r["player"]), r["team"]) for r in sn.iter_rows(named=True)}
        self.played = {(r["week"], r["team"]) for r in st.iter_rows(named=True)}
        ros = nfl.load_rosters_weekly(seasons=[2026])
        self.ids = defaultdict(set)
        for r in ros.iter_rows(named=True):
            if r["gsis_id"] and r["full_name"]:
                self.ids[(r["week"], norm_name(r["full_name"]), r["team"])].add(r["gsis_id"])

    def y(self, gid: str, nkey: str, market: str) -> float | None:
        week, teams = self.teams[gid]
        assert any((week, t) in self.played for t in teams), f"no stats yet for {gid}"
        rows = [r for r in self.stat.get((week, nkey), []) if r["team"] in teams]
        if len(rows) == 1:
            return float(rows[0][f"y_{market}"] or 0)
        if not rows and any((week, nkey, t) in self.snaps for t in teams):
            return 0.0
        return None

    def player(self, gid: str, nkey: str) -> tuple[str, str] | None:
        """(gsis id, team) from the week's rosters, or None."""
        week, teams = self.teams[gid]
        got = [(i, t) for t in teams for i in self.ids.get((week, nkey, t), ())]
        return got[0] if len(got) == 1 else None


def result(y: float | None, line: float, side: str) -> str:
    if y is None:
        return "void"
    if y == line:
        return "push"
    return "win" if (y > line) == (side == "over") else "loss"


# ---------------------------------------------------------------- model filters

def engine_probs(engine: str) -> dict:
    """(game_id, player_id, market) -> {value: share of simulations}, from the saved forecasts."""
    out = {}
    for w in range(*(WEEKS[0], WEEKS[1] + 1)):
        p = ROOT / f"data/live/engine_forecasts/2026_w{w}/forecasts.parquet"
        if not p.exists():
            continue
        d = pl.read_parquet(p).filter(pl.col("engine") == engine, pl.col("market").is_in(list(F.SIX)))
        for key, g in d.group_by(["game_id", "player_id", "market"]):
            n = g["count"].sum()
            out[key] = dict(zip(g["value"].to_list(), (g["count"] / n).to_list()))
    return out


def p_side(dist: dict, line: float, side: str) -> float | None:
    over = sum(v for k, v in dist.items() if k > line)
    under = sum(v for k, v in dist.items() if k < line)
    if over + under <= 0:
        return None
    return (over if side == "over" else under) / (over + under)


def tabpfn_dists() -> dict:
    out = {}
    for w in range(WEEKS[0], WEEKS[1] + 1):
        p = ROOT / f"data/live/tabpfn_forecasts/2026_w{w}/forecasts.parquet"
        if not p.exists():
            continue
        for r in pl.read_parquet(p).iter_rows(named=True):
            c = r["cdf"]
            out[(r["game_id"], r["player_id"], r["market"])] = {k: c[k] - (c[k - 1] if k else 0) for k in range(len(c))}
    return out


# ---------------------------------------------------------------- tables

def f3(x) -> str:
    return "" if x is None else f"{x:+.3f}"


def pct(x) -> str:
    return "" if x is None else f"{100 * x:+.1f}%"


def table(head: list[str], rows: list[list]) -> str:
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
                     + ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]) + "\n"


def clv_cell(b) -> str:
    return "" if b is None else f"{pct(b['mean'])} [{pct(b['lo'])}, {pct(b['hi'])}]"


def move_cell(b) -> str:
    """Probability points."""
    return "" if b is None else f"{100 * b['mean']:+.2f} [{100 * b['lo']:+.2f}, {100 * b['hi']:+.2f}]"


def measures(rows: list[dict]) -> dict:
    c = [r for r in rows if r["clv"] is not None]
    t = [r for r in rows if r["t2"] is not None]
    return {"t1": F.week_boot([r["clv"] for r in c], [r["week"] for r in c]),
            "t2": F.week_boot([r["t2"] for r in t], [r["week"] for r in t]), "n_close": len(c), "n_t2": len(t)}


def record(rows: list[dict]) -> str:
    n = Counter(r["result"] for r in rows)
    units = sum(1 / r["cost"] - 1 if r["result"] == "win" else -1 for r in rows if r["result"] in ("win", "loss"))
    return f"{n['win']}-{n['loss']}, {n['push']} push, {n['void']} void, {units:+.2f}u"


def flag_row(name: str, rows: list[dict], aside: list[dict]) -> list:
    m = measures(rows)
    return [name, len(rows), len(aside), m["n_close"], clv_cell(m["t1"]), m["n_t2"], move_cell(m["t2"]), record(rows)]


FLAG_HEAD = ["Rule", "Flags", "Set aside (>14%)", "With close", "T1 mean CLV [95%]", "T2 sides",
             "T2 Novig move minus reference move, points [95%]", "Record"]


def graded_flags(store, out: Outcomes, recipe, **kw):
    rows, aside = F.flags(store, recipe, **kw)
    F.add_closes(store, recipe, rows)
    for r in rows:
        r["y"] = out.y(r["game_id"], r["nkey"], r["market"])
        r["result"] = result(r["y"], r["line"], r["side"])
    return rows, aside


# ---------------------------------------------------------------- recipe comparisons

def loss_tables(store, out: Outcomes) -> str:
    text = []
    by_name = {r.name: r for r in F.RECIPES}
    for label, venues, names in (("Props where DraftKings and FanDuel share a line", ("dk", "fd"), ("R1", "R2", "R3", "R5", "R6")),
                                 ("Props where DraftKings, FanDuel and Pinnacle share a line", ("dk", "fd", "pinn"),
                                  ("R1", "R2", "R3", "R4", "R5", "R6"))):
        loss = defaultdict(list)
        weeks, nov = [], {False: [], True: []}
        for m in F.common_moments(store, venues):
            y = out.y(m["key"][0], m["key"][1], m["key"][2])
            if y is None or y == m["line"]:
                continue
            over = int(y > m["line"])
            got = {n: F.fair(store, by_name[n], m["key"], m["line"], m["t"]) for n in names}
            if any(g is None for g in got.values()):
                continue
            for n in names:
                loss[n].append(F.log_loss(got[n][0], over))
            weeks.append(m["week"])
            for before in nov:
                q = F.novig_near(store, m["key"], m["line"], m["t"], before)
                if q is not None:
                    nov[before].append((m["week"], F.log_loss(q, over), F.log_loss(got["R1"][0], over)))
        rows = []
        for n in names:
            d = F.week_boot(np.array(loss[n]) - np.array(loss["R1"]), weeks) if n != "R1" else None
            rows.append([n, f"{np.mean(loss[n]):.5f}", "" if d is None else f"{d['mean']:+.5f} [{d['lo']:+.5f}, {d['hi']:+.5f}]"])
        text.append(f"**{label}:** {len(weeks)} props, weeks {sorted(set(weeks))}.\n\n"
                    + table(["Recipe", "Log loss", "Minus R1 [95%]"], rows))
        for before, got_nov in nov.items():
            if got_nov:
                d = F.week_boot([a - b for _, a, b in got_nov], [w for w, _, _ in got_nov])
                when = "at or before the reference read" if before else "within 15 minutes either side"
                text.append(f"Novig's own no-vig price on the {len(got_nov)} of these props with a Novig book {when}: "
                            f"log loss {np.mean([a for _, a, _ in got_nov]):.5f}, R1 on the same props "
                            f"{np.mean([b for _, _, b in got_nov]):.5f}, difference {d['mean']:+.5f} "
                            f"[{d['lo']:+.5f}, {d['hi']:+.5f}].\n")
    return "\n".join(text)


def close_table(store) -> str:
    rows = F.close_target(store, F.RECIPES)
    out = []
    for names in (("R1", "R2", "R3", "R5", "R6"), ("R1", "R2", "R3", "R4", "R5", "R6")):
        common = [r for r in rows if all(r[n] is not None for n in names)]
        out.append(f"{len(common)} props with all of {', '.join(names)}:\n\n"
                   + table(["Recipe", "Mean miss against the closing DraftKings/FanDuel price, points"],
                           [[n, f"{100 * np.mean([r[n] for r in common]):.3f}" if common else ""] for n in names]))
    return "\n".join(out)


# ---------------------------------------------------------------- lag

def lag_rows(store, out: Outcomes, snaps_points: list[tuple]) -> list[dict]:
    """snaps_points: [(snapshot time, {game_id: {team: implied points}})] in time order."""
    by_game = defaultdict(list)
    for t, pts in snaps_points:
        for gid, teams in pts.items():
            if t < store.kick[gid]:
                by_game[gid].append((t, teams))
    dk_keys = defaultdict(list)
    for key in store.reads.get("dk", {}):
        if key[2] in ("pass_yds", "rush_yds", "rec_yds", "rec"):
            dk_keys[key[0]].append(key)

    def main(key, t):
        got = store.latest("dk", key, t)
        if not got or not got[1]:
            return None
        line = min(got[1], key=lambda ln: abs(F.venue_price(got[1][ln], "prop")[0] - 0.5))
        return line, F.venue_price(got[1][line], "prop")[0]

    rows = []
    for gid, seq in by_game.items():
        for (t0, a), (t1, b), (t2, _) in zip(seq, seq[1:], seq[2:]):
            for key in dk_keys.get(gid, []):
                who = out.player(gid, key[1])
                if not who or who[1] not in a or who[1] not in b:
                    continue
                m0, m1, m2 = main(key, t0), main(key, t1), main(key, t2)
                if not (m0 and m1 and m2):
                    continue
                rows.append({"week": store.week[gid], "market": key[2], "x": b[who[1]] - a[who[1]],
                             "y1": m1[0] - m0[0], "y2": m2[0] - m1[0],
                             "p1": m1[1] - m0[1] if m1[0] == m0[0] else None, "p2": m2[1] - m1[1] if m2[0] == m1[0] else None,
                             "gap1": (t1 - t0).total_seconds() / 3600, "gap2": (t2 - t1).total_seconds() / 3600})
    return rows


def corr_boot(x, y, weeks, n=10_000, seed=0) -> str:
    x, y, weeks = np.array(x), np.array(y), np.array(weeks)
    if len(x) < 10 or x.std() == 0 or y.std() == 0:
        return "too few"
    wk = sorted(set(weeks))
    idx = [np.flatnonzero(weeks == w) for w in wk]
    rng = np.random.default_rng(seed)
    cs = []
    for _ in range(n // 5):
        take = np.concatenate([idx[i] for i in rng.integers(0, len(wk), len(wk))])
        if x[take].std() and y[take].std():
            cs.append(np.corrcoef(x[take], y[take])[0, 1])
    return f"{np.corrcoef(x, y)[0, 1]:+.3f} [{np.quantile(cs, 0.025):+.3f}, {np.quantile(cs, 0.975):+.3f}]"


def lag_table(rows: list[dict]) -> str:
    out = []
    for m in ("pass_yds", "rush_yds", "rec_yds", "rec"):
        g = [r for r in rows if r["market"] == m]
        big = [r for r in g if abs(r["x"]) >= 1]
        s = lambda k: f"{np.mean([math.copysign(1, r['x']) * r[k] for r in big]):+.2f}" if big else ""
        out.append([m, len(g), len({r["week"] for r in g}),
                    corr_boot([r["x"] for r in g], [r["y1"] for r in g], [r["week"] for r in g]),
                    corr_boot([r["x"] for r in g], [r["y2"] for r in g], [r["week"] for r in g]), len(big), s("y1"), s("y2")])
    gaps = (f"Median gap between the first and second time {np.median([r['gap1'] for r in rows]):.1f} hours, "
            f"second to third {np.median([r['gap2'] for r in rows]):.1f} hours.") if rows else "No triples of saved times."
    return gaps + "\n\n" + table(
        ["Market", "Player-times", "Weeks", "Team points change vs line change, same interval: correlation [95%]",
         "Team points change vs line change, next interval: correlation [95%]", "Moves of 1+ point",
         "Line change in that direction, same interval", "Next interval"], out)


# ---------------------------------------------------------------- main

def main() -> None:
    sched = nfl.load_schedules([2026]).filter(pl.col("game_type") == "REG", pl.col("week").is_between(*WEEKS))
    sch = F.Schedule(sched, WEEKS)
    store = F.Store(kick=sch.kick, week=sch.week)
    F.load_books(store, sch, ROOT)
    points = []
    for snap in F.novig_snapshots(ROOT):
        F.load_novig(store, sch, snap)
        points.append((F.Q._utc(snap["summary"]["catalog_fetched_utc"]), F.implied_points(snap, sch)))
    points.sort(key=lambda p: p[0])
    out = Outcomes(sched)

    r1 = F.RECIPES[0]
    main_rows, main_aside = graded_flags(store, out, r1)
    text = [f"# Fair-price explore tables, 2026 weeks {WEEKS[0]}-{WEEKS[1]}",
            "Written by `scripts/fair_price_explore.py`. Rules: [fair_price_preregistration.md](fair_price_preregistration.md). "
            "**Exploratory: nothing here is a result.** Intervals treat each week as one block; with this few weeks they "
            "are rough. CLV = closing fair chance / Novig cost at the flag - 1. Record is at the Novig cost, 1 unit a side.",
            NOTES,
            "## Flags by recipe (all logged)",
            table(FLAG_HEAD, [flag_row(r.name, *graded_flags(store, out, r)) for r in F.RECIPES])]

    text += ["## Variants of the default rule (reported only)", table(FLAG_HEAD, [
        flag_row("R1, window 5 min", *graded_flags(store, out, r1, window=300)),
        flag_row("R1, window 30 min", *graded_flags(store, out, r1, window=1800)),
        flag_row("R1, window 60 min", *graded_flags(store, out, r1, window=3600)),
        flag_row("R1, reference chance 35-65% only", *graded_flags(store, out, r1, screen=True)),
        flag_row("R1, threshold 2%", *graded_flags(store, out, r1, threshold=0.02)),
        flag_row("R1, threshold 5%", *graded_flags(store, out, r1, threshold=0.05))])]

    # the default rule in detail
    rows = main_rows
    by = lambda key: sorted({key(r) for r in rows}, key=str)
    split = []
    for label, key in (("week", lambda r: r["week"]), ("market", lambda r: r["market"]), ("side", lambda r: r["side"]),
                       ("sources", lambda r: r["venues"]),
                       ("time", lambda r: "3+ hours before" if r["minutes_before"] >= 180 else "under 3 hours")):
        for v in by(key):
            split.append(flag_row(f"{label}: {v}", [r for r in rows if key(r) == v], []))
    text += ["## The default rule (R1), split", table(FLAG_HEAD, split)]

    miss = [r for r in rows if r["clv"] is None]
    text += ["Flags with no close, by where the sportsbooks' line was at the close: "
             + (", ".join(f"{k}: {v}" for k, v in sorted(Counter(r["line_move"] for r in miss).items())) or "none") + ".\n"]
    later = []
    for r in rows:
        key = (r["game_id"], r["nkey"], r["market"], r["line"])
        nxt = [b for b in store.novig.get(key, []) if 60 <= (b[0] - r["flag_utc"]).total_seconds() <= 600]
        if nxt:
            b = min(nxt)
            later.append(b[1 if r["side"] == "over" else 2] <= r["cost"] + 1e-9)
    text += [f"Flags with another Novig book 1 to 10 minutes later: {len(later)}; same price or better on {sum(later)}.\n"]

    # model filters
    models = {"Engine B-1.1 (T3)": engine_probs("B"), "Engine A-1.0": engine_probs("A"), "TabPFN": tabpfn_dists()}
    filt = []
    for name, dists in models.items():
        have, liked = [], []
        for r in rows:
            who = out.player(r["game_id"], r["nkey"])
            d = dists.get((r["game_id"], who[0], r["market"])) if who else None
            p = p_side(d, r["line"], r["side"]) if d else None
            if p is not None:
                have.append(r)
                liked.append(p > r["cost"])
                if name.startswith("Engine B"):
                    r["b11_p"] = p
        filt.append(filter_row(name, rows, have, liked))
    mix = pl.read_csv(ROOT / "data/live/mix_record_2026.csv", infer_schema_length=None)
    sides = {(r["week"], r["player_id"], r["market"], r["side"], float(r["line"])) for r in mix.iter_rows(named=True)}
    have, liked = [], []
    for r in rows:
        who = out.player(r["game_id"], r["nkey"])
        if who:
            have.append(r)
            liked.append((r["week"], who[0], r["market"], r["side"], r["line"]) in sides)
    filt.append(filter_row("Props mix (same side and line recorded)", rows, have, liked))
    text += ["## Model filters on the default rule", table(
        ["Filter", "Flags with a forecast", "Liked", "No forecast", "Liked: mean CLV (sides)", "Rest: mean CLV (sides)",
         "Difference [95%]", "Liked record", "Rest record"], filt)]

    text += ["## Fair-price recipes against outcomes", loss_tables(store, out),
             "## Fair-price recipes against the closing price", close_table(store),
             "## Do props lag a move in the game line?", lag_table(lag_rows(store, out, points))]

    spread = []
    for label, col in (("T1 closing-line value", "clv"), ("T2 move difference", "t2")):
        x = np.array([r[col] for r in rows if r[col] is not None])
        sd = x.std(ddof=1)
        # 80% power, one-sided 0.05/3, design effect 1.25, as in the pre-registration
        need = [math.ceil(((2.128 + 0.842) * sd / d) ** 2 * 1.25) for d in (0.005, 0.01, 0.02)]
        spread.append([label, len(x), f"{sd:.4f}", *need])
    text += ["## Spread seen on these weeks, for the power figures",
             "Flags needed to detect a mean of 0.5%, 1% or 2% (points for T2) with the spread seen here.\n\n"
             + table(["Measure", "Sides", "Standard deviation", "0.5", "1", "2"], spread)]

    counts = {v: len({k for k in store.reads.get(v, {})}) for v in ("dk", "fd", "pinn")}
    text += ["## Inputs", f"Player-market-games read: DraftKings {counts['dk']}, FanDuel {counts['fd']}, Pinnacle "
             f"{counts['pinn']}. Novig player-market-game-lines: {len(store.novig)}. Novig snapshots with game lines: "
             f"{sum(bool(p) for _, p in points)}.\n"]
    OUT_MD.write_text("\n\n".join(text))

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    cols = ["game_id", "week", "nkey", "market", "side", "line", "flag_utc", "minutes_before", "venues", "cost", "novig_p",
            "ref_p", "edge", "close_p", "clv", "novig_close_p", "ref_move", "novig_move", "t2", "line_move", "b11_p", "y",
            "result"]
    pl.DataFrame([{c: r.get(c) for c in cols} for r in rows], infer_schema_length=None).sort("flag_utc", "game_id", "nkey")\
        .write_csv(OUT_CSV)
    print(OUT_MD.read_text())


def filter_row(name: str, all_rows: list, have: list, liked: list) -> list:
    groups = []
    for want in (True, False):
        g = [r for r, lk in zip(have, liked) if lk == want]
        c = [r["clv"] for r in g if r["clv"] is not None]
        groups.append((g, f"{pct(float(np.mean(c)))} ({len(c)})" if c else "none"))
    c = [(r, lk) for r, lk in zip(have, liked) if r["clv"] is not None]
    d = F.diff_boot([r["clv"] for r, _ in c], [r["week"] for r, _ in c], [lk for _, lk in c])
    return [name, len(have), len(groups[0][0]), len(all_rows) - len(have), groups[0][1], groups[1][1], clv_cell(d),
            record(groups[0][0]), record(groups[1][0])]


if __name__ == "__main__":
    main()

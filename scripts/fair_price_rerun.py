"""Rerun of the fair-price explore step under Amendment 1 (docs/fair_price_preregistration.md) and maker Part B.
2026 weeks 10-15, saved files plus Novig's public trades (scripts/maker_fetch.py first). Exploratory: nothing here is a result.

  python scripts/fair_price_rerun.py        # writes docs/fair_price_rerun_tables.md
"""
from __future__ import annotations

import datetime as dt
import glob
import gzip
import json
import math
import multiprocessing as mp
from collections import Counter, defaultdict

import nflreadpy as nfl
import numpy as np
import polars as pl
from fair_price_explore import Outcomes, engine_probs, p_side, record, result, table

from nflbet import config
from nflbet.fairprice import amend1 as A
from nflbet.fairprice import core as F
from nflbet.fairprice import maker as M
from nflbet.sources.ids import TEAMS, norm_name

ROOT, WEEKS = config.ROOT, (10, 15)
OUT = ROOT / "docs/fair_price_rerun_tables.md"
R1 = F.RECIPES[0]
SKILL = {"QB", "RB", "WR", "TE"}
FEE_FROM = dt.datetime(2026, 12, 1, 5, tzinfo=F.UTC)


FEW = 10          # games: below this a range from resampling games means little, so only the mean is shown


def pc(b, scale=100, d=2):
    if b is not None and b.get("games", FEW) < FEW:
        return f"{scale * b['mean']:+.{d}f} (only {b['games']} game{'s' if b['games'] > 1 else ''})"
    return "none" if b is None else f"{scale * b['mean']:+.{d}f} [{scale * b['lo']:+.{d}f}, {scale * b['hi']:+.{d}f}]"


def build(sch, real=True, same_fee=True, close_file=False, extra=None) -> F.Store:
    st = F.Store(kick=sch.kick, week=sch.week)
    F.load_books(st, sch, ROOT, real_times=real, close_file=close_file)
    F.load_open_markets(st, sch, ROOT)
    for snap in SNAPS:
        F.load_novig(st, sch, snap, same_fee=same_fee, extra=extra)
    return st


def grade(rows, oc):
    for r in rows:
        r["y"] = oc.y(r["game_id"], r["nkey"], r["market"])
        r["result"] = result(r["y"], r["line"], r["side"])
    return rows


HEAD = ["Rule", "Flags", "Games", "Set aside", "Outside close", "New T1: flags minus similar unflagged sides, % [95%]", "CLV against outside close, %",
        "Old T1 (close, CLV %)", "T2 sides", "T2, points [95%]", "Record"]


def flag_row(name, rows, aside, others):
    t1 = A.matched_diff(rows, others)
    out = [r for r in rows if r["clv_out"] is not None]
    old = [r for r in rows if r["clv"] is not None]
    t2 = [r for r in rows if r["t2"] is not None]
    gb = lambda x, c: A.game_boot([r[c] for r in x], [r["game_id"] for r in x]) if x else None
    return [name, len(rows), len({r["game_id"] for r in rows}), len(aside), len(out), pc(t1) + (f" (n={t1['n']} v {t1['others']})" if t1 else ""),
            pc(gb(out, "clv_out")), f"{len(old)}: {pc(gb(old, 'clv'))}", len(t2), pc(gb(t2, "t2")), record(rows)]


def run_flags(st, oc, recipe, ladder=False, **kw):
    window = kw.pop("close_window", F.CLOSE_MIN)
    rows, aside = (A.ladder_flags if ladder else F.flags)(st, recipe, **kw)
    keys = {(r["game_id"], r["nkey"], r["market"], r["side"]) for r in rows + aside}
    others = A.add_closes(st, recipe, A.unflagged(st, recipe, keys, kw.get("threshold", F.THRESHOLD)), window)
    return grade(A.add_closes(st, recipe, rows, window), oc), aside, others


def job(name):
    """One unit of work in a forked worker; reads the parent's ST, OC and EXTRA_STORES."""
    kind, arg = JOBS[name]
    if kind == "g":
        m = A.matched(ST, arg)
        return A.g1_rows(ST, m), A.g2_rows(ST, m, OC.y), A.g1_clean_rows(ST, m), m
    st = EXTRA_STORES[name] if "build" in arg else ST
    return run_flags(st, OC, arg["recipe"], **{k: v for k, v in arg.items() if k not in ("recipe", "build")})


JOBS = {**{("g", r.name): ("g", r) for r in F.RECIPES_A1 if r.method != "worst"},
        **{("flags", r.name): ("flags", {"recipe": r}) for r in F.RECIPES_A1},
        **{("variant", n): ("flags", {"recipe": R1, **kw}) for n, kw in {
            "R1-ladder": {"ladder": True}, "Closing window 60 min": {"close_window": 60}, "Threshold 2%": {"threshold": .02},
            "Threshold 5%": {"threshold": .05}, "Freshness 5 min": {"window": 300}, "Freshness 30 min": {"window": 1800},
            "Fee in force at the time": {"build": {"same_fee": False}}, "With books_2026.csv (price age unknown)": {"build": {"close_file": True}}}.items()}}


def loss_tables(st, oc) -> str:
    text = []
    names = [r for r in F.RECIPES_A1 if r.method != "worst"]
    for label, venues, skip in (("DraftKings and FanDuel share a line", ("dk", "fd"), {"R4"}),
                                ("DraftKings, FanDuel and Pinnacle share a line", ("dk", "fd", "pinn"), set())):
        use = [r for r in names if r.name not in skip]
        loss, games = defaultdict(list), []
        for m in F.common_moments(st, venues):
            y = oc.y(*m["key"])
            got = {r.name: F.fair(st, r, m["key"], m["line"], m["t"]) for r in use}
            if y is None or y == m["line"] or any(g is None for g in got.values()):
                continue
            for n, g in got.items():
                loss[n].append(F.log_loss(g[0], int(y > m["line"])))
            games.append(m["key"][0])
        rows = []
        for r in use:
            d = A.game_boot(np.array(loss[r.name]) - np.array(loss["R1"]), games) if r.name != "R1" else None
            rows.append([r.name, r.method, "+".join(r.venues), f"{np.mean(loss[r.name]):.5f}", "" if d is None else pc(d, 1, 5)])
        text.append(f"**{label}:** {len(games)} props, {len(set(games))} games.\n\n"
                    + table(["Recipe", "House-cut method", "Venues", "Log loss", "Minus R1 [95%]"], rows))
    return "\n".join(text)


def speed_table(rows) -> str:
    out = []
    for lo, hi in ((0, 1), (1, 3), (3, 6), (6, 12), (12, 24), (24, 999)):
        g = [r for r in rows if lo <= r["h"] < hi]
        gm = [r["game_id"] for r in g]
        s = lambda c: pc(A.slope_boot([r["g0"] for r in g], [r[c] for r in g], gm, intercept=False), 1) if g else "none"
        out.append([f"{lo}-{hi} h" if hi < 999 else "over 24 h", len(g), len(set(gm)), s("g1"), s("novig"), s("fair")])
    hl, a = A.half_life(rows)
    draws, names = [], sorted({r["game_id"] for r in rows})
    by = defaultdict(list)
    for r in rows:
        by[r["game_id"]].append(r)
    rng = np.random.default_rng(0)
    for _ in range(300):
        draws.append(A.half_life([r for i in rng.integers(0, len(names), len(names)) for r in by[names[i]]])[0])
    lo, hi = (sorted(draws)[int(q * len(draws))] for q in (.025, .975))
    return (f"Half-life from the exponential fit: {hl:.1f} hours (95% {lo:.1f} to {hi:.1f}, 300 game draws; inf = no closing found); {len(rows)} pairs from {len(names)} games, "
            f"so this cannot be estimated yet. Share of a gap left at once: {a:.2f}.\n\n"
            + table(["Time apart", "Pairs", "Games", "Gap left per 1 of gap [95%]", "Novig's move per 1 of gap [95%]", "Sportsbooks' move per 1 of gap [95%]"], out))


# ---------------------------------------------------------------- injury news

def statuses() -> list[tuple]:
    out = []
    for f in sorted(glob.glob(str(ROOT / "data/live/injuries/*.json.gz"))):
        d = json.load(gzip.open(f, "rt"))
        t = F._ts(d["timestamp"])
        out.append((t, {(TEAMS.get(x["displayName"]), norm_name(i["athlete"]["displayName"])): i["status"]
                        for x in d.get("injuries", []) for i in x.get("injuries", [])}))
    return sorted(out, key=lambda x: x[0])


def news(r, team, snaps, skill) -> bool | None:
    before = [s for s in snaps if s[0] < r["flag_utc"]]
    after = [s for s in snaps if r["flag_utc"] <= s[0] < r["kick"]]
    early = [s for s in before if s[0] <= r["flag_utc"] - dt.timedelta(hours=6)]
    if not before or not after:
        return None
    a, b = (early or before)[-1][1], after[0][1]
    return any(a.get((team, p)) != b.get((team, p)) for p in {r["nkey"]} | skill[(r["week"], team)])


# ---------------------------------------------------------------- maker Part B

def maker_b(st, oc, extra, tr, make=None) -> tuple[str, list]:
    mk = tr.filter(pl.col("side") == "MAKER", pl.col("qty") > 0).with_columns(p=pl.col("cost") / pl.col("qty")).sort("ts")
    want = {i for b in extra for i in (b["over_id"], b["under_id"])}
    by = {k[0]: list(zip(g["ts"], g["p"], g["qty"])) for k, g in mk.filter(pl.col("outcomeId").is_in(list(want))).group_by("outcomeId", maintain_order=True)}
    ids = {b["marketId"]: b for b in extra}
    j = tr.filter(pl.col("marketId").is_in(list(ids))).with_columns(
        held=pl.col("outcomeId").replace_strict({**{b["over_id"]: "Over" for b in extra}, **{b["under_id"]: "Under" for b in extra}}, default=None),
        kick=pl.col("marketId").replace_strict({k: st.kick[b["key"][0]] for k, b in ids.items()}, return_dtype=pl.Datetime("us", "UTC")))
    j = j.with_columns(mins=(pl.col("kick") - pl.col("ts")).dt.total_seconds() / 60, price=pl.col("cost") / pl.col("qty")).filter(pl.col("qty") > 0)
    cl = {r["marketId"]: r for r in M.closes(j).iter_rows(named=True)}
    ticks = [] if make else sorted({float(p) for b in SNAPS for x in b["books"].values() for o in x["orders"].values() for p in {y["price"] for y in o}})
    rows, log = [], []
    for edge in (.02, .03, .05):
        off = [o for o in (make(edge, ticks) if make else A.offers(st, R1, extra, edge, ticks)) if (st.kick[o["game_id"]] - o["t"]).total_seconds() > 600]
        for label, life in (("30 min", dt.timedelta(minutes=30)), ("2 h", dt.timedelta(hours=2)), ("to 10 min before", None)):
            got = []
            for o in off:
                kick = st.kick[o["game_id"]]
                end = min(o["t"] + life, kick - 10 * A.MIN) if life else kick - 10 * A.MIN
                y = oc.y(*o["key"])
                t = by.get(o["outcomeId"], [])
                hit = A.fill(t, o["price"], o["t"], end)
                c = cl.get(o["marketId"], {})
                mv = lambda v, o=o: None if v is None else F.side_p(v, o["side"]) - o["price"]
                early = hit is not None and (kick - hit).total_seconds() > F.CLOSE_MIN * 60
                got.append({**o, "hit": hit, "touch": A.fill(t, o["price"], o["t"], end, at_price=True),
                            "profit": None if y is None else float((y > o["line"]) == (o["side"] == "over")) - o["price"],
                            "move": mv(c.get("close_over")) if early else None, "mid": mv(c.get("close_mid")) if early else None})
            f, u = [r for r in got if r["hit"]], [r for r in got if not r["hit"]]
            s = lambda x, c: pc(A.game_boot([r[c] for r in x if r[c] is not None], [r["game_id"] for r in x if r[c] is not None]) if x else None)
            rows.append([f"{100 * edge:.0f}c, {label}", len(got), len(f), f"{100 * len(f) / max(len(got), 1):.0f}%", sum(r["touch"] is not None for r in got),
                         len({r["game_id"] for r in f}), s(f, "profit"), s(f, "move"), s(f, "mid"), s(u, "profit")])
            log.append((edge, label, f))
    return table(["Offer", "Offers", "Filled", "Fill rate", "Filled if trades at our price count", "Games with a fill", "Profit on fills, c per $1 contract [95%]",
                  "Move to close, c [95%]", "Move to balanced close, c [95%]", "Unfilled offers, profit had they filled, c [95%]"], rows), log


def main() -> None:
    global SNAPS, ST, OC, EXTRA_STORES
    sched = nfl.load_schedules([2026]).filter(pl.col("game_type") == "REG", pl.col("week").is_between(*WEEKS))
    sch = F.Schedule(sched, WEEKS)
    SNAPS = list(F.novig_snapshots(ROOT))
    extra: list = []
    st, oc = build(sch, extra=extra), Outcomes(sched)
    ST, OC = st, oc
    # built here, not in the workers: polars can hang in a forked process
    EXTRA_STORES = {n: build(sch, **a["build"]) for n, (_, a) in JOBS.items() if isinstance(a, dict) and "build" in a}
    with mp.get_context("fork").Pool(4) as pool:
        done = dict(zip(JOBS, pool.map(job, list(JOBS), chunksize=1)))
    text = [f"# Fair-price rerun under Amendment 1, 2026 weeks {WEEKS[0]}-{WEEKS[1]}",
            ("Written by `scripts/fair_price_rerun.py`. Rules: Amendment 1 in [fair_price_preregistration.md](fair_price_preregistration.md). **Exploratory: "
             "nothing here is a result.** Ranges are 95%, resampling games. DraftKings and FanDuel prices are timed by `last_update`; every week uses today's Novig fee.")]

    # G1, G2 by recipe
    rows, clean_rows = [], []
    for r in F.RECIPES_A1:
        if r.method == "worst":
            continue
        g1, g2, clean, m = done[("g", r.name)]
        c = [A.slope_boot([x["gap"] for x in clean], [x[k] for x in clean], [x["game_id"] for x in clean]) for k in ("same", "clean")]
        clean_rows.append([r.name, r.method, len(clean), len({x["game_id"] for x in clean}), pc(c[0], 1), pc(c[1], 1)])
        a = A.slope_boot([x["gap"] for x in g1], [x["novig_move"] for x in g1], [x["game_id"] for x in g1])
        fm = [x for x in g1 if x["fair_move"] is not None]
        b = A.slope_boot([x["gap"] for x in fm], [x["fair_move"] for x in fm], [x["game_id"] for x in fm])
        w = A.weight_boot([x["fair"] for x in g2], [x["novig"] for x in g2], [x["y"] for x in g2], [x["game_id"] for x in g2])
        ll = [[F.log_loss(x[c], x["y"]) for x in g2] for c in ("fair", "novig")]
        rows.append([r.name, r.method, a["n"] if a else len(g1), a["games"] if a else "", pc(a, 1), f"{b['n']}: {pc(b, 1)}" if b else len(fm), w["n"], w["games"], pc(w, 1),
                     f"{np.mean(ll[0]):.5f}", f"{np.mean(ll[1]):.5f}"])
        if r is R1:
            keep = (g1, g2, a, w, m)
    text += ["## G1 and G2, every recipe", ("G1: Novig's move per 1 point of gap; above zero = Novig moves toward the sportsbooks. G2: weight on the fair price; 0 = Novig's own "
             "price is enough, 1 = the fair price is enough."),
             table(["Recipe", "House cut", "G1 props", "Games", "G1 slope [95%]", "Sportsbooks' move per 1 of gap", "G2 props", "Games", "G2 weight [95%]", "Log loss, fair", "Log loss, Novig"], rows)]
    g1, g2, a1, w1, m1 = keep
    text += ["## Added after seeing G1: is it only noise in Novig's first price?", ("G1 uses Novig's first price twice, in the gap and in the move. If that one price was odd, "
             "Novig seems to move toward the sportsbooks when it is only returning to normal. The last column starts the move at Novig's next saved price, so the first price is used once. "
             "Both columns use the same props (three or more saved Novig prices). The mirror column and the gap-speed table share the same flaw."),
             table(["Recipe", "House cut", "Props", "Games", "G1 slope as registered", "G1 slope, move from the next price"], clean_rows)]
    split = []
    for name, key in (("week", "week"), ("market", "market")):
        for v in sorted({x[key] for x in g2}):
            x, z = [q for q in g1 if q[key] == v], [q for q in g2 if q[key] == v]
            split.append([f"{name} {v}", len(x), pc(A.slope_boot([q["gap"] for q in x], [q["novig_move"] for q in x], [q["game_id"] for q in x]), 1), len(z),
                          pc(A.weight_boot([q["fair"] for q in z], [q["novig"] for q in z], [q["y"] for q in z], [q["game_id"] for q in z], n=2000), 1) if len({q["game_id"] for q in z}) > 4 else "too few games"])
    text += [f"Typical size of the gap (standard deviation): {100 * np.std([x['gap'] for x in g1]):.2f} points on G1 props; median time between the two Novig books "
             f"{np.median([x['hours'] for x in g1]):.1f} hours.", table(["R1 split", "G1 props", "G1 slope [95%]", "G2 props", "G2 weight [95%]"], split),
             "## How fast a gap closes (R1)", speed_table(A.speed_rows(m1))]

    # flags
    rows = []
    for r in F.RECIPES_A1:
        got = done[("flags", r.name)]
        rows.append(flag_row(f"{r.name} ({r.method})", *got))
        if r is R1:
            main_rows, _, main_others = got
    text += ["## Flags by recipe", table(HEAD, rows)]
    rows = [flag_row(n, *done[("variant", n)]) for k, n in JOBS if k == "variant"]
    for cap in (1, 3, 5):
        n, kept = Counter(), []
        for r in sorted(main_rows, key=lambda r: r["flag_utc"]):
            n[r["game_id"]] += 1
            if n[r["game_id"]] <= cap:
                kept.append(r)
        rows.append(flag_row(f"At most {cap} flag{'s' if cap > 1 else ''} a game", kept, [], main_others))
    text += ["## Variants of R1", table(HEAD, rows)]

    # flag details
    mv = Counter(F.line_move(st, r) for r in main_rows if r["clv"] is None or r["ladder_close"])
    text += ["## The R1 flags in detail", "Sportsbooks' line at the close, flags with no close or a moved line: " + (", ".join(f"{k}: {v}" for k, v in mv.items()) or "none")
             + f". Old closes that needed the ladder: {sum(bool(r['ladder_close']) for r in main_rows)}. Outside closes by venue: "
             + (", ".join(f"{k}: {v}" for k, v in Counter(r["out_venues"] for r in main_rows if r["out_venues"]).items()) or "none") + "."]
    tr = pl.concat([pl.read_parquet(p) for p in sorted(glob.glob(str(ROOT / "data/cache/novig_trades/*.parquet")))]).with_columns(
        ts=pl.col("timestamp").str.to_datetime(time_zone="UTC"))
    ids = {(*b["key"], b["line"]): b for b in extra}
    tk = tr.filter(pl.col("side") == "TAKER").with_columns(p=pl.col("cost") / pl.col("qty"))
    seen = hit = 0
    for r in main_rows:
        b = ids[(r["game_id"], r["nkey"], r["market"], r["line"])]
        q = tk.filter(pl.col("outcomeId") == b[f"{r['side']}_id"], pl.col("ts").is_between(r["flag_utc"] + A.MIN, r["flag_utc"] + 5 * A.MIN))
        raw = min((x for x in st.novig[(r["game_id"], r["nkey"], r["market"], r["line"])] if x[0] == r["flag_utc"]))[3 if r["side"] == "over" else 4]
        seen += q.height > 0
        hit += q.filter(pl.col("p") <= raw + 1e-9).height > 0
    text += [f"Public trades 1-5 minutes after the flag: {seen} of {len(main_rows)} flags had someone buying that side, {hit} at our price or less. No trade does not mean the price was gone."]
    ros = nfl.load_rosters_weekly(seasons=[2026]).filter(pl.col("position").is_in(list(SKILL)))
    skill = defaultdict(set)
    for r in ros.iter_rows(named=True):
        skill[(r["week"], r["team"])].add(norm_name(r["full_name"]))
    inj, tag = statuses(), Counter()
    for r in main_rows:
        who = oc.player(r["game_id"], r["nkey"])
        r["kick"] = st.kick[r["game_id"]]
        r["news"] = news(r, who[1], inj, skill) if who else None
        tag[r["news"]] += 1
    text += [f"Injury status changed near the flag (player or a QB, RB, WR or TE teammate): yes {tag[True]}, no {tag[False]}, unknown {tag[None]}."]
    probs, have = engine_probs("B"), []
    for r in main_rows:
        who = oc.player(r["game_id"], r["nkey"])
        d = probs.get((r["game_id"], who[0], r["market"])) if who else None
        p = p_side(d, r["line"], r["side"]) if d else None
        if p is not None:
            have.append((r, p > r["cost"]))
    text += [f"Engine B-1.1 forecast available for {len(have)} flags: liked {sum(k for _, k in have)} ({record([r for r, k in have if k])}), "
             f"not liked {sum(not k for _, k in have)} ({record([r for r, k in have if not k])}).",
             "## Fair-price recipes against outcomes", loss_tables(st, oc)]

    b_table, _ = maker_b(st, oc, extra, tr)
    text += ["## Maker Part B: our own resting offers (R1 fair price)", ("One 10-contract offer ($10 of payout) per player, market, side and game. A fill needs 10 contracts traded strictly below our "
             "price. Prices are rounded down to a price level seen in Novig's saved books, because Novig accepts only set levels (the amendment said a tenth of a cent)."), b_table]

    # power: standard error scales with 1/sqrt(games)
    t1 = A.matched_diff(main_rows, main_others)
    t2r = [r for r in main_rows if r["t2"] is not None]
    t2 = A.game_boot([r["t2"] for r in t2r], [r["game_id"] for r in t2r]) if t2r else None
    pw = []
    for n, b, sc in (("G1 slope", a1, 1), ("G2 weight", w1, 1), ("T1, %", t1, 100), ("T2, points", t2, 100)):
        if b and b["games"] < FEW:
            pw.append([n, b["games"], "too few games to say", "", ""])
        elif b:
            se = b["se"] * math.sqrt(b["games"] / 272)
            pw.append([n, b["games"], f"{sc * b['se']:.3f}", f"{sc * se:.3f}", f"{sc * (2.241 + .842) * se:.2f}"])
    text += ["## What a full 2027 season could detect", ("Assumes every one of 272 games gives as many props as a game did here. 80% power, one-sided 0.05/4 (the strictest Holm step)."),
             table(["Test", "Games here", "Standard error here", "With 272 games", "Smallest effect found 80% of the time"], pw)]
    n = {v: len(st.reads.get(v, {})) for v in A.OUTSIDE}
    text += ["## Inputs", "Player-market-games read: " + ", ".join(f"{k} {v}" for k, v in n.items()) + f". Novig lines: {len(st.novig)}; Novig books: {sum(map(len, st.novig.values()))}."]
    OUT.write_text("\n\n".join(text) + "\n")
    print(OUT.read_text())


if __name__ == "__main__":
    main()

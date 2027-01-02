"""The eleven pages listed under More, one function per page. Each returns the page's HTML; every number comes from `data` (dashboard.load) through the same
helpers the trackers use. The pieces they are built from are in ui.py."""
from __future__ import annotations

import datetime as dt
import json
import math
from pathlib import Path
from urllib.parse import quote

import polars as pl

from nflbet import dashboard as D
from nflbet.audit import board as Bd
from nflbet.gamesim import mix_live as Mx
from nflbet.gamesim import mix_v2 as M2
from nflbet.props import agreement as AG
from nflbet.props import agreement_added as AD
from nflbet.props import live as Lv
from nflbet.props import market_ev as Mev
from nflbet.site import field as F
from nflbet.site import grid as G
from nflbet.site import parts as P
from nflbet.site import ui as U
from nflbet.site.trade import NICK
from nflbet.site.tabs import LOWER, MARKET, Ctx, link, mix_details, mix_rows, short, when
from nflbet.sources.ids import TEAMS
from nflbet.ui import agree as Ag
from nflbet.ui import proptypes as Pt
from nflbet.ui import settle as Sl
from nflbet.ui import trends as Tr
from nflbet.ui import weather as Wx

esc, num, share, pct, signed = P.esc, P.num, P.share, P.pct, P.signed
NOT_PASSED = "<p>These have not passed a test on new games. Each page records what a rule or model selected, and none is a recommendation.</p>"
KICK_ONLY = "%Y-%m-%d %H:%M"


def said(side: str, line, market: str) -> str:
    return f"{str(side).lower()} {float(line):g} {LOWER.get(market, market)}"


def ranged(x: dict | None) -> str:
    """The 95% range in words, with what it means when it spans zero."""
    if not x or x.get("lo") is None:
        return "<p>Too few results for a 95% range.</p>"
    luck = "Luck can explain this. " if x["lo"] <= 0 <= x["hi"] else ""
    return f'<p>{luck}The 95% range for the true return is {P.span_text(x["lo"], x["hi"])}, resampling whole games.</p>'


def name_of(k: str) -> tuple[str, str]:
    """A tracker's short name, and what narrows it."""
    nm = Pt.TRACKERS[k][0].replace(" paper fills at Novig", "").replace(", main lines only", "")
    return nm, "main lines only" if k.endswith("_main") else ""


def frow(k: str, x: dict, name: str = "", sub: str = "", unit: str = "bets", cls: str = "", href: str = "") -> dict:
    return {"name": esc(name or name_of(k)[0]), "sub": sub or f'{x["n"]:,} {unit[:-1] if x["n"] == 1 else unit}, {P.record(x["W"], x["L"])}', "v": x["roi"], "lo": x["lo"], "hi": x["hi"],
            "thin": Pt.verdict(x) in ("thin", "none"), "cls": cls, "href": href}


def kicks(c: Ctx) -> dict[tuple, str]:
    """(week, the two teams) -> kickoff, from every tracker file that has both."""
    out = {}
    for k in ("ats_runs", "mix_rec", "rec"):
        f = c.d.get(k)
        if f is not None and f.height and {"week", "away", "home", "start_time"} <= set(f.columns):
            for w, a, h, t in f.select("week", "away", "home", "start_time").unique().iter_rows():
                out[(int(w), frozenset(F.FIX.get(q, q) for q in (a, h)))] = t
    return out


def money(v: float) -> str:
    return ("+" if v >= 0 else "−") + f"${abs(v):,.0f}"


# ------------------------------------------------------------------------------------------------ props mix

def past_week(c: Ctx, rec: pl.DataFrame) -> str:
    """One earlier week's recorded picks: a block a game, closed, with its rows inside. The script counts each game's record and units
    from the rows, so the prop type tabs can narrow them. Units and prices are the record's own, at DraftKings."""
    games: dict[tuple, list[dict]] = {}
    for x in rec.to_dicts():
        games.setdefault((x["start_time"], x["away"], x["home"]), []).append(x)
    out = ""
    for (t, a, h), gr in sorted(games.items(), key=lambda kv: kv[0][:2]):
        li = ""
        for x in sorted(gr, key=lambda x: (x.get("team") or "", x["player"], x["market"])):
            res, units, actual = x["result"], num(x.get("units")), num(x.get("actual"))
            end = U.outcome(res, True, True) + (f' <span class="s">{actual:g}</span>' if actual is not None else "")
            li += U.pick(U.face(c, x["player_id"], x.get("team")), x["player"], esc(said(x["side"], x["line"], x["market"])),
                         [U.gap(D.break_even(float(x["odds"])), float(x["p_side"]), None), U.val(units, signed(units, 2)) if units is not None else "–"],
                         P.odds(float(x["odds"])), U.book("DraftKings"), end, data=f'data-k="{x["market"]}" data-res="{esc(res or "")}" data-u="{units if units is not None else ""}"')
        out += (f'<details class="wg"><summary class="pk">{U.pair(a, h)}<span class="n"><b>{esc(a)} at {esc(h)}</b><span class="sb">{short(t)}</span></span>'
                f'<span class="p"><b data-rec></b></span><span class="e" data-units></span><span class="go">{U.RIGHT}</span></summary>'
                + U.listing(li, ["Pick", "Model's chance", "Units", "DraftKings", "Result"], "minmax(90px,170px) 56px 80px 84px") + "</details>")
    return out


def mix(c: Ctx) -> str:
    d = c.d
    runs, rec = d["mix_runs"], d["mix_rec"]
    tip = "<p>DraftKings' price blended with our game simulator. Every side the mix gives 55% or more is recorded. The rules are frozen.</p>" + NOT_PASSED
    if not runs.height:
        return U.page("mix", tip, U.note("No runs yet."))
    m = c.per.get("M", {}).get("all") or Pt.cell([])
    r = rec.with_columns(pl.col("units").cast(pl.Float64), pl.col("odds").cast(pl.Float64)) if rec.height else rec
    tot = D.summarize(r.with_columns(pl.col("odds").map_elements(D.break_even, return_dtype=pl.Float64).alias("be"))) if r.height else D.summarize(pl.DataFrame())
    g = r.filter(pl.col("result").is_in(["W", "L"])) if r.height else r
    ub = float(g["units_best"].cast(pl.Float64).sum()) if g.height and "units_best" in g.columns else None
    try:
        j = Mx.judge(d["mix_props"], runs)
    except Exception:  # noqa: BLE001 - stats feed unavailable
        j = {"n": 0}
    left = U.acc(P.record(tot["W"], tot["L"], tot["P"]), f'{U.val(tot["units"], f"""{signed(tot["units"], 2)} units, {pct(m["roi"])}""")} at DraftKings this season' if g.height else "No pick is graded yet",
                 ranged(m) + f'<p>The picks won {share(tot["win"])} and the DraftKings prices needed {share(tot["be"])}.</p><p>Judged once after week 18, on weeks 10 to 18 and on log loss. Week 9 is in this record but not in that test. On 2025 the mix beat DraftKings\' own price on '
                 "log loss, mostly by recalibrating it, and its 55%+ sides returned −0.3%.</p>")
    rows = mix_rows(c)
    wk = int(runs["week"].cast(pl.Int64).max())
    open_ = [x for x in rows if not c.started(x["start_time"]) and x["result"] == "pending"]
    up, mk, both = sum(x["_mev"] > 0 for x in rows), sum(x["_kev"] > 0 for x in rows), sum(x["_mev"] > 0 and x["_kev"] > 0 for x in rows)
    books = sorted({x["_book"] for x in rows}, key=lambda b: (b != "DraftKings", b))
    games = dict.fromkeys((x["away"], x["home"]) for x in sorted(rows, key=lambda x: x["start_time"]))
    ctl = ('<div class="ctl" data-list="mixl"><div class="vw">' + U.tabs("chk", [("all", f"All <span>{len(rows)}</span>"), ("model", f"Model EV <span>{up}</span>"), ("market", f"Market EV <span>{mk}</span>"), ("both", f"Both <span>{both}</span>")], "Checks") + '</div><div class="flt">'
           + U.pickone("game", "Game", [("all", "All games"), ("up", "Still to come")] + [(a + h, f"{esc(a)} at {esc(h)}") for a, h in games]) + U.pickone("book", "Best price at", [("all", "Any book")] + [(b, esc(b)) for b in books])
           + U.pickone("min", "Edge", [("-99", "Any")] + [(str(k), f"{k}% or more") for k in range(5)]) + U.pickone("at", "Priced at", [("best", "Best price"), ("dk", "DraftKings")])
           + U.pickone("nv", "Quoted by", [("0", "Any number")] + [(str(k), f"{k} or more") for k in range(2, max([x["_nv"] for x in rows] or [1]) + 1)])
           + U.pickone("sort", "Sort", [("game", "Game"), ("edge", "Best-price edge"), ("dk", "DraftKings edge"), ("mev", "Model EV"), ("kev", "Market EV")], "data-sort") + '</div></div><p class="nt" aria-live="polite" data-cnt="mixl"></p>')
    out = ""
    by: dict[tuple, list[dict]] = {}
    span = max([0.04] + [abs(x["_p"] - x["_cost"]) for x in rows])
    for x in rows:
        by.setdefault((x["start_time"], x["away"], x["home"]), []).append(x)
    for (t, a, h), gr in sorted(by.items(), key=lambda kv: kv[0][:2]):
        li = ""
        for x in sorted(gr, key=lambda x: -(x["_p"] - x["_cost"])):
            rid, st, e = f'mix-w{x["week"]}-{x["player_id"]}-{x["market"]}', c.started(x["start_time"]), x["_p"] - x["_cost"]
            two = x["_mev"] > 0 and x["_kev"] > 0
            end = U.chip(e, signed(e * 100, 1, "%")) if not st and x["result"] not in P.GLYPH else U.outcome(x["result"], st, x.get("an_game_id") in c.final) + (f' <span class="s">{float(x["actual"]):g}</span>' if num(x.get("actual")) is not None else "")
            li += U.pick(U.face(c, x["player_id"], x.get("team") or c.team(x)), x["player"], esc(said(x["side"], x["line"], x["market"])), [U.gap(x["_cost"], x["_p"], x["_fair"], span), U.val(x["_mev"], pct(x["_mev"])), U.val(x["_kev"], pct(x["_kev"]))],
                         P.odds(x["_odds"]), U.book(x["_book"]), end, rid, "",
                         f'data-model="{int(x["_mev"] > 0)}" data-market="{int(x["_kev"] > 0)}" data-both="{int(two)}" data-book="{esc(x["_book"])}" data-nv="{x["_nv"]}" data-up="{int(not st)}" '
                         f'data-edge="{e * 100:.2f}" data-dk="{(x["_p"] - x["_dkbe"]) * 100:.2f}" data-mev="{x["_mev"]:.4f}" data-kev="{x["_kev"]:.4f}"')
            c.templates.append(mix_details(c, rid, x))
            c.search.append({"t": x["player"], "s": f'{x["side"]} {x["line"]:g} {LOWER.get(x["market"], x["market"])}, week {x["week"]}, props mix', "k": f'{x.get("team") or ""} {x["away"]} {x["home"]}', "h": f"#mix/pick-{rid}"})
            if not st and x["result"] == "pending":
                c.board.append({"src": "Mix", "r": x, "open": rid, "key": (x["player_id"], x["market"], x["side"], float(x["line"])), "start": x["start_time"], "away": x["away"], "home": x["home"], "name": x["player"], "team": c.team(x),
                                "bet": esc(said(x["side"], x["line"], x["market"])), "price": P.odds(x["_odds"]), "ven": x["_book"], "p": (x["_cost"], x["_fair"], x["_p"]), "news": [], "both": two})
        out += f'<section class="gm" data-g="{esc(a)}{esc(h)}" data-n="{esc(a)} at {esc(h)}"><h3 class="gp"><b>{U.pair(a, h)}{esc(a)} at {esc(h)}</b><span>{short(t)}</span></h3><div class="in">{li}</div></section>'
    now = ctl + U.listing(out, ["Pick", "Model's chance", "Model EV", "Market EV", "Price", "Edge"], "clamp(90px,19cqi,190px) 72px 76px 84px 78px", 24, "mixl") if rows else U.note("No side is at 55% or more this week.")
    old = r.filter(pl.col("week").cast(pl.Int64) != wk) if r.height else r
    c.d["week_files"] = {w: past_week(c, old.filter(pl.col("week").cast(pl.Int64) == w)) for w in sorted({int(w) for w in old["week"]})} if old.height else {}
    body, choose = f"<div data-cur>{now}</div>", ""
    if c.d["week_files"]:                                        # an earlier week's rows are a file of their own, read when that week is chosen
        kinds = [k for k, _ in sorted(old.group_by("market").len().iter_rows(), key=lambda kv: (-kv[1], kv[0]))]
        tabs = U.tabs("kind", [("all", "All <span></span>")] + [(k, f"{MARKET.get(k, k)} <span></span>") for k in kinds], "Prop type")
        body += f'<div data-past hidden><div class="vw">{tabs}</div><p class="nt" data-total aria-live="polite"></p><div data-games></div></div>'
        choose = U.pickone("week", "Week", [(str(w), str(w)) for w in sorted({*c.d["week_files"], wk})], chosen=str(wk))
    left += U.sec(f"Week {wk} picks", body,
                  f'<p data-cur>Prices are from the run saved {when(max(x["run_utc"] for x in rows)) if rows else "–"} ET.</p><p>The bar runs from the chance the price needs, the yellow line, to the mix\'s chance. Green means the mix is above it. Past the line the grass is lit.</p>'
                  "<p data-cur>The Model EV and Market EV tabs keep the picks where that figure is above 0.</p><p data-cur>Model EV is the model's view, not a measured edge: the mix has not beaten DraftKings on return. Market EV is line shopping, not a forecast, and is unvalidated: a pre-registered test on 2025 found too few bets to tell.</p>", choose, sid="mix-week")
    right = ""
    if g.height:
        s = g.with_columns(pl.col("units_best").cast(pl.Float64) if "units_best" in g.columns else pl.lit(None).alias("units_best")).group_by("week", "start_time", "away", "home").agg(pl.col("units").sum(), pl.col("units_best").sum(), pl.len().alias("n")).sort("start_time", "away").to_dicts()
        gs = [(int(q["week"]), f'{q["away"]} at {q["home"]}, {q["n"]} pick{"" if q["n"] == 1 else "s"}', q["units"]) for q in s]
        right += U.sec("Units this season", U.line(U.running(gs, "u", [q["units_best"] for q in s] if ub is not None else None, "At the best price"), f'Units after each of {len(s)} games, ending at {signed(tot["units"], 2)} at DraftKings' + (f" and {signed(ub, 2)} at the best price" if ub is not None else ""), name="At DraftKings")
                       + U.facts([("At DraftKings", U.val(tot["units"], signed(tot["units"], 2))), ("At the best price", U.val(ub, signed(ub, 2)) if ub is not None else "–"), ("Best price return", pct(ub / g.height) if ub is not None else "–")]),
                       "<p>1 unit per pick. The bars are the units won or lost each week at DraftKings. The best price is recorded only: the tracker is graded at DraftKings.</p>")
    mp = [[round(x["_kev"] * 100, 2), round(x["_mev"] * 100, 2), x["player"], said(x["side"], x["line"], x["market"]), P.odds(x["_odds"]) + " " + x["_book"], f'mix-w{x["week"]}-{x["player_id"]}-{x["market"]}'] for x in open_]
    if mp:
        right += U.sec("Where the model and the market agree", P.chart("map", mp, f"{len(mp)} open picks placed by market EV across and model EV up. {sum(a > 0 and b > 0 for a, b, *_ in mp)} are positive on both."),
                       "<p>Each square is an open pick at its best price. Up means the model likes it more, right means the price is better than the market's. The yellow lines are 0. Tap a square for the pick.</p>")
    km, fr = c.trend["charts"][2], Mev.forward_rows(rec, d.get("mix_best"))
    if fr.height:
        fs = []
        for col, nm, sub in (("market_ev", "Rule K", "market EV above 0"), ("model_ev", "Rule Mo", "model EV above 0")):
            x = fr.filter(pl.col(col) > 0)
            w, l, u = int((x["units"] > 0).sum()), int((x["units"] <= 0).sum()), float(x["units"].sum())
            fs.append([f'{nm}<span class="s"> {sub}</span>', P.record(w, l), (U.val(u, signed(u, 2)), u), pct(float(x["units"].mean())) if x.height else "–"])
        right += U.sec("Does either check pay?", P.chart("lines", plain_words(km), PLAIN["kmo"]) + U.table(["Keeps picks with", "Record", "Units", "Return"], fs),
                       f'<p>{esc(km["note"])}</p><p>Weeks 11 to 18 at the best price. The test was written down in advance and is judged once, after week 18: 30 or more bets, 5 or more weeks, and a range above zero.</p>')
    vt = Mx.venue_table(d.get("mix_best"))
    if vt.height:
        n = int(vt["quoted"].max())
        right += U.sec("Who has the best price?", U.table(["Sportsbook", "Cheapest", "Of all picks", "Cents"], [[f'<span class="bn">{U.book(v["venue"])}{esc(v["venue"].replace(" (ParlayAPI)", ""))}</span>', (f'{v["cheapest"]:,}<span class="s"> of {v["quoted"]:,}</span>', v["cheapest"]),
                       (f'<span class="mb"><i style="width:{v["cheapest"] / n * 100:.0f}%"></i></span>{share(v["cheapest"] / n)}', round(v["cheapest"] / n, 4)), (U.val(v["cents_vs_dk"], signed(v["cents_vs_dk"], 2)), v["cents_vs_dk"])] for v in vt.iter_rows(named=True)]),
                       f"<p>{n:,} picks this season, each at its last run before kickoff, fees included. Cheapest counts ties, out of the picks that sportsbook quoted. Positive cents means cheaper than DraftKings per $1 of payout.</p><p>An exchange counts only with $10 or more behind its price. ProphetX includes its 2% commission and never enters the recorded best price.</p>")
    cl = d.get("mix_clv")
    if cl is not None and cl.height:
        rs = []
        for src, nm in (("pinnacle", "Pinnacle"), ("dk", "DraftKings"), ("fd", "FanDuel")):
            v = cl.filter(pl.col("source") == src)["clv_ev"].cast(pl.Float64, strict=False).drop_nulls()
            if v.len():
                rs.append([nm, f"{v.len():,}", (U.val(float(v.mean()), pct(float(v.mean()))), float(v.mean())), share(float((v > 0).mean()))])
        if rs:
            ch = c.trend["charts"][4]
            right += U.sec("Against the closing line", P.chart("lines", plain_words(ch), PLAIN["clv"]) + U.table(["Close from", "Picks", "Average", "Above zero"], rs),
                           f'<p>{esc(ch["note"])}</p><p>What each pick at DraftKings\' price would return if that sportsbook\'s closing price is the truth. Record only. A pick has a close only if someone started the closing-price job before kickoff.</p>')
    if j.get("n"):
        right += U.sec("Log loss", U.facts([("Mix", f'{j["ll_mix"]:.4f}'), ("DraftKings", f'{j["ll_dk"]:.4f}'), ("Props", f'{j["n"]:,}')]), "<p>How well each one's chances fit what happened, from week 10 on. Lower is better. This is what the tracker is judged on after week 18.</p>")
    right += U.more("Rules and sources", U.why(["Weights were fit on 2024. " + link("docs/mix_live_rules.md", "Tracker rules") + ".", "Market EV: the median of the other sportsbooks' chances without the bookmaker's cut, leaving out the one with the best price. It falls back to DraftKings when fewer than two others quote both sides. A test on 2025 found too few bets to tell. "
                    + link("docs/market_ev_report.md", "Report") + ".", "Closing-line value: " + link("docs/props_clv_rules.md", "rules") + "."]))
    c.records["mix"] = {"rec": P.record(tot["W"], tot["L"], tot["P"]), "open": len(open_)}
    return U.page("mix", tip, left, right)


# ------------------------------------------------------------------------------------------------ outliers

def matchup(game) -> str:
    return esc(" at ".join(x.strip() for x in str(game).split("@")))


def kind(k) -> str:
    """What a prop's number counts. A spread or a total already says it in its name."""
    return esc(str(k)[5:].lower()) + ", " if str(k).startswith("Prop ") else ""


def letters(game) -> tuple[str, str]:
    a = [TEAMS.get(x.strip(), x.strip()) for x in str(game).split("@")]
    return a[0], a[-1]


def outliers(c: Ctx) -> str:
    d, s = c.d, c.d.get("out_sum") or {}
    tip = "<p>Sides where one sportsbook's price stands clear of the rest: 5% better than the next best and 3% better than Pinnacle's fair price.</p>" + NOT_PASSED
    rec = d.get("out_rec")
    cl = [float(v) for v in rec["clv_power"].to_list() if num(v) is not None] if rec is not None and rec.height else []
    left = U.note("No side has a closing price yet.")
    if s.get("graded"):
        ci, weeks = s.get("ci"), s.get("by_week", {})
        left = U.acc(U.val(s["mean_clv"], pct(s["mean_clv"])), "average closing value a side",
                     f'<p>Closing value is Pinnacle\'s closing fair chance over the recorded price, minus 1. Above zero means the recorded price was better than the close.</p><p>95% range: {f"{pct(ci[0])} to {pct(ci[1])}" if ci else "none yet, it needs two weeks of closes"}.</p>')
        left += U.hist(cl, 0.01, 0.09, s["mean_clv"], f'{len(cl)} closing values, {sum(v > 0 for v in cl)} above zero', ("Close was better", "Recorded price was better"))
        left += U.facts([("Beat the close", f'{share(s["share_pos"])}<span class="s"> of {s["graded"]:,}</span>'), ("Recorded", f'{s["recorded"]:,}<span class="s">, {s["no_close"]:,} with no close</span>'), ("Weeks with closes", f'{len(weeks)}<span class="s">, week {", ".join(weeks)}</span>')])
    right = U.sec("Not judged in 2026", U.note("<b>This test could not be judged in 2026.</b> It needs sides with a Pinnacle close from 5 or more weeks, and at most 4 can have them by week 18. Under the rule as first written that counts as a fail; on 2026-12-22, after seeing the week count, Will chose to record it as not judged. "
                                               "The record keeps running for information only.")) if s.get("graded") else ""
    cur, stamp, n_open = d.get("out_cur"), c.now.strftime("%Y-%m-%dT%H:%M:%SZ"), 0
    if cur is None or not cur.height:
        body = U.note("No poll yet.")
    else:
        at = when(cur["poll_utc"][0])
        live = cur.filter(pl.col("starts") > stamp) if "starts" in cur.columns else None
        if live is None:
            body = U.note(f"Nothing qualified at the last poll, {at} ET.")
        elif not live.height:
            body = U.note(f"All {cur.height} sides from the last poll, {at} ET, are in games that have kicked off.")
        else:
            li = ""
            for i, r in enumerate(sorted(live.to_dicts(), key=lambda r: -(num(r["edge_power"]) or 0))):
                cost, fair, gap = num(r["best_cost"]), num(r["fair_power"]), num(r["gap_next"])
                rid, nxt, teams = f"out-{i}", min(cost * (1 + gap), 0.999), [x.strip() for x in str(r["game"]).split("@")]
                li += U.pick(U.pair(*letters(r["game"])), str(r["side"]), f'{kind(r["kind"])}{matchup(r["game"])}, {short(r["starts"])}', [], P.american(cost), U.book(r["venue"]), U.chip(num(r["edge_power"]) or 0, pct(num(r["edge_power"]))), rid)
                body_ = P.dl([("Best price", f'{P.american(cost)} at {esc(r["venue"])}'), ("Next best", P.american(nxt)), ("Gap", pct(gap)), ("Pinnacle fair price", P.american(fair)), ("Edge, power method", pct(num(r["edge_power"]))),
                              ("Edge, proportional method", pct(num(r["edge_mult"]))), ("Available", f'${num(r["best_depth"]):,.0f}' if num(r["best_depth"]) is not None else "–"), ("Pinnacle move since first seen", f'{signed(num(r["move_pp"]), 1)} pts' if num(r["move_pp"]) is not None else "–")])
                c.templates.append(P.details(rid, f'{matchup(r["game"])}, {when(r["starts"])} ET', str(r["side"]), esc(r["kind"]), body_ + f'<p class="cap">{link("docs/outliers_live_rules.md", "Rules")}.</p>'))
                c.search.append({"t": str(r["side"]), "s": f'{matchup(r["game"])}, outlier', "h": f"#outliers/pick-{rid}"})
                c.board.append({"src": "Outliers", "r": r, "open": rid, "key": ("out", i), "start": r["starts"], "away": teams[0], "home": teams[-1], "name": str(r["side"]), "team": "", "bet": esc(r["kind"]), "price": P.american(cost), "ven": r["venue"], "news": []})
                n_open += 1
            body = U.listing(li, ["Side", "Price", "Edge"], "84px 74px", 12) + U.note(f"Poll at {at} ET. Edge is how far Pinnacle's fair chance sits above what the price needs.")
    right = U.sec("At the last poll", body, "<p>Pinnacle is polled only when someone starts the job by hand, so this list is as old as its poll time. DraftKings and FanDuel prices count only when under 60 minutes old.</p>", sid="now") + right
    if rec is not None and rec.height:
        li = ""
        new, has = rec.sort("first_utc", descending=True), pl.col("status") == "graded"
        for r in pl.concat([new.filter(has).head(40), new.filter(~has).head(40)]).sort("first_utc", descending=True).to_dicts():
            v, e = num(r.get("clv_power")), num(r["edge_power"])
            li += U.pick(U.pair(*letters(r["game"])), str(r["side"]), kind(r["kind"]) + " at ".join(map(esc, letters(r["game"]))) + f'<span class="ph1">, {when(r["first_utc"]).rsplit(",", 1)[0]}</span>', [when(r["first_utc"]), pct(e)], P.american(num(r["best_cost"])), U.book(r["venue"]),
                         U.chip(v, pct(v), .06) if v is not None else f'<span class="s">{esc(str(r["status"]).replace("_", " "))}</span>', data=f'data-k="{"yes" if r["status"] == "graded" else "no"}"')
        left += U.sec("Recorded sides", U.only("close", "outl", [("all", "Latest"), ("yes", "With a closing price"), ("no", "Without one")], "Closing price") + U.listing(li, ["Side", "Recorded (ET)", "Edge", "Price", "Closing value"], "150px 60px 84px 96px", 12, "outl"), "<p>The latest 40 with a closing price and the latest 40 without one, newest first. Each side is recorded the first time it qualifies.</p>")
    c.records["outliers"] = {"rec": pct(s.get("mean_clv")) if s.get("graded") else "–", "open": n_open, "tag": "vs close"}
    right += U.more("Rules and sources", U.why([f'Compared: DraftKings, FanDuel, Novig, Kalshi and Polymarket US, with Pinnacle included in the next-best comparison. The 3% edge has to hold under both ways of removing the bookmaker\'s cut. {link("docs/outliers_live_rules.md", "Rules")}.',
                    "The job skips a start under 15 minutes after the last poll and stops at 55 PinnRadar calls a day. A side has no close when the job has no Pinnacle quote within 30 minutes of kickoff or the line moved."]))
    return U.page("outliers", tip, left, right)


# ------------------------------------------------------------------------------------------------ weather

def weather(c: Ctx) -> str:
    tip = "<p>Two frozen rules take the under when wind or rain is in the forecast. They keep separate records and are never pooled.</p>" + NOT_PASSED
    games, bad = {}, ""
    try:
        games = {g["game_id"]: g for g in Sl.script("wind_live").schedule()}
    except Exception as e:  # noqa: BLE001 - the picks still show, without results
        bad = U.note(f"Results are not shown: nflverse could not be read when this page was built ({esc(type(e).__name__)}).", "w")
    dots, panels, rl = [], [], []
    for name, k, title, rules, about in Wx.TRACKERS:
        try:
            rows = Wx.picks(Sl.script(name), k, games)
        except Exception as e:  # noqa: BLE001
            panels.append(f'<h2 class="ph">{esc(title)}</h2>' + U.note(f"This tracker could not be read ({type(e).__name__})."))
            continue
        ko = lambda r: Lv.parse_ts(r["kickoff_utc"]) if r["kickoff_utc"].count(":") > 1 else dt.datetime.fromisoformat(r["kickoff_utc"].replace("Z", "+00:00"))
        rows = sorted(rows, key=ko)
        done = [r for r in rows if r["result"] in ("W", "L", "P")]
        w, l, p = (sum(r["result"] == q for r in done) for q in ("W", "L", "P"))
        x = Pt.cell([{"game": r["game_id"], "result": r["result"], "profit": float(r["units"]), "stake": 1.0} for r in done])
        u = sum(float(r["units"]) for r in done)
        li = ""
        for r in reversed(rows):
            fc = f'{float(r["forecast_kn"]):.1f} knots' if k == "forecast_kn" else f'{float(r["wind_mph"]):.1f} mph ({float(r["wind_mph"]) * 0.868976:.1f} knots), {float(r["precip_mm"] or 0):.1f} mm rain or snow'
            pv = r.get("points")
            under = r["line"] - pv if pv is not None and r["line"] is not None else None
            if under is not None:
                dots.append([float(r["forecast_kn"]) if k == "forecast_kn" else round(float(r["wind_mph"]) * 0.868976, 1), under, f'{r["away_team"]} at {r["home_team"]}, week {r["week"]}', f'{pv:g} points, total {r["line"]:g}', 0 if k == "forecast_kn" else 1])
            tr = U.stretch(under / 30, f'<b>{abs(under):g}</b> {"under" if under > 0 else "over"}' if under else "On the total", f'{abs(under):g} points {"under" if under > 0 else "over"} the total') if under is not None else ""
            li += U.pick(U.pair(r["away_team"], r["home_team"]), f'{r["away_team"]} at {r["home_team"]}', f'under {r["line"]:g}, {fc}<span class="ph1">, week&nbsp;{esc(r["week"])}</span>', [f'Week {esc(r["week"])}', tr, f"{pv:g}" if pv is not None else "–"], P.odds(num(r["under_price"])), U.book(r.get("book")), U.outcome(r["result"], ko(r) <= c.now))
        rl.append((w, l, p))
        h = f'<h2 class="ph">{esc(title)}</h2>' + U.acc(P.record(w, l, p), f'{U.val(u, f"""{signed(u, 2)} units, {pct(x["roi"])}""")}{f", {len(rows) - len(done)} open" if len(rows) > len(done) else ""}' if done else f"No game is graded yet{f', {len(rows)} open' if rows else ''}",
                                                         f"<p>{esc(about)} {link(rules, 'Rules')}.</p><p>Descriptive, no verdict yet. 1 unit per pick at the recorded under price.</p>" + ranged(x))
        if len(done) > 2:
            h += U.line(U.running([(int(r["week"]), f'{r["away_team"]} at {r["home_team"]}', float(r["units"])) for r in done]), f"Units after each of {len(done)} games, ending at {signed(u, 2)}", "low")
        panels.append(h + (f'<div class="sec" id="{name.replace("_", "")}">' + U.listing(li, ["Game", "Week", "From the total", "Final", "Price", "Result"], "58px clamp(80px,17cqi,130px) 40px 80px 50px", 12, cls="wx") + "</div>" if rows else U.note("No pick is recorded yet.")))
    panels += [""] * (2 - len(panels))
    if dots:
        panels[1] += U.sec("Forecast wind and the final score", U.key(("gd", "8 to 15 knot wind rule"), ("gh", "Wind or rain rule")) + P.chart("wind", dots, f"{len(dots)} graded games: forecast wind across, points under the total up. {sum(v[1] > 0 for v in dots)} finished under."),
                           "<p>Every graded pick from both rules. The grey band is the first rule's 8 to 15 knots. The yellow line is the total, so above it the under won.</p>")
    c.records["weather"] = {"rec": P.record(*rl[0]) if rl else "–", "open": 0, "tag": "wind"}
    return U.page("weather", tip, bad + panels[0], panels[1], even=True, below=U.more("Rules and sources", U.why(["The two rules keep separate records and are never pooled. The 8 to 15 knot rule is frozen. Picks are graded on nflverse final scores."])), apart=False)


# ------------------------------------------------------------------------------------------------ engine

def by_game(c: Ctx, rows: list[dict], when_: dict) -> dict[tuple, float]:
    """Profit per game in kickoff order."""
    out: dict[tuple, float] = {}
    for r in rows:
        _, _, a, h = r["game"].split("_")
        w = int(r["week"])
        out[(when_.get((w, frozenset((a, h))), f"9{w}"), w, f"{a} at {h}")] = out.get((when_.get((w, frozenset((a, h))), f"9{w}"), w, f"{a} at {h}"), 0.0) + r["profit"]
    return dict(sorted(out.items()))


def engine(c: Ctx) -> str:
    d, ps, per = c.d, c.d.get("engine_paper"), c.per
    tip = "<p>Two frozen forecasting engines take paper positions at Novig when their chance beats the all-in cost by 3 points. Paper only: no order is ever sent.</p>" + NOT_PASSED
    left, sub = "", lambda k: ("main lines only, " if k.endswith("_main") else "every line, ") + f'{per[k]["all"]["n"]:,} fills'
    if ps and any(r["fills"] for r in ps["engines"].values()):
        ks = [k for k in ("A", "A_main", "B", "B_main") if k in per]
        left += '<div id="fills">' + U.info_row([(U.val(per[k]["all"]["roi"], pct(per[k]["all"]["roi"])), nm) for k, nm in (("A", "Engine A-1.0"), ("B", "Engine B live")) if k in per],
                 "<p>Return on cost after Novig fees on paper fills. Ranges resample whole games. Most fills are alternate lines of the same player and stat, so the main-lines rows are the fairer count.</p><p>" + esc(D.LIVE_NOTE) + "</p>")
        left += (U.forest([frow(k, per[k]["all"], sub=sub(k), cls="sub" if k.endswith("_main") else "") for k in ks], 0.4, "fills") if ks else U.note("No fill is graded yet.")) + "</div>"
        kt, tr = kicks(c), Pt.tracker_rows(d)
        ga, gb = (by_game(c, [r for r in tr.get(k) or [] if r["result"] in ("W", "L")], kt) for k in ("A", "B"))
        if ga and gb:
            al = sorted({*ga, *gb})
            left += U.sec("Paper profit", U.line(U.running([(k[1], k[2], ga.get(k, 0.0)) for k in al], "$", [gb.get(k, 0.0) for k in al], "Engine B live"), f"Paper profit after each of {len(al)} games. Engine A-1.0 ends at {money(sum(ga.values()))}, Engine B live at {money(sum(gb.values()))}.", name="Engine A-1.0"),
                          "<p>Dollars on fills with a $10 payout, every line. The solid line and the weekly bars are Engine A-1.0, the dashed line is Engine B live.</p>")
        t = []
        for e, r in ps["engines"].items():
            ci = r.get("roi_interval")
            t.append([f"<span class=nw>{esc(D.LIVE_NAMES.get(e, e).split(chr(32) + chr(40))[0])}</span>", f'{r["fills"]:,}', f'{r["void"]:,}', (f'${r["cost"]:,.0f}', r["cost"]), (U.val(r["profit"], money(r["profit"])), r["profit"]), pct(r["roi"]), f"{pct(ci[0])} to {pct(ci[1])}" if ci else "after week 18", f'{r["mean_edge"] * 100:.1f} pts' if r["mean_edge"] is not None else "–"])
        left += U.table(["Engine", "Fills", "Void", "Cost", "Profit", "Return", "Range by week", "Average edge"], t)
    else:
        left += U.note("No paper fills yet. They are recorded when the Engine Test M job is started by hand after a sample week.")
    left += preview(c, d.get("engine_preview"), D.LIVE_NAMES, False)
    right, tm = "", d.get("engine_interim")
    if tm:
        wk = tm.get("weeks_in", [])
        rows = [{"name": esc(D.ENGINE_NAMES.get(e, e)), "sub": f'log loss {r["log_loss"]:.4f}', "v": -r["diff"][0], "lo": -r["diff"][2] if len(wk) >= 2 else None, "hi": -r["diff"][1] if len(wk) >= 2 else None,
                 "txt": (signed(r["diff"][0], 3), f'{signed(r["diff"][1], 3)} to {signed(r["diff"][2], 3)}')} for e, r in tm["engines"].items()]
        ll = lambda r, k: (D._ll(r.get(k)), r.get(k))
        best = lambda r: [(f'<b>{D._ll(r.get(k))}</b>' if r.get(k) is not None and r[k] == min(v for v in (r.get("dk"), r.get("A"), r.get("B")) if v is not None) else D._ll(r.get(k)), r.get(k)) for k in ("dk", "A", "B")]
        right += U.sec("Test M, engines against DraftKings", U.forest(rows, 0.12, "weeks", lambda v, q=3: signed(v, 3), lambda v: signed(-v, 2) if v else "0", "Level")
                       + U.meter("Props", tm["props"], 2000) + U.meter("Weeks", len(wk), 8)
                       + U.table(["Week", "Props", "DraftKings", "A-1.0", "B-1.1"], [[(f"Week {esc(w)}", int(w)), f'{r["n"]:,}', *best(r)] for w, r in tm.get("by_week", {}).items()])
                       + U.table(["Prop", "Props", "DraftKings", "A-1.0", "B-1.1"], [[esc(MARKET.get(m, m)), f'{r["n"]:,}', *best(r)] for m, r in tm.get("by_market", {}).items()]),
                       f"<p>How well each engine's chance of the over fits what happened, against DraftKings' chance without its cut ({D._ll(tm['dk_log_loss'])}). Log loss: lower is better, and the lowest in each row is bold. The figure at the right is the engine's minus DraftKings', so plus means DraftKings was closer; the square then lies left of the line, the worse side.</p>"
                       "<p>Interim. Pass or fail is decided once, after week 18, on all eight weeks.</p>", sid="testm")
    else:
        right += U.sec("Test M", U.note("No sample week is graded yet."))
    f = d.get("engine_fills")
    if f is not None and f.height:
        w = int(f["week"].cast(pl.Int64).max())
        cur = f.filter(pl.col("week").cast(pl.Int64) == w).with_columns(pl.col("edge").cast(pl.Float64)).sort("edge", descending=True)
        right += U.sec(f"Largest edges, week {w}", U.table(["Player", "Engine", "Chance", "Cost", "Edge", "Profit"],
                       [[f'{esc(r["player"])}<span class="s sub2">{esc(said(r["side"], r["line"], r["market"]))}</span>', esc(r["engine"]), share(num(r["p"]), 1), share(num(r["all_in"]), 1), f'{r["edge"] * 100:.1f}',
                         (U.val(num(r["profit"]), signed(num(r["profit"]), 2)) if num(r["profit"]) is not None else esc(r["result"] or "open"), num(r["profit"]))] for r in cur.head(60).to_dicts()], cap=8, cls="le"), f"<p>The 60 largest of {cur.height:,} fills in the last graded week. Edge is in points of chance, profit in dollars on a $10 payout.</p>")
    right += U.more("Rules and sources", U.why(["For each Novig contract with a recorded book before kickoff, an engine takes the side whose chance beats its all-in cost at 1,000 contracts by 0.03 or more. Profit is per fill on a $10 payout. A player who did not play is void. "
                    + link("docs/engine/paper_rules.md", "Paper rules") + f", {link('docs/engine_preregistration.md', 'pre-registration')}.", "No order is ever sent. Each engine is scored on its own."]))
    sh = [frow(k, per[k]["all"], sub=sub(k), cls="sub" if k.endswith("_main") else "") for k in ("B12", "B12_main", "T2", "T2_main") if k in per]
    below = ""
    if sh:
        below = f'<div>{U.sec("Shadow record", U.note("Kept apart from the engines above: it covers fewer weeks, so the two sets are not a like-for-like comparison.") + U.forest(sh, 0.4, "fills"), "<p>Engine B-1.2 and T-props-2 (TabPFN on B-1.2’s inputs) fill under the same rules, from MIN at NE on Dec 10. " + link("docs/engine/paper_rules_b12_t2.md", "Rules") + ".</p>", sid="shadow")}</div><div>{preview(c, d.get("engine_preview_b12t2"), D.SHADOW_NAMES, True)}</div>'
    c.records["engine"] = {"rec": pct(ps["engines"]["A"]["roi"]) if ps and "A" in ps["engines"] else "–", "open": 0, "tag": "A-1.0 return"}
    return U.page("engine", tip, left, right, below)


def preview(c: Ctx, pv, names: dict, shadow: bool) -> str:
    """The sides the engines have right now for games still to come."""
    df, run = pv if pv else (pl.DataFrame(), None)
    title, who, now = "Shadow sides before kickoff" if shadow else "Before kickoff", "models" if shadow else "engines", c.now.astimezone(D.ET).strftime(KICK_ONLY)
    last = f'Last run {when(run["run_utc"].replace("+00:00", "Z"))} ET. ' if run else ""
    up = df.filter(pl.col("kickoff_et") > now) if df.height else df
    miss, tail = [g for g in (run or {}).get("games_without_sides") or [] if str(g.get("kickoff_et") or "") > now], ""
    if miss:
        whys: dict[str, list[str]] = {}
        for g in miss:
            whys.setdefault(str(g.get("why")), []).append(" at ".join(str(g["game_id"]).split("_")[2:4]))
        tail = U.more(f"{len(miss)} upcoming games have no sides, and why", U.why([f"{esc(k[:1].upper() + k[1:])}: {esc(', '.join(v))}." for k, v in whys.items()]))
    if not up.height:
        return U.sec(title, U.note(f"The {who} have no side for a game still to come. {last}Sides appear once a Novig order book is recorded, usually within 6 hours of kickoff.") + tail)
    up = up.with_columns(pl.col("edge").cast(pl.Float64))
    main = up.filter(pl.col("main")) if "main" in up.columns else up
    rows = ""
    for r in main.sort(["kickoff_et", "edge"], descending=[False, True]).head(120).to_dicts():
        _, _, a, h = r["game_id"].split("_")
        t, be, p = dt.datetime.strptime(r["kickoff_et"], KICK_ONLY), float(r["all_in"]), float(r["p"])
        rows += U.pick(U.face(c, r["player_id"], c.team({**r, "away": a, "home": h, "week": int(r["week"]) - 1})), r["player"], esc(said(r["side"], r["line"], r["market"])) + f'<span class="ph1">, {esc(names.get(r["engine"], r["engine"])).replace("Engine ", "").split(" (")[0].replace("-", chr(8209)).replace(" ", chr(160))}</span>', [esc(names.get(r["engine"], r["engine"])).replace("Engine ", "").split(" (")[0], f"{t:%a} {t.hour % 12 or 12}:{t:%M} {'AM' if t.hour < 12 else 'PM'}", U.gap(be, p, span=.3)],
                       P.american(be), U.book("Novig"), U.chip(r["edge"], signed(r["edge"] * 100, 1, "%"), .3), data=f'data-k="{esc(r["engine"])}"')
    txt = f"<p>{up.height:,} sides, {main.height:,} on main lines (the Novig line closest to 50/50). {last}Provisional: sides come and go until the last book before kickoff.</p><p>The bar runs from the chance the price needs, the yellow line, to the model's chance.</p>"
    ks = sorted(set(main["engine"].to_list()))
    lid = "pvs" if shadow else "pv"
    flt = U.only("shadow" if shadow else "engine", lid, [("all", "Both")] + [(k, esc(names.get(k, k)).replace("Engine ", "").split(" (")[0]) for k in ks], "Model") if len(ks) > 1 else ""
    return U.sec(title, flt + U.listing(rows, ["Side", "Model" if shadow else "Engine", "Kickoff", "Model's chance", "Price", "Edge"], "56px 88px clamp(80px,14cqi,140px) 84px 78px", 12, lid, cls="pv") + tail, txt)


# ------------------------------------------------------------------------------------------------ TabPFN: forecasts only

def tabpfn(c: Ctx) -> str:
    """Ranges only. No line, price, side or result is ever drawn here, and there is no break-even line to hang them on."""
    fc, man = c.d.get("tabpfn") or (pl.DataFrame(), None)
    tip = "<p>Forecast ranges for pass and rush attempts. No side, no price, no pick.</p><p>The forecasts have not passed a test on new games.</p>"
    c.records["tabpfn"] = {"rec": "Forecasts", "open": 0, "tag": ""}
    if not man or not fc.height:
        return U.page("tabpfn", tip, U.note("No forecasts are saved yet. No side, no price, no pick is ever shown here."))
    cols = []
    for m, label, unit in (("pass_att", "Pass attempts", "attempts"), ("rush_att", "Rush attempts", "carries")):
        x = fc.filter(pl.col("market") == m).sort("mean", descending=True).to_dicts()
        if not x:
            cols.append(U.sec(label, U.note("No forecast is saved for this market yet.")))
            continue
        shape = {r["player_id"]: [p - q for p, q in zip(r["cdf"], [0, *r["cdf"]])] for r in x}
        top = max(next(v for v, p in enumerate(r["cdf"]) if p >= .985) for r in x) + 1
        w, li = lambda v: v / top * 100, ""
        for r in x:
            gm = r["game_id"].split("_")
            c.search.append({"t": r["player_name"] or r["player_id"], "s": f"{label.lower()} forecast, TabPFN", "h": "#tabpfn"})
            ps = shape[r["player_id"]][:top]
            bars = lambda vs: "".join(f"M{v} 40V{40 - ps[v] / max(ps) * 38:.0f}h1V40" for v in vs if ps[v] / max(ps) > .02)
            half = range(int(r["q25"]), min(top, int(r["q75"]) + 1))
            plot = f'<svg viewBox="0 0 {top} 40" preserveAspectRatio="none"><path class="far" d="{bars(v for v in range(top) if v not in half)}"/><path class="mid" d="{bars(half)}"/></svg><i class="ex" style="left:{w(r["mean"] + .5):.1f}%"></i>'
            li += (f'<li class="fc">{U.face(c, r["player_id"], r["team"])}<span class="n"><b>{esc(r["player_name"] or r["player_id"])}</b><span>{esc(gm[2])} at {esc(gm[3])}</span></span>'
                   f'<span class="rgx" role="img" aria-label="Expected {r["mean"]:.1f}. Middle half {r["q25"]} to {r["q75"]}, middle 80 percent {r["q10"]} to {r["q90"]}">{plot}</span><span class="q"><b>{r["mean"]:.1f}</b><span>{r["q25"]:g} to {r["q75"]:g}</span></span></li>')
        tt = U.ticks(0, top, 5)
        ax = "".join(f'<span style="left:{w(t + .5):.1f}%">{t:g}</span>' for t in tt if t < top * .97)
        cols.append(U.sec(label, f'<ul class="fcs">{li}</ul><div class="fc fcx" aria-hidden="true"><span class="rgx">{ax}</span></div>' + U.key(("ex", "Expected"), ("mid", "At least half of the results land here"), ("far", "Less likely")),
                          f"<p>The taller the bar, the more likely that many {unit}. The number is the expected {unit}, with the middle half under it.</p>"))
    games = sorted({tuple(r.split("_")[2:4]) for r in fc["game_id"].unique().to_list()})
    late = int(man["week"]) < c.week
    head = U.acc(f'Week {esc(man["week"])}', ", ".join(f"{esc(a)} at {esc(h)}" for a, h in games[:3]) + (f" and {len(games) - 3} more games" if len(games) > 3 else ""), "<p>Saved " + when(man["run_utc"].replace("+00:00", "Z")) + " ET. No side, no price, no pick.</p>")
    if late:
        head += U.note(f"No week {c.week} forecast is saved yet.")
    src = U.more("Versions and sources", U.why([f'{esc(man["season"])} week {esc(man["week"])}, {esc(man.get("version") or "T-props-1")}, run {when(man["run_utc"].replace("+00:00", "Z"))} ET.',
                 "T-props-1 was built on the faulty active-quarterback input found on 2026-12-09, which pulls some starters' pass attempts too low. It stays frozen for its test. T-props-2 is the version on the corrected input (Engine and Prop types tabs).",
                 "Accuracy is graded once, after week 18. Each run is started by hand, and a game that kicks off before its forecast is saved is dropped, not filled in later. Backups appear with small numbers because they may be asked to play.",
                 f"Passing, rushing and receiving yards and receptions are tracked as Engine B-1.1, because TabPFN and TabICLv2 did not beat it on 2024 and 2025. {link('docs/props_tracking_rules.md', 'Tracking rules')}, {link('docs/props_bakeoff.md', 'model comparison')}, {link('docs/props_tabpfn_price_preregistration.md', 'price test')}."]))
    return U.page("tabpfn", tip, head + cols[0], cols[1] + src, even=True)


# ------------------------------------------------------------------------------------------------ all models: forecasts only

AVERAGE = "average of every quick model"
STATS = (("rec_yds", "Receiving yards"), ("rec", "Receptions"), ("rush_yds", "Rushing yards"), ("rush_att", "Rushing attempts"), ("pass_yds", "Passing yards"), ("pass_att", "Passing attempts"), ("pass_cmp", "Completions"),
         ("pass_td", "Passing touchdowns, chance of 2 or more"), ("pass_int", "Interceptions, chance of 1 or more"), ("rush_rec_yds", "Rushing and receiving yards"), ("pass_rush_yds", "Passing and rushing yards"),
         ("tds", "Anytime touchdown, chance"), ("long_rec", "Longest reception"), ("long_rush", "Longest rush"), ("long_cmp", "Longest completion"))
CHANCES = ("pass_td", "pass_int", "tds")
# what each model is, from docs/edge_audit/model_inventory.psv and docs/props_all_models_preregistration.md
HAWK = {"constant_v1": "The average for the position", "ridge_v1": "Straight-line fit on player history, team ratings and rest", "ridge_v2": "ridge_v1 plus team efficiency and quarterback status", "ridge_v2_open": "ridge_v2 without that week's injury list and depth chart",
        "ridge_v3": "ridge_v2 plus weather", "ridge_v3_int": "ridge_v3 plus weather times offense", "bias2": "ridge_v3 corrected by its recent average miss", "win10": "ridge_v3 on the last 10 seasons only", "w6": "ridge_v3 with older seasons counting less",
        "wins": "ridge_v3 with extreme results trimmed", "oa": "ridge_v3 plus opponent-adjusted efficiency", "mkt": "ridge_v3 plus ratings from past closing lines", "oa_mkt": "ridge_v3 plus both of those",
        "xgb_v1": "Decision trees on ridge_v1's inputs", "xgb_v2": "Decision trees on ridge_v2's inputs", "xgb_v3": "Decision trees on ridge_v3's inputs", "xgb_v3_shallow": "xgb_v3 with more, simpler trees", "xgb_v3_deep": "xgb_v3 with more, deeper trees",
        "xgb_v3_huber": "xgb_v3 that reacts less to extreme games", "xgb_v3_huber_35": "xgb_v3_huber on a newer XGBoost", "xgb_huber_oa": "xgb_v3_huber plus opponent-adjusted efficiency", "lgbm": "LightGBM trees on ridge_v3's inputs, opponent-adjusted efficiency and past closing lines",
        "elo_v1": "A running rating per player and opponent", "kalman_gs_v1": "The player's level, drifting week to week", "bayes_od_v1": "Position average plus player and opponent effects", "stack_v2": "Weighted mean of elo_v1, kalman_gs_v1, ridge_v2 and xgb_v2",
        "stack_eq_v2": "Plain mean of the same four", "blend_rx": "Mean of ridge_v3 and xgb_v3_huber", "blend_rx2": "Mean of ridge_v3 and xgb_v2", "blend_rx3": "Mean of ridge_v3 and xgb_v3", "blend_rxe3": "Mean of ridge_v3, xgb_v3 and elo_v1",
        "blend_oa": "Mean of oa and xgb_huber_oa", "c4": "Mean of xgb_v3, xgb_v3_huber and xgb_v3_shallow", "c5": "Mean of ridge_v3 and those three", "r_lgbm": "Mean of oa_mkt and lgbm"}
OWN = {"A-1.0": "Engine A: player roles and team rates", "B-1.1 (as run live)": "Engine B: player history, usage shares and opponent", "B-1.2": "Engine B with the usage share fixed", "B-1.2 + game forecasts": "B-1.2 plus Market Hawk's ridge_v2 game forecast",
       "R-props-1": "Straight-line fit on B-1.2's inputs", "CatBoost": "CatBoost trees on B-1.2's inputs", "T-props-1": "TabPFN. Shown here, but not in the average", "P1 projection": "Player history, usage, opponent and the game's closing line", "recalibrated projection": "P1 projection with a correction fitted on past seasons",
       "player_sim": "Simulated games per player, as in rule S1", "player_sim_recalibrated": "player_sim with a correction fitted on past seasons", "game_sim_props": "The game simulator's plays shared among players",
       "game sim, QB's own numbers": "The play-by-play game simulator with the starter's own passing rates. Completions and interceptions only, not in the average",
       "next game sim, QB's own numbers": "The next version of that simulator, with the same change. Completions and interceptions only, not in the average",
       "TabFM": "Google's TabFM on B-1.2's inputs. Shown here, but not in the average. Its license allows research only"}
# models with a backtest but no forecast for the week, and those never built for player props
SLOW = {"tabpfn_v2": "TabPFN on ridge_v3's inputs", "tft_v1": "A small transformer over the last 16 games", "c1": "Mean of ridge_v3, xgb_v3 and tabpfn_v2", "c2": "Mean of xgb_v3 and tabpfn_v2", "c3": "Mean of ridge_v3 and tabpfn_v2",
        "c6": "Mean of ridge_v3, three xgb_v3 versions and tabpfn_v2", "r_tft": "Mean of oa_mkt and tft_v1", "r_lgbm_tft": "Mean of oa_mkt, lgbm and tft_v1"}
NEVER = ("tabpfn_v2_wk", "c1w", "c2w", "c3w", "c6w")


def every_model(data: dict) -> str:
    """models.js: for each stat, its players and every model's own line, or its chance. -1: under the lowest line asked about; -2: no forecast from that model."""
    fc, man = data.get("all_models") or (pl.DataFrame(), None)
    if not man or not fc.height:
        return "window.EVERY=null;"
    out = one_view(fc, man["models"])
    if "new" in man:
        x = man["new"]["fc"]
        out["new"] = one_view(x, x["model"].unique().to_list())
    return "window.EVERY=" + json.dumps(out, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/") + ";"


def one_view(fc: pl.DataFrame, models: list) -> dict:
    here = set(models) - {AVERAGE, AVERAGE + " + new inputs"}
    avg = next((a for a in (AVERAGE, AVERAGE + " + new inputs") if a in set(fc["model"].unique().to_list())), AVERAGE)
    names = [m for m in (*HAWK, *SLOW, *OWN) if m in here] + sorted(here - HAWK.keys() - SLOW.keys() - OWN.keys())
    out = {"models": names, "hawk": sum(m in HAWK or m in SLOW for m in names), "stats": {}}
    for m, label in STATS:
        d = fc.filter(pl.col("market") == m)
        if not d.height:
            continue
        k = 1 if "yds" in m or "long" in m else 100 if m in CHANCES else 10
        low = d.filter(pl.col("where") == "low")["value"]
        rows = []
        for (pid, game, who, team), x in d.group_by(["player_id", "game_id", "player_name", "team"], maintain_order=True):
            v = {n: -1 if w == "low" else round(float(z) * k) for n, z, w in x.select("model", "value", "where").iter_rows()}
            rows.append([pid, who, F.FIX.get(team, team), " at ".join(game.split("_")[2:]), v.get(avg, -2), [v.get(n, -2) for n in names]])
        mid = lambda r: r[4] if r[4] > -2 else sum(x for x in r[5] if x > -2) / max(sum(x > -2 for x in r[5]), 1)      # no average: by the models he has
        rows.sort(key=lambda r: (-mid(r), r[1]))
        out["stats"][m] = {"k": k, "low": float(low[0]) if low.len() else None, "pct": k == 100, "rows": rows}
    return out


def retraining() -> str:
    """How much smaller the Market Hawk models' misses are after retraining, by prop type, and by model when opened (docs/mh_training.md)."""
    quick, slow = (json.loads((Bd.ROOT / "data" / "backtests" / f).read_text()) for f in ("mh_training_test.json", "mh_training_slow.json"))
    names = {m: n.split(",")[0] for m, n in STATS}
    row = lambda name, x: {"name": esc(name), "sub": "", "v": -x["change_pct"] / 100, "lo": -x["high"] / 100, "hi": -x["low"] / 100}
    fmt = lambda v, *_: pct(v, 1)
    props = sorted((row(names[m], x) for m, x in quick["market"].items()), key=lambda r: -r["v"])
    models = [row(m, (quick["model"] | slow["old_vs_new"]["model"])[m]) for m in (*HAWK, *SLOW)]
    return U.sec("How much retraining helped", U.forest(props, .05, "weeks", fmt, fmt, zero="No change") + U.more("By model", U.forest(models, .05, "weeks", fmt, fmt, zero="No change")),
                 f"<p>How much smaller the forecast error became, on 2024, 2025 and 2026 weeks 1 to 15, with the 95% range. By prop type it is the average of 35 models. tft_v1 did not improve, so it keeps its first version except on the three longest plays. "
                 f"Bets with a good price that the models also like returned about the same before and after. {link('docs/mh_training.md', 'Full results')}.</p>", sid="retrained")


def allmodels(c: Ctx) -> str:
    """Every quick model's own line, player by player. Like TabPFN: no price, side or result, and no line to beat."""
    fc, man = c.d.get("all_models") or (pl.DataFrame(), None)
    tip = "<p>What every model forecasts for each player prop. No side, no price, no pick.</p>" + NOT_PASSED
    c.records["allmodels"] = {"rec": "Forecasts", "open": 0, "tag": ""}
    if not man or not fc.height:
        return U.page("allmodels", tip, U.note("No forecasts are saved yet. No side, no price, no pick is ever shown here."))
    here, late, new = set(man["models"]), int(man["week"]) < c.week, man.get("retrained")
    hawk, own = [m for m in (*HAWK, *SLOW) if m in here], [m for m in OWN if m in here]
    extra = sorted(here - HAWK.keys() - SLOW.keys() - OWN.keys())
    for m in hawk + own + extra:
        c.search.append({"t": m, "s": "Player prop model", "h": f"#allmodels/m-{quote(m)}"})
    games = sorted({tuple(g.split("_")[2:4]) for g in fc["game_id"].unique().to_list()})
    grp = lambda label, ms: f'<optgroup label="{label}">' + "".join(f'<option value="{esc(m)}">{esc(m)}</option>' for m in ms) + "</optgroup>"
    pick = f'<label>Model<select data-sel="m"><option value="">Average of all</option>{grp("Market Hawk", hawk)}{grp("This project", own + extra)}</select></label>'
    extra_in = man.get("new")
    swap = U.pickone("inp", "Inputs", [("", "Usual"), ("new", "Depth + red zone")]) if extra_in else ""
    ctl = '<div class="flt">' + U.pickone("stat", "Stat", [(m, n) for m, n in STATS if fc["market"].is_in([m]).any()]) + pick + U.pickone("g", "Game", [("", "Every game")] + [(f"{a} at {h}", f"{a} at {h}") for a, h in games]) + swap + "</div>"
    what = lambda ms, d: '<dl class="mdl">' + "".join(f'<div><dt><a href="#allmodels/m-{quote(m)}">{esc(m)}</a></dt><dd>{esc(d[m])}</dd></div>' if m in here else f"<div><dt>{esc(m)}</dt><dd>{esc(d[m])}</dd></div>" for m in ms) + "</dl>"
    at = lambda t: when(t.replace("+00:00", "Z")) + " ET"
    if new:
        sky = [g["from"] for g in new["weather"].values()]
        told = sum("forecast" in x for x in sky)
        again = f', with their XGBoost models made again {at(new["remade_utc"])}' if "remade_utc" in new else ""
        words = (f'<p>The {len(new["models"])} Market Hawk models are the versions retrained on December 24, 2026, saved {at(new["saved_utc"])}{again}. This project\'s models were saved {at(man["saved_utc"])}. All of them use the injury list of the earlier time.</p>'
                 f'<p>Of {len(sky)} outdoor games, {told} {"has" if told == 1 else "have"} a weather forecast in the Market Hawk models' + (". The rest use the usual weather for that stadium and month.</p>" if told < len(sky) else ".</p>")
                 + "<p>The paper records keep the first versions of the Market Hawk models through week 18. Touchdowns and the three longest plays have Market Hawk forecasts only.</p>")
    else:
        words = (f'<p>Forecasts saved {at(man["saved_utc"])}. Injury news after that is not in them, and outdoor games are entered as dry and without wind. In weeks 5 to 15, missing wind left the 35 Market Hawk models about 5% too low on passing touchdowns outdoors, and under 2% off on every other stat here.</p>'
                 "<p>These 35 are their first versions. This week has no forecasts from the retrained ones.</p>")
    if "depthfix" in man:
        out = ", ".join(f'{x["name"]} ({F.FIX.get(x["team"], x["team"])})' for x in man["depthfix"]["starters"]) or "none"
        words += (f'<p>Where a starting quarterback is ruled out, the 35 quick Market Hawk models count the next one up as the starter, and so do B-1.2, CatBoost and R-props-1 '
                  f'for passing and rushing attempts and yards (this week: {esc(out)}). Their other numbers, and every other model, do not.</p>')
    if "backupfix" in man:
        name = lambda x: f'{x["name"]} ({F.FIX.get(x["team"], x["team"])})'
        who = ", ".join(name(x) for x in man["backupfix"]["starters"]) or "none"
        words += (f'<p>For the quarterback expected to start, player_sim, player_sim_recalibrated and game_sim_props leave out past games where he played under half the snaps '
                  f'(this week: {esc(who)}). Only their passing attempts, completions, passing yards, and passing and rushing yards do, and the average is made with these.</p>')
        if man["backupfix"].get("added"):
            words += (f'<p>{esc(", ".join(name(x) for x in man["backupfix"]["added"]))}: expected to start, with too few recent passes for the page\'s usual rule. '
                      + ("His games under half the snaps are left out, except in elo_v1, kalman_gs_v1 and bayes_od_v1, which rate every game. His average is of the 43 models tested on starters like him (42 for completions), not those three.</p>"
                         if man["backupfix"].get("tested") else "Only those three forecast his passing, so there is no average.</p>"))
    if "qbown" in man:
        words += f'<p>The two "QB\'s own numbers" simulators were saved {at(man["qbown"]["saved_utc"])}, with the injury list and quarterbacks ESPN had then.</p>'
    if extra_in:
        # named, so nothing is left out of the second view without saying so
        without = [m for m in (*HAWK, *SLOW, *OWN) if m in here and m not in set(extra_in["fc"]["model"].unique().to_list())]
        words += (f'<p>Inputs, "Depth + red zone": the same models given 22 more inputs about how deep a player is thrown to and his work near the goal line, saved {at(extra_in["saved_utc"])}. '
                  "Untested for betting. In a test on 2024 and 2025 games, 26 of 39 models got slightly more accurate with them, and none then did better than always taking the under against DraftKings' lines."
                  + (" In that view the Market Hawk models are the first versions with the new inputs, not the retrained ones." if new else "")
                  + (" The depth chart fix above is not in that view." if "depthfix" in man else "")
                  + (" Neither is the change for short games." if "backupfix" in man else "")
                  + (f' Not in that view: {", ".join(without)}.' if without else "") + "</p>")
    head = U.acc(f"{len(here)} models", f'Week {man["week"]} player props', words
                 + '<p>Each figure is the model\'s own line: the number it thinks the player is as likely to go over as under. Touchdowns and interceptions show a chance instead.</p><p>Squares pile up where models agree, and each row runs from its own lowest model to its highest. Open a player for every model by name.</p>')
    if late:
        head += U.note(f"No week {c.week} forecast is saved yet.")
    left = head + ctl + U.key(("one", "Each square is one model"), ("chs", "The model you chose")) + '<div class="evm" data-every><p class="nt">Loading the forecasts.</p></div>'
    right = retraining() + U.sec(f"{len(hawk)} from Market Hawk", what(hawk, HAWK | SLOW), "<p>Market Hawk forecasts games, not players. These are its methods, fitted here to player props."
                                 + (f' {", ".join(m for m in SLOW if m in here)} are not in the average.' if new else "") + "</p>", sid="hawk")
    right += U.sec(f"{len(own)} from this project", what(own, OWN), sid="own")
    gone = [m for m in SLOW if m not in here]
    if gone:
        right += U.sec("Not in this week", U.note(f"{len(gone)} more Market Hawk models have no forecast this week.") + what(gone, SLOW), sid="slow")
    right += U.note(f'Never built for player props: {", ".join(NEVER[:-1])} and {NEVER[-1]}, which refit TabPFN every week.')
    return U.page("allmodels", tip, left, right)


# ------------------------------------------------------------------------------------------------ simulator

def by(margin: float, home: str, away: str) -> str:
    """A home margin in words: 'PHI by 3.1'."""
    v = round(margin, 1)
    return "Even" if not v else f"{home if v > 0 else away} by {abs(v):g}"


SIM_COLS = ("run_utc", "week", "game_id", "start_time", "home", "away", "margin", "total")


def sim_rows(games: pl.DataFrame, results: pl.DataFrame, record: pl.DataFrame | None = None, graded: pl.DataFrame | None = None) -> list[dict]:
    """One row per game of the latest week: the last forecast saved before kickoff, and the final score once graded. `record` and
    `graded` are the simulator's own (docs/sim_record.md); `games` and `results` are props mix v2's copy of the same forecasts, the
    only one there is before that record began."""
    old = games.rename({"margin_v2": "margin", "total_v2": "total"}) if games.height else games
    have = [f.select(SIM_COLS).with_columns(pl.all().cast(pl.Utf8)) for f in (old, record) if f is not None and f.height]
    if not have:
        return []
    g = pl.concat(have).with_columns(pl.col("week").cast(pl.Int64), *[pl.col(x).cast(pl.Float64) for x in ("margin", "total")])
    g = g.filter(pl.col("week") == g["week"].max(), pl.col("run_utc") < pl.col("start_time")).sort("run_utc").unique("game_id", keep="last", maintain_order=True)
    done = {r["game_id"]: r for f in (results, graded) if f is not None and f.height for r in f.iter_rows(named=True)}
    return [dict(r, result=done.get(r["game_id"])) for r in g.sort("start_time", "game_id").iter_rows(named=True)]


def season_table(graded: pl.DataFrame) -> str:
    """The recorded forecasts of finished games against the scores, beside the closing line's miss on the same games."""
    if not graded.height:
        return ""
    cols = ("margin_miss", "total_miss", "close_margin_miss", "close_total_miss")
    d = graded.with_columns(pl.col(c).cast(pl.Float64) for c in cols).drop_nulls(list(cols))
    if not d.height:
        return ""
    rows = [["Simulator", f'{d["margin_miss"].mean():.2f}', f'{d["total_miss"].mean():.2f}'],
            ["Closing line", f'{d["close_margin_miss"].mean():.2f}', f'{d["close_total_miss"].mean():.2f}']]
    return U.sec(f"Average miss, {d.height} recorded game{'s' if d.height != 1 else ''}", U.table(["", "Winner's margin", "Total points"], rows, sort=False),
                 "<p>Each game's last forecast saved before kickoff. Points from the final score, smaller is better.</p>")


def version_table(t: dict) -> str:
    v, close = t.get("versions"), t.get("close")
    if not v:
        return U.note("No saved test.")
    miss = v["mean_miss"]
    rows = [["New simulator", f'{miss["next"]["margin"]:.2f}', f'{miss["next"]["total"]:.2f}'],
            ["Older simulator", f'{miss["older"]["margin"]:.2f}', f'{miss["older"]["total"]:.2f}']]
    if close:
        rows.append(["Closing line", f'{close["G3"]["spread"]["mae_close"]:.2f}', f'{close["G3"]["total"]["mae_close"]:.2f}'])
    return U.table(["", "Winner's margin", "Total points"], rows, sort=False)


def check_table(x: dict | None) -> str:
    """The check run before v2 started (docs/mix_v2_rules.md): smaller is better in every row."""
    if not x:
        return ""
    v, p = x["volumes"], x["props"]
    rows = [["Team pass attempts, average miss", f'{v["att"]["miss"]["older"]:.2f}', f'{v["att"]["miss"]["next"]:.2f}'],
            ["Team carries, average miss", f'{v["car"]["miss"]["older"]:.2f}', f'{v["car"]["miss"]["next"]:.2f}'],
            ["Props blend, 2025 log loss", f'{p["log_loss"]["v1"]:.4f}', f'{p["log_loss"]["v2"]:.4f}']]
    c = p["v2_minus_v1"]
    side = "new" if c["difference"] < 0 else "older"
    odds = c["chance_new_better"] if c["difference"] < 0 else 1 - c["chance_new_better"]
    say = f'The {side} one is ahead in {share(odds)} of resampled weeks. DraftKings\' price alone: {p["log_loss"]["dk"]:.4f}.'
    return U.sec("Checked before version 2 started", U.table(["", "Older", "New"], rows, sort=False) + U.note(say),
                 f"<p>Smaller is better in every row. The props row uses {p['test_props']:,} props. Volumes are 2022 to 2025.</p>"
                 "<p>All these seasons had been used before, and the new simulator's league tables are fitted on 2025, which leans the check its way.</p>")


def retro(d: dict) -> str:
    """The retro game: pick a game of the week, press Play and watch one simulated game (assets/retro.js, gamesim/replays.py)."""
    w = d.get("sim_replays")
    if not w:
        return ""
    keep = len(w["games"][0]["runs"])
    opts = "".join(f'<option value="{esc(g["id"])}"{" selected" if i == 0 else ""}>{NICK[g["away"]]} at {NICK[g["home"]]}</option>' for i, g in enumerate(w["games"]))
    note = (f"<p>Each time you press Play you see one whole game our simulator played, one of {keep} saved for each matchup. They are the first {keep} it played, not picked for their scores.</p>"
            "<p>Every play, gain, clock, score and player's line comes from the simulator. How the players run is drawn, and quieter plays go by fast.</p>"
            "<p>These games come from the same run as the forecast. Names are put on the throws and runs afterwards, by each player's recent share. The plays do not depend on who is named, so read them as a story, not a forecast. "
            "Players listed Out, Doubtful or on injured reserve when the games were saved do not play. The simulator does not name defenders or kick returners.</p>"
            f'<p>Saved {when(w["made_utc"])}, week {w["week"]}. It has not beaten the closing line in testing, and no side is picked.</p>')
    nick = esc(json.dumps({t: NICK[t] for g in w["games"] for t in (g["away"], g["home"])}))
    return (f'<div class="rg" data-retro="{nick}"><canvas role="img" aria-label="Simulated football game"></canvas>'
            f'<div class="rgc"><button type="button" class="btn" data-go>Play</button><select data-sel="game" aria-label="Game">{opts}</select>'
            '<button type="button" class="tx" data-sound aria-pressed="false">Sound</button><button type="button" class="tx" data-skip hidden>Skip to final</button>'
            f'{U.info(note)}</div><p class="sr" aria-live="polite"></p><div class="rgs" data-box hidden></div></div>')


def retro_file(d: dict) -> str:
    """retro.js: the saved games and the player that shows them. Read only when the Simulator page is opened."""
    w = d.get("sim_replays")
    if not w:
        return "window.RETRO=null;"
    keep = {"sims": w["sims"], "games": [{k: g[k] for k in ("id", "away", "home", "win", "players", "kickers", "runs", "sims") if k in g} for g in w["games"]]}
    return "window.RETRO=" + json.dumps(keep, separators=(",", ":")).replace("</", "<\\/") + ";\n" + (Path(__file__).parent / "assets" / "retro.js").read_text()


def simulator(c: Ctx) -> str:
    """The game simulator: how far off it has been, its forecasts for the latest week, and props mix v2. A forecast has no line
    to beat here, so no side is marked."""
    d, t = c.d, c.d.get("sim_tests") or {}
    tip = ("<p>Our play-by-play game simulator. It plays each game thousands of times. The new version adds team pace, opponent strength, preseason win totals, punting and play action to the older one, which already adjusts for the quarterback and injuries.</p>"
           "<p>It has not beaten the closing line in testing.</p>" + NOT_PASSED)
    games = sim_rows(d.get("sim_games", pl.DataFrame()), d.get("sim_results", pl.DataFrame()), d.get("sim_fc"), d.get("sim_fc_results"))
    rec, props, runs = (d.get(k, pl.DataFrame()) for k in ("v2_rec", "v2_props", "v2_runs"))
    g = rec.filter(pl.col("result").is_in(["W", "L"])) if rec.height else rec
    w = int((g["result"] == "W").sum()) if g.height else 0
    open_ = rec.filter(pl.col("result") == "pending").height if rec.height else 0
    push = rec.filter(pl.col("result") == "P").height if rec.height else 0
    c.records["simulator"] = {"rec": P.record(w, g.height - w, push) if g.height else "Forecasts", "open": open_, "tag": ""}
    v = t.get("versions")
    head = U.acc(f'{v["mean_miss"]["next"]["margin"]:.2f}', "points of average miss on the final margin") if v else ""
    left = head + U.sec("Average miss, 2022 to 2025", version_table(t),
                        f"<p>Points between the forecast and the final score, over {v['games']:,} games. Smaller is better.</p>"
                        "<p>Not a fresh test: parts of the new version were chosen or fitted on these seasons, so it leans its way.</p>" if v else "")
    if games:
        rows = []
        for r in games:
            f = r["result"]
            if f:                                                   # away score first, as the game is written
                total, margin = float(f["actual_total"]), float(f["actual_margin"])
                last = f"{(total - margin) / 2:g}–{(total + margin) / 2:g}"
            else:
                last = when(r["start_time"])
            rows.append([f'<span class="simvs"><span>{F.tile(r["away"])}{F.tile(r["home"])}</span>{esc(r["away"])} at {esc(r["home"])}</span>',
                         esc(by(r["margin"], r["home"], r["away"])), f'{r["total"]:.1f}', last])
        left += U.sec(f'Week {games[0]["week"]}', U.table(["Game", "Margin", "Total", "Kickoff or score"], rows, left=2, sort=False),
                      "<p>The new simulator's last forecast before kickoff, with quarterbacks and players out as ESPN had them at that run. "
                      "The 2022 to 2025 figures used the quarterback who did start.</p><p>No betting line is shown beside it and no side is picked.</p>")
    else:
        left += U.sec("Upcoming games", U.note("The first forecast is saved at the next refresh."))
    left += season_table(d.get("sim_fc_results", pl.DataFrame()))
    if rec.height:
        units = float(g["units"].cast(pl.Float64).sum()) if g.height else 0.0
        try:
            j = M2.judge(props, runs)
        except Exception:  # noqa: BLE001 - stats feed unavailable
            j = {"n": 0}
        ll = U.note(f'Log loss on {j["n"]:,} graded props, smaller is better: version 2 {j["ll_v2"]:.4f}, version 1 {j["ll_v1"]:.4f}, DraftKings {j["ll_dk"]:.4f}.') if j.get("n") else ""
        summary = U.acc(P.record(w, g.height - w, push), f'{U.val(units, f"{signed(units, 2)} units")} at DraftKings') if g.height else U.note("No pick is graded yet.")
        wk = int(rec["week"].cast(pl.Int64).max())
        rows = [[esc(r["player"]), esc(said(r["side"], r["line"], r["market"])), P.odds(float(r["odds"])), share(float(r["p_side"])),
                 r["result"] if r["result"] != "pending" else "Open"]
                for r in rec.filter(pl.col("week").cast(pl.Int64) == wk).sort("start_time", "player").iter_rows(named=True)]
        body = summary + ll + U.table(["Player", "Pick", "DraftKings", "Chance", "Result"], rows, left=2, cap=10)
    else:
        body = U.note("No version 2 pick is recorded yet.")
    right = U.sec("Props mix version 2", body,
                  '<p>The same blend as <a href="#mix">Props mix</a>, with pass attempts and carries from the new simulator. A side it gives 55% or more is recorded at DraftKings\' price. '
                  "Judged once after the 2027 regular season.</p>", sid="v2")
    right += check_table(t.get("v2"))
    return U.page("simulator", tip, left, right, top=retro(d))


# ------------------------------------------------------------------------------------------------ prop types

ORDER = ["M", "S1", "S1PA", "A", "A_main", "B", "B_main", "B12", "B12_main", "T2", "T2_main", "T", "O"]


def proptypes(c: Ctx) -> str:
    tip = "<p>How each tracker has done on each kind of prop. A window onto the records, not a test.</p>" + NOT_PASSED
    per = c.per
    c.records["proptypes"] = {"rec": f"{len(per)} records", "open": 0, "tag": ""}
    if not per:
        return U.page("proptypes", tip, U.note("No graded bets yet."))
    ll, ks, panes, opts = Pt.engine_logloss(c.d.get("engine_interim")), [k for k in ORDER if k in per], "", []
    for i, k in enumerate(ks):
        b, unit, rows = per[k], Pt.TRACKERS[k][1], []
        nm, q = name_of(k)
        opts.append((k, esc(nm) + (f", {q}" if q else "")))
        for m, x in [("all", b["all"])] + sorted(b["by_market"].items(), key=lambda t: -t[1]["n"]):
            if not x["n"]:
                continue
            lm = (ll.get(k) or {}).get(m)
            extra = (f', closing value {pct(x["clv"])} on {x["clv_n"]:,}' if x["clv"] is not None else "") + (f', log loss {signed(lm["d"], 3)} against DraftKings' if lm else "")
            rows.append({**frow(k, x, "All props" if m == "all" else Pt.LABEL.get(m, m), f'{P.record(x["W"], x["L"], x["P"])}, {signed(x["profit"], 2) + " units" if unit == "units" else money(x["profit"])}{extra}'), "cls": "roll" if m == "all" else ""})
        panes += f'<div data-t="{k}"{"" if i == 0 else " hidden"}>{U.forest(rows, 0.6)}{U.note(f"""Weeks {", ".join(map(str, b["weeks"]))}. {esc(Pt.TRACKERS[k][2])}""")}</div>'
    cells = [(k, m, x) for k in ks for m, x in per[k]["by_market"].items() if Pt.verdict(x) in ("pos", "neg", "flat")]
    hit = {v: [(k, m, x) for k, m, x in cells if Pt.verdict(x) == v] for v in ("pos", "neg")}
    luck = f"<p>A pair counts here with {Pt.MIN_BETS} or more graded bets. With this many pairs some clear the line by luck alone, and the trackers share many of the same sides. A clear range is a reason to look again, not a result.</p>"
    top = '<div id="clear">' + U.info_row([(f'<b class="u">{len(hit["pos"])}</b>', "entirely above break-even"), (f'<b class="d">{len(hit["neg"])}</b>', "entirely below it"), (f"{len(cells) - len(hit['pos']) - len(hit['neg'])}", "could be either")],
                                          f"<p>Of {len(cells)} tracker and prop pairs with enough bets, by whether the whole 95% range sits on one side of break-even.</p>" + luck) + "</div>"
    cols = [m for m in Pt.MARKETS if any(m in b["by_market"] for b in per.values())]
    gc = [g for g in Pt.GROUPS if any(g in b["by_group"] for b in per.values())]
    hr = [(f'<button type="button" data-pickt="{k}">{esc(name_of(k)[0])}' + (f"<span>{name_of(k)[1]}</span>" if name_of(k)[1] else "") + "</button>", "", [per[k]["all"]] + [per[k]["by_group"].get(g) for g in gc] + [per[k]["by_market"].get(m) for m in cols]) for k in ks]
    top += U.sec("Every tracker, every prop", U.heat(hr, ["All props"] + gc + [Pt.LABEL.get(m, m) for m in cols], "Tracker", len(gc) + 1, Pt.verdict, f"under {Pt.MIN_BETS} bets or {Pt.MIN_GAMES} games"),
                 "<p>Press a tracker's name to see its props one by one.</p><p>Trackers are not independent: the same side can sit in several of them. With this many cells a few will look good by luck.</p>")
    top += every_model_by_prop()
    left = U.sec("One tracker at a time", f'<div class="flt">{U.pickone("tracker", "Tracker", opts, "data-tracker")}</div>{panes}',
                 "<p>Most of these are noise this early. A coin-flip bet moves the return by about 14 points at 50 bets, so read the range, not the square. A prop earns a second look only when its whole range clears the line.</p><p>Dropping or adding a prop for a tracker would be a new rule with its own test.</p>", sid="one")
    full = lambda k: ", ".join(q for q in name_of(k) if q)
    hrows = [frow(k, x, Pt.LABEL.get(m, m), f'{full(k)}. {x["n"]:,} bets, {P.record(x["W"], x["L"])}') for v in ("pos", "neg") for k, m, x in sorted(hit[v], key=lambda t: -abs(t[2]["roi"]))]
    right = U.sec("Ranges on one side of break-even", U.forest(hrows, 0.6) if hrows else U.note("None yet."), luck)
    right += U.more("How these are counted", U.why(["Returns are profit over money staked, at the price each tracker recorded. Ranges resample whole games, 4,000 times with a fixed seed. Official S1 on its own tab resamples weeks, so its range there differs.",
                    "TabPFN's forecasts and the per-prop forecast tracking are not bets and have no record here. Only the TabPFN rule attaches a price, on pass and rush attempts.",
                    "Log loss is the engine's minus DraftKings' on the same props in Test M so far. Lower is better, so a positive number means DraftKings was closer."]))
    return U.page("proptypes", tip, left, right, top=top)


def every_model_by_prop() -> str:
    """The chart of every model against every prop (site/grid.py). The script draws it from grid.js, read only when this page opens."""
    ctl = ('<div class="flt">' + U.pickone("show", "Show", [("both", "Good price and model likes it"), ("model", "Model likes it, any price"), ("acc", "Forecast accuracy")])
           + U.pickone("yrs", "Games", [("2026", "2026, weeks 5 to 15"), *([("later", G.later_label(w)), ("season", G.season_label(w))] if (w := G.later()) else []), ("2025", "2024 and 2025")]) + U.pickone("ver", "Model used", [("own", "On its own"), ("mixed", "Mixed with the market price")]) + "</div>")
    return U.sec("Every model, every prop", ctl + '<div data-grid><p class="nt">Loading the models.</p></div>',
                 "<p>How each model did on each prop in tests already saved. Press a prop's name to sort by it, a square for its record and range.</p>"
                 "<p>A good price beats the other books' fair price. For anytime TD, it pays more than the other books' average. One bet per player, prop and game. "
                 "2024 and 2025 prices carry no times, so some may never have been on offer together.</p>"
                 "<p>Anytime TD takes yes bets only, is not in All props and has 4 weeks in weeks 5 to 15. Longest plays have no price test. Under 2024 and 2025, rows with the props mix have 2025 only.</p>"
                 "<p>Accuracy scores the whole range of outcomes a model gives, and log loss for anytime TD. Models are scored on different numbers of players. "
                 "player_sim, game_sim_props and the play-by-play game simulator are scored only on players who ended with a stat line. "
                 "For B-1.1, CatBoost, R-props-1, T-props-1 and TabICLv2, accuracy scores a version that knew who played, and the price views do not.</p>"
                 "<p>The projection, recalibrated projection and player_sim use the game's closing line, and the two projections use averages that include later games. "
                 "A-1.0 was told who was active about 90 minutes before kickoff. Some Market Hawk models used the weather recorded at the game. "
                 "The props mix and every mix with the market price contain the price, so liking a side is not a separate second check.</p>"
                 "<p>2026 so far starts at week 5, the first week with timed prices from two or more books. It adds the weeks up, and its range is worked out from every week.</p>"
                 "<p>Weeks since week 15 are not like weeks 5 to 15. The models made their forecasts before the games and before most of the prices (a row marked rebuilt was made later from the same information), so they lack later injury news, the closing line, "
                 "the active list and game-day weather. Yards and count forecasts are rounded to the nearest tenth of a percent. Anytime TD forecasts are each model's own, made before the games unless the row says rebuilt, and its prices come from a different set of books than weeks 5 to 15. "
                 "player_sim, player_sim_recalibrated and game_sim_props are scored there only on the lines most other models have.</p>"
                 "<p>With this many squares some clear the line by luck. A good square is a lead to test, not a result.</p>", sid="bymodel")


# ------------------------------------------------------------------------------------------------ agreement

FLAG = AD.FLAGS
FLAG_NAME = {**Pt.AG_NAME, "S1": "Player props", "D1": "D1, DraftKings line too high", "D2": "D2, pricey under at the higher line"}


def lamps(label: str) -> str:
    """The trackers that flagged a side, and only those."""
    on = [f for f in FLAG if f in label.split("+")]
    return f'<span class="lamps" role="img" aria-label="{esc(", ".join(FLAG_NAME[f] for f in on))}">' + "".join(f'<i class="on f-{f}" title="{esc(FLAG_NAME[f])}">{f}</i>' for f in on) + "</span>"


def named(label: str) -> str:
    return ", ".join(FLAG_NAME[f] for f in FLAG if f in label.split("+"))


CROWD = {"most": "Two thirds or more agree", "half": "Half to two thirds", "few": "Under half"}
ENGINE_STAT = {"int": "pass_int"}


def cheapest(r: dict) -> tuple[str, float]:
    return min(((f, v) for f in FLAG if (v := num(r.get(f"cost_{f}"))) is not None), key=lambda x: x[1])


def crowd_key(r: dict) -> tuple:
    return (f'2026_{int(r["week"]):02d}_{r["game"].replace("|", "_")}', r["player_id"], ENGINE_STAT.get(r["market"], r["market"]), float(r["line"]), r["side"].lower())


AGREE_NOTE = ("<p>If agreement helps, the top two rows should sit to the right of the bottom one. All graded sides from week 11 on, 1 unit each. The cheapest price flatters rows with more trackers, because they get the best of several prices. "
              "If a row only looks good on one setting, the price is doing the work. With this many rows a few will look good by luck.</p>")


def company(led: pl.DataFrame) -> list[dict]:
    """The added trackers' sides at their own price: with another tracker on the same side, and alone."""
    out = []
    for f in (f for f in AD.ADDED if f"cost_{f}" in led.columns):
        mine = led.filter(pl.col(f"cost_{f}").is_not_null())
        for name, d, cls in ((f"{FLAG_NAME[f].split(',')[0]} with another tracker", mine.filter(pl.col("n_src") > 1), ""), ("Alone", mine.filter(pl.col("n_src") == 1), "sub")):
            x = Pt.cell([{"game": r["game"], "result": {"win": "W", "loss": "L", "push": "P"}.get(r["result"], r["result"]) if r[f"profit_{f}"] is not None else "pending", "stake": 1.0, "profit": r[f"profit_{f}"]} for r in d.iter_rows(named=True)])
            if x["n"]:
                out.append(frow("", x, name=name, unit="sides", cls=cls))
    return out


PAIR_ORDER = ["rec", "rec_yds", "rush_att", "rush_yds", "pass_att", "pass_cmp", "pass_yds", "pass_td", "pass_int", "tds"]
PAIR_NAMES = {"pass_int": "Interceptions", "tds": "Anytime TD"}


PAIR_YEARS = {"2026": "2026", "2024_25": "2024 and 2025"}              # the chart's columns


def pair_lists(c: Ctx, files: list[dict], before: list[dict] = ()) -> dict:
    """What opens when a pair is tapped: `h`, each pick as a row, and `p`, for each pair by its button's key its names and, for each of the chart's columns it has picks in,
    the totals, notes and weeks, newest first, as [name, record, units, won or lost, rows of h]. files: 2026, the weeks the pair was chosen on first, then the weeks since,
    and the two are never added together. before: 2024 and 2025."""
    rows, out = [], {}

    def row(r: dict, team: str) -> int:
        said_ = (f'Anytime TD, scored {r["y"]:g}' if r["y"] else "Anytime TD, did not score") if r["prop"] == "tds" else f'{r["side"].capitalize()} {r["line"]:g}, had {r["y"]:g}'
        rows.append(U.pick(U.face(c, r["player_id"], team, ask=False), r["player"], said_, [], P.american(r["be"]), U.book(r["venue"]), U.outcome({"win": "W", "loss": "L", "push": "P"}[r["result"]], True, True)))
        return len(rows) - 1

    def sums(d: list[dict]) -> list:
        w, l, p = (sum(r["result"] == x for r in d) for x in ("win", "loss", "push"))
        u = round(sum(r["profit"] for r in d), 1)
        return [P.record(w, l, p) if d else "No picks", f'{"+" if u >= 0 else "−"}{abs(u):.1f}u' if d else "", (u > 0) - (u < 0)]
    span = lambda ws: f"week {ws[0]}" if len(ws) == 1 else f"weeks {ws[0]} and {ws[1]}" if len(ws) == 2 else f"weeks {ws[0]} to {ws[-1]}"  # noqa: E731

    def entry(m: str, k: int, models: list[str]) -> dict:
        return out.setdefault(f"{m}|{k}", {"m": " + ".join(models), "w": PAIR_NAMES.get(m) or Pt.LABEL[m], "y": []})

    def add(m: str, k: int, models: list[str], year: str, tot: list, note: list, picks: list, week) -> None:
        """picks: (row of h, pick). week(pick): (what to sort by, the week's name)."""
        weeks = {}
        for i, r in picks:
            weeks.setdefault(week(r), []).append((i, r))
        entry(m, k, models)["y"].append({"id": year, "yr": PAIR_YEARS[year], "t": tot, "n": note, "k": [[w[1], *sums([r for _, r in weeks[w]]), [i for i, _ in weeks[w]]] for w in sorted(weeks, reverse=True)]})

    if files:
        at = []
        for f in files:
            teams = []
            for r in f["picks"]:
                a, b = r["game_id"].split("_")[2:]
                teams.append(row(r, c.team({"week": r["week"], "player_id": r["player_id"], "player": r["player"], "away": a, "home": b, "team": None})))
            at.append(teams)
        chart, since = files[0], files[1:]
        for m, ps in chart["chart"].items():
            mine = [[(i, r) for i, r in zip(ix, f["picks"]) if r["prop"] == m] for ix, f in zip(at, files)]
            first = sorted({r["week"] for _, r in mine[0]})
            for k, models in enumerate(ps, 1):
                by = [[(i, r) for i, r in d if k in r["pairs"]] for d in mine]
                if not any(by):
                    continue
                gone = {f["weeks"][0]: ([x for x in models if x in f["absent"].get(m, [])]) for f in since}
                late = {f["weeks"][0]: m == "tds" and not f["td"] for f in since}
                can = [w for w in gone if not gone[w] and not late[w]]
                tot = [["On the chart, " + span(list(range(first[0], first[-1] + 1))), *sums([r for _, r in by[0]])]] if first else []
                tot += [["Since, " + span(can), *sums([r for d in by[1:] for _, r in d])]] if can else []
                note = [f'{" and ".join(x)} {"has" if len(x) == 1 else "have"} no week {w} forecasts.' for w, x in gone.items() if x] + [f"Week {w} touchdowns are not graded yet." for w, x in late.items() if x and not gone[w]]
                note += [f'Week {f["weeks"][0]} forecasts from {" and ".join(x)} were rebuilt after the games.' for f in since if f["weeks"][0] in can and (x := [q for q in models if q in f["rebuilt"]])]
                add(m, k, models, "2026", tot, note, [x for d in by for x in d], lambda r: (r["week"], f'Week {r["week"]}'))
    for f in before:
        ix = [row(r, r["team"]) for r in f["picks"]]
        for m, ps in f["chart"].items():
            for k, models in enumerate(ps, 1):
                d = [(i, r) for i, r in zip(ix, f["picks"]) if r["prop"] == m and k in r["pairs"]]
                if d:
                    season = lambda r: int(r["game_id"][:4])  # noqa: E731
                    add(m, k, models, "2024_25", [["On the chart", *sums([r for _, r in d])]], ["These prices carry no times, so some may not have been available."], d, lambda r: ((season(r), r["week"]), f'{season(r)} week {r["week"]}'))
    return {"h": rows, "p": out}


def pairs(d: dict, now: dict | None = None, c: Ctx | None = None, lists: dict | None = None) -> str:
    """The best pairs of models in each prop type, by name, in past games (scripts/model_pairs.py), each over the active week's props that match one (scripts/pairs_week.py).
    A pair's name opens its picks, and a square opens that column's. No square is ringed: a range does not allow for a pair being picked as the best of all of them."""
    name = lambda m: PAIR_NAMES.get(m) or Pt.LABEL[m]  # noqa: E731
    seen = lambda x: "none" if x is None else "thin" if x["n"] <= d["enough"] else "flat"  # noqa: E731
    ks, h = tuple(PAIR_YEARS), ""
    for m in (m for m in PAIR_ORDER if d["props"][m]["pairs"]):
        x = d["props"][m]
        named = lambda i, p: f'{i}. {esc(" + ".join(p["models"]))}'  # noqa: E731
        rows = [(f'<button type="button" data-pair="{m}|{i}">{named(i, p)}</button>' if f"{m}|{i}" in (lists or {}) else named(i, p), "", [p[k] for k in ks]) for i, p in enumerate(x["pairs"], 1)] + [("Every good price", "all", [x["every"][k] for k in ks])]

        def tap(r: int, j: int, cell: dict, m: str = m, ps: list = x["pairs"]) -> str:
            key, year = f"{m}|{r + 1}", ks[j]
            if r >= len(ps) or year not in [y["id"] for y in (lists or {}).get(key, {}).get("y", [])]:
                return ""
            return f'data-pair="{key}" data-yr="{year}" aria-label="{esc(" + ".join(ps[r]["models"]))}, {PAIR_YEARS[year]}: {pct(cell["roi"], 0)} on {cell["n"]:,}. Open the picks."'
        h += f'<div><h3>{name(m)}</h3>{U.heat(rows, list(PAIR_YEARS.values()), "Both models like it", -1, seen, label=name(m) + ", best model pairs", tap=tap)}{pair_props(now, m, c) if now else ""}</div>'
    none = [name(m).lower() for m in PAIR_ORDER if not d["props"][m]["pairs"]]
    return f'<div class="prs">{h}</div>' + U.heat_key(f'{d["enough"]} bets or fewer', ringed=False) + U.note((f'No pair passed on {", ".join(none[:-1])} or {none[-1]}. ' if len(none) > 1 else "") + 'Backtests, not live picks. Every model by name is on <a href="#backtests">Backtests</a>.')


def pair_props(now: dict, m: str, c: Ctx) -> str:
    """The active week's props of one type that match a charted pair and have not kicked off, or why there are none."""
    if not now["week"]:
        return ""
    wk, at = f'Week {now["week"]}', now["priced"].get(m)
    if not now["forecasts"] or m in now["no_forecasts"]:
        return U.note(f"{wk}: no forecasts saved yet.")
    if not at:
        return U.note(f"{wk}: no prices saved.")
    still = [s for s in now["sides"] if s["prop"] == m and dt.datetime.fromisoformat(s["kickoff"]) > c.now]
    times = {s["prices_utc"] for s in still} or {at}                  # games can be priced at different times: the oldest shown is the one to name
    at = min(times)
    old = c.now - dt.datetime.fromisoformat(at) > dt.timedelta(hours=24)
    head = f'{wk}: {"no prop matches" if not still else "1 prop matches" if len(still) == 1 else f"{len(still)} props match"} at prices from {when(at)} ET' + (" or later" if len(times) > 1 else "") + (", over a day old. Check them again." if old else ".")
    h = ""
    for s in still:
        a, b = s["game_id"].split("_")[2:]
        side = "Anytime TD" if m == "tds" else f'{s["side"].capitalize()} {s["line"]:g}'
        h += U.pick(U.face(c, s["player_id"], c.team({"week": now["week"], "player_id": s["player_id"], "player": s["player"], "away": a, "home": b, "team": None})), s["player"], f'{side}, {a} at {b}' + (f', {esc(s["status"].lower())}' if s["status"] else ""),
                    ['<span class="ph1">Pair' + ("s" if len(s["pairs"]) > 1 else "") + " </span>" + ", ".join(map(str, s["pairs"]))], P.american(s["be"]), U.book(s["venue"]))
    return U.note(head) + (U.listing(h, ["Prop", "Pairs", "Price"], "88px 96px", 6, cls="mt ag") if h else "")


def agreement(c: Ctx) -> str:
    d, s, led = c.d, c.d.get("agree_sum"), c.d.get("agree_led")
    tip = "<p>What happened when trackers flagged the same player, stat, line and side. Descriptive, not advice, and not the one-time verdict after week 18. The returns are in-sample.</p>" + NOT_PASSED
    c.records["agreement"] = {"rec": "–", "open": 0, "tag": ""}
    if not s or not s.get("rows") or led is None or not led.height:
        return U.page("agreement", tip, U.note("No ledger yet."))
    led = AD.combined(led, d.get("agree_added"))
    who = '<ul class="who">' + "".join(f"<li>{lamps(f)}{esc(FLAG_NAME[f])}</li>" for f in FLAG) + "</ul>"
    wrap = lambda b, h: f'<div data-b="{b}"{"" if b == "cheap" else " hidden"}>{h}</div>'
    ROLL = {"2+": "Two or more agree", "3+": "Three or more agree", "1": "One tracker alone"}
    head = combo = heats = ""
    for basis in ("cheap", "dear"):
        fr, ht = {"roll": [], "combo": []}, []
        for k, kind, g in [(k, kind, g) for k, kind, g in Pt.agree_groups(Pt.agree_pick_rows(led, basis)) if any(r["result"] in ("W", "L") for r in g)]:
            x = Pt.cell(g)
            nm = ROLL[k] if kind == "roll" else lamps(k)
            fr[kind].append({**frow("", x, name="x", unit="sides"), "name": nm, "k": k})
            ht.append((nm, kind, [x] + [Pt.cell([r for r in g if r["market"] == m]) for m in Pt.AG_COLS] + [Pt.cell([r for r in g if r["market"] not in Pt.AG_COLS])]))
        by = {r["k"]: r for r in fr["roll"]}
        if basis == "cheap" and "2+" in by:
            c.records["agreement"] = {"rec": pct(by["2+"]["v"]), "open": 0, "tag": "2+ return"}
        head += wrap(basis, U.info_row([(U.val(by[k]["v"], pct(by[k]["v"])), w) for k, w in (("2+", "when two or more agree"), ("1", "when one stands alone")) if k in by], AGREE_NOTE) + U.forest(fr["roll"], 0.3, "sides")) if fr["roll"] else ""
        big, few = [r for r in fr["combo"] if not r["thin"]], [r for r in fr["combo"] if r["thin"]]
        combo += wrap(basis, (U.forest(big, 0.6, "sides") if big else U.note("No combination has enough sides yet.")) + (U.more(f"{len(few)} more combinations with too few sides to read", U.forest(few, 0.6, "sides")) if few else ""))
        heats += wrap(basis, U.heat(ht, ["All props"] + [Pt.LABEL[m] for m in Pt.AG_COLS] + ["Other props"], "Flagged by", 1, Pt.verdict, f"under {Pt.MIN_BETS} bets or {Pt.MIN_GAMES} games", rank=True))
    left = f'<div id="pay"><div class="vw">{U.tabs("basis", [("cheap", "Cheapest price"), ("dear", "Dearest price")], "Price each side at the cheapest or the dearest of the prices its trackers recorded")}</div>{head}</div>'
    left += U.sec("When these eight trackers agree", who + combo, f"<p>The letters are the trackers that flagged the side, and only those. Player props is rule S1. D1 is the under when DraftKings' line is above FanDuel's and our projection is at least 10% under it. D2 is the under at the higher of the two lines when it costs more than -120, with no model behind it. S1, D1 and D2 joined on December 24, after weeks 11 to 15 were played, so they are shown and never judged here. D1, D2 and S1 often react to the same line gap, and S1 and the props mix share a simulator, so two of them agreeing can be one idea counted twice. {link('docs/agreement_rules.md', 'Rules')}.</p><p> Many sides are the same player at several lines, so the counts overstate the evidence. The range counts games and does not.</p>")
    left += "" if not (co := company(led)) else U.sec("Player props, D1 and D2", U.forest(co, 0.6, "sides"), "<p>Each one's own sides at its own price, split by whether any of the other seven flagged the same side. Weeks 11 on, in-sample.</p>", sid="added")
    cr = Bd.crowd()
    if cr["models"]:
        live = [{"name": esc(CROWD[k]), "sub": f'{t["settled"]:,} bets, {P.record(t["wins"], t["losses"])}', "v": t["roi"]["mean"], "lo": None if t["settled"] < 20 else plain(t["roi"]["lo"]), "hi": None if t["settled"] < 20 else plain(t["roi"]["hi"])}
                for k, t in cr["bands"].items() if t["settled"]]
        left += U.sec(f"How many of the {cr['models']} models agree", (U.forest(live, 0.35) if live else "") + U.note("$5 on paper for each good price, grouped by how many models like the side." if live else f"Starts with {esc(cr['from'].replace(', 2026', ''))}. Results show after each week's games."),
                      f"<p>Every good price is recorded, whatever the models say. A good price beats the fair price of two or more other sportsbooks. Then it is grouped by the share of the {cr['models']} models that give the side a better chance than its price needs. Many models share methods, so they are not separate opinions. Unvalidated, no orders, judged once after week 18 of 2027. {link('docs/crowd_forward_rules.md', 'Rules')}.</p>", sid="count")
    pr = Bd.model_pairs()
    try:
        c.d["pair_file"] = pair_lists(c, Bd.pair_picks(), Bd.pair_picks_before())
    except Exception as e:  # noqa: BLE001 - the chart stands without its lists
        print(f"the pairs' pick lists are left out: {type(e).__name__}: {e}")
        c.d["pair_file"] = {"h": [], "p": {}}
    left += U.sec("Best model pairs by prop type", pairs(pr, Bd.pairs_now(), c, c.d["pair_file"]["p"]), f'<p>Good prices where both models gave the side a better chance than its price needs. Each prop shows its five best pairs that returned over {pr["return"]:.0%} on more than {pr["enough"]} bets in 2026, weeks 5 to 15. A pair that did so in 2024 and 2025 too comes first. Passing TDs are ranked on 2024 and 2025, since no pair passed in 2026.</p>'
                  f'<p>These are the best of up to {pr["models"] * (pr["models"] - 1) // 2:,} pairs in each prop, so some are there by luck, and none has been tested on new games. Many pairs made the same bets.</p>'
                  f'<p>Anytime TD in 2026 is weeks 8 to 11 only, {pr["props"]["tds"]["every"]["2026"]["games"]} games. Prices for 2024 and 2025 carry no times, so those bets may not have been available. The props mix has forecasts from 2025 on and contains DraftKings\' own price. {link("docs/edge_audit/model_inventory.psv", "What each model is")}.</p>'
                  "<p>Under each chart are the coming week's props that match: a good price when prices were last saved, and both models of a numbered pair like the side. Prices are after exchange fees. Refresh all makes this list again.</p>"
                  "<p>Tap a square for that pair's picks in those years, or a pair's name for 2026. Each pick is one unit, by week, with its price and result. A finished week of 2026 is added by the first Refresh all after its stats are in, and is kept apart from the weeks the pair was chosen on. Picks on players who did not play are left out. Unvalidated.</p>", sid="pairs")
    rest_ = ", ".join(sorted(Pt.LABEL.get(m, m) for m in led["market"].unique().to_list() if m not in Pt.AG_COLS))
    left += U.sec("By prop", heats, (f"<p>Other props: {esc(rest_)}.</p>" if rest_ else "") + "<p>A heading orders the rows by its column, best first, then worst first. Squares with enough bets come before dashed ones. Flagged by brings back the first order. The three totals stay on top.</p><p>With this many cells a few will look good by luck. Read whole rows first.</p><p>One player can be here at several lines, so the counts overstate the evidence.</p>")
    stamp = c.now.strftime("%Y-%m-%dT%H:%M:%SZ")
    multi = led.filter(pl.col("n_src").cast(pl.Int64) >= 2)
    cur, fin = multi.filter(pl.col("kickoff") > stamp), multi.filter(pl.col("kickoff") <= stamp, pl.col("phase").is_in(["sample", "new_markets", "added"]), pl.col("kickoff") >= AG.SAMPLE_START)

    def rows(df: pl.DataFrame, lim: int) -> str:
        h, show = "", Ag.one_per_prop(df.sort(["kickoff", "n_src"], descending=[True, True]).to_dicts())[:lim]
        agree = Bd.agreeing(cr["chances"], [dict(zip(("game_id", "player_id", "market", "line", "side"), crowd_key(r)), be=cheapest(r)[1]) for r in show])
        for r in show:
            lo, n = cheapest(r), agree.get(crowd_key(r))
            a, b = r["game"].split("|")
            res = {"win": "W", "loss": "L", "push": "P", "void": "void"}.get(r["result"])
            h += U.pick(U.face(c, r["player_id"], c.team({**r, "away": a, "home": b, "team": None})), r["player"], esc(said(r["side"], r["line"], r["market"])) + (f', {len(r["alts"])} more line{"" if len(r["alts"]) == 1 else "s"}' if r["alts"] else "") + (f'<span class="s sub2">{n[0]} of {n[1]} models agree</span>' if n else ""), [lamps(r["srcs"])], P.american(lo[1]), U.book(r.get(f"venue_{lo[0]}")),
                        U.outcome(res, r["kickoff"] <= stamp), "", f'Opposite side: {esc(named(r["opp"]))}' if r.get("opp") else "")
        return U.listing(h, ["Side", "Flagged by", "Cheapest", "Result"], "112px 72px 44px", 10, cls="ag")
    c.records["agreement"]["open"] = cur.height
    right = U.sec("Sides two or more trackers share", (rows(cur, 200) if cur.height else U.note("No game still to come has a shared side in the last ledger. Engine sides join within hours of kickoff.")),
                  f'<p>Ledger built {when(s["built_utc"])} ET with {s["rows"]:,} sides. Nothing here is a new pick except the TabPFN rule: a forecast that beats the best DraftKings or FanDuel price by 3% or more, pass and rush attempts only.</p><p>Models agree when they give the side a better chance than the price shown needs, from forecasts made once before the week. A side with no count is a long shot or a line the models have no forecast for.</p>', sid="shared")
    if fin.height:
        n = len(Ag.one_per_prop(fin.to_dicts()))
        right += U.sec("Finished shared sides", rows(fin, 60), f"<p>The latest {min(60, n)} of {n:,}.</p>")
    ph_html = ""
    for phase, title, about in (("sample", "Games from Sunday, Dec 6 on", "Counted in the one look after week 18."), ("new_markets", "New markets, from Dec 18 on", "Engine sides in markets only the engines flag, and engine flags on touchdowns, interceptions and TD passes. Reported, never counted in the one look."),
                                ("descriptive", "Weeks 11, 12 and Thursday of week 13", "Visible before the rules were written, so never counted.")):
        ph = s["phases"].get(phase, {"rows": 0, "labels": [], "with_close": 0, "weeks": []})
        body = U.note(f'{about} {ph["rows"]:,} sides, {ph["with_close"]:,} with a Pinnacle close.')
        if ph["rows"]:
            body += U.table(["Flagged by", "Record", "Open", "Closing value"], [[(lamps(r["label"]), r["label"]), (f'{P.record(r["win"], r["loss"], r["push"])}<span class="s sub2">{r["n"]:,} sides, {r["void"]} void</span>', r["n"]), str(r["pending"]),
                             "<br>".join(f'{f} {pct(v["clv_mean"])}<span class="s"> on {v["clv_n"]}</span>' for f, v in r["legs"].items() if v["clv_n"]) or '<span class="s">none yet</span>'] for r in ph["labels"][:30]], cap=6)
        ph_html += U.more(title, body)
    ol = s.get("one_look", {}).get("comparisons", {})
    if ol:
        ph_html = U.table(["Tracker's own price", "Agree", "Alone", "Status"], [[f'{lamps(r["ref"])}<span class="s sub2">{"with another model" if r["kind"] == "model" and r["ref"] != "O" else "with Outliers" if r["kind"] == "O" else "with a model"}</span>',
                           (f'{pct(r["agree_clv"])}<span class="s sub2">{r["agree_n"]} of 30</span>', r["agree_clv"]), (f'{pct(r["alone_clv"])}<span class="s sub2">{r["alone_n"]} of 30</span>', r["alone_clv"]), f'{"Enough" if r["eligible"] else "Too few"}<span class="s sub2">{r["agree_weeks"]} of 5 weeks</span>'] for r in ol.values()]) + ph_html
    right += U.sec("The planned test", ph_html, f"<p>Judged once after week 18, on closing-line value, not on the returns above: for the first five trackers only: when another of the five agrees, against when it stands alone among them. Judged only with 30 or more rows with a close in each group from 5 or more weeks. No verdict until then. {link('docs/agreement_rules.md', 'Rules')}.</p>", sid="test")
    right += U.more("What is left out", U.why([f'{s["unmatched_outliers"]:,} outlier players were left out because no single roster match was found. Game lines are not in the ledger. Engine sides are provisional until the week is run. The B flag stays on Engine B-1.1.']))
    return U.page("agreement", tip, left, right)


# ------------------------------------------------------------------------------------------------ backtests

Y = (("y2026", "2026"), ("y2024_25", "2024-25"))
NEW_YEARS = "2026 is about 11 weeks for props and 4 for touchdowns"


def plain(v: float | None) -> float | None:
    """A figure, or None where it is missing or could not be worked out."""
    return None if v is None or not math.isfinite(v) else float(v)


def result(x: dict | None) -> str:
    """Return, bet count and 95% range of one backtest. Colored only when the whole range is on one side of zero, so luck does not read as a winner."""
    if not x or not x["bets"] or plain(x["roi"]) is None:
        return '–<span class="s sub2">no bets</span>'
    lo, hi = plain(x["lo"]), plain(x["hi"])
    sure = lo is not None and (lo > 0 or hi < 0)
    rng = P.span_text(lo, hi) if lo is not None else "too few bets"
    return f'<b class="{U.tone(x["roi"]) if sure else ""}">{pct(x["roi"])}</b> <span class="s">{x["bets"]:,} {"bet" if x["bets"] == 1 else "bets"}</span><span class="s sub2">{rng}</span>'


def versus(rows: list[dict], first: str, cap: int, years: tuple = Y) -> str:
    """Every row in both periods, averages first and then by name. Not sortable: the top of a sorted list would look like a pick."""
    order = sorted(rows, key=lambda r: (not r["name"].startswith("average"), r["name"].lower()))
    return U.table([first] + [n for _, n in years], [[esc(r["name"])] + [result(r[k]) for k, _ in years] for r in order], cap=cap, cls="vs", sort=False)


def kinds(rows: list[tuple[str, str, dict, str]], years: tuple) -> str:
    """One bet type a row with the average of every model in both periods; opened, every model. rows: name, line under it, the average's cells, what opens."""
    return (f'<div class="ty"><div class="tyh" aria-hidden="true"><span>Average of every model</span>{"".join(f"<span>{n}</span>" for _, n in years)}</div>'
            + "".join(U.more(f'<span class="n"><b>{esc(n)}</b>{f"<span class={chr(34)}s sub2{chr(34)}>{esc(s)}</span>" if s else ""}</span>' + "".join(f'<span class="c"><i class="sr">{y}: </i>{result(a[k])}</span>' for k, y in years), body) for n, s, a, body in rows) + "</div>")


def paper_rule(r: dict) -> str:
    """One of the four paper rules: what it needs, and its record once there is one."""
    t = r["tally"]
    if not t["bets"]:
        rec, more_ = '<b class="s">No bets yet</b>', ""
    else:
        won, lost = (t["scored"], t["settled"] - t["scored"]) if "scored" in t else (t.get("wins", 0), t.get("losses", 0))
        rec = f'<b>{P.record(won, lost)}</b>' if t.get("settled") else '<b class="s">None finished</b>'
        roi = t.get("roi")
        x = {"bets": t.get("settled", 0), "roi": roi.get("mean"), "lo": roi.get("lo"), "hi": roi.get("hi")} if isinstance(roi, dict) else {"bets": t.get("settled", 0), "roi": roi, "lo": t.get("roi_lo"), "hi": t.get("roi_hi")}
        got = plain(x["roi"])
        few = x["bets"] < 20 or plain(x["lo"]) is None
        clv = plain((t.get("clv") or {}).get("clv"))
        bits = [f'{t["bets"]:,} {"bet" if t["bets"] == 1 else "bets"}' + (f', {t["open"]} open' if t["open"] else "") + (f', {t["voids"]} void' if t["voids"] else "")]
        if got is not None:
            bits += [f'{"−" if t["net_usd"] < 0 else "+"}${abs(t["net_usd"]):,.2f} on paper', f'Return {pct(got)}, ' + ("too few bets" if few else f'95% range {P.span_text(x["lo"], x["hi"])}')]
        if "scored_rate" in t:
            bits.append(f'Scored {share(t["scored_rate"], 1)}, prices needed {share(t["needed"], 1)}')
        if clv is not None:
            bits.append(f'Against the last price {pct(clv)}, {t["with_close"]:,} bets')
        more_ = "".join(f"<span>{b}</span>" for b in bits)
    return f'<li class="prule"><span class="n"><b>{esc(r["name"])}</b><span>{esc(r["needs"])}</span></span><span class="q">{rec}{more_}</span></li>'


def paper_bets(rules: list[dict]) -> str:
    """Every bet the paper rules recorded, newest first."""
    rows = []
    for r in rules:
        for b in r["rows"]:
            what = "to score" if r["id"] == "TD" else said(b["side"], b["line"], b["market"]) if b.get("line") is not None else ""
            done = {"win": '<b class="u">Won</b>', "loss": '<b class="d">Lost</b>', "push": "Push", "void": "Void"}.get(b.get("result") or "", "Open")
            rows.append(((b["season"], b["week"], str(b.get("moment") or "")), [f'{esc(b.get("player") or b["player_id"])}<span class="s sub2">{esc(what)}, {esc(b.get("venue") or "")}, week {b["week"]}</span>', esc(r["name"]), share(plain(b.get("be")), 1), share(plain(b.get("p")), 1), done]))
    rows.sort(key=lambda x: x[0], reverse=True)
    return U.more(f"Every paper bet, {len(rows):,}", U.table(["Bet", "Rule", "Price needs", "Model", "Result"], [x for _, x in rows], cap=12, sort=False)) if rows else ""


def backtests(c: Ctx) -> str:
    b, rules = Bd.backtests(), Bd.records()
    p, td, games = b["props"], b["tds"]["models"], b["games"]
    # needs[0] is the test Will asked for: a good price and the average of every model likes the side
    best = p["needs"][0]
    tip = f"<p>Nothing here is validated. {NEW_YEARS}, so luck can explain most of it. Prices for 2024-25 carry no times, so those bets may not have been available.</p>" + NOT_PASSED
    lead = lambda k, n: (pct(best[k]["roi"]), f'{n}, {best[k]["bets"]:,} bets<br>{P.span_text(best[k]["lo"], best[k]["hi"])}')
    left = U.sec(best["name"], U.info_row([lead(k, n) for k, n in Y]) + U.note('Player props. Neither season shows an edge: both ranges run from a loss to a gain.' if all(best[k]["lo"] < 0 < best[k]["hi"] for k, _ in Y) else "Player props."),
                 "<p>Return per $1 bet, with the 95% range. A good price pays more than the fair price of the other sportsbooks. The model here is the average of every model.</p>", sid="both")
    left += U.sec("By prop type", kinds([(x["name"], "", x["average"], versus(x["models"], "Model", 12)) for x in b["types"]], Y) + U.note("Bet types were never judged one by one, so a good-looking one is a lead, not a finding."),
                  "<p>A good price and a model that likes the side, one prop type at a time. Open a type for every model in it, listed by name. Prices for 2024-25 carry no times. Under 20 bets no range is shown.</p>", sid="types")
    rows = [{"name": esc(g["name"]) if k == "y2026" else "2024-25", "sub": f'{"2026, " if k == "y2026" else ""}{g[k]["bets"]:,} bets, {g[k]["label"].lower()}', "v": g[k]["roi"], "lo": plain(g[k]["lo"]), "hi": plain(g[k]["hi"]), "cls": "" if k == "y2026" else "sub"}
            for g in p["needs"] for k, _ in Y if g[k] and g[k]["bets"]]
    left += U.sec("What each condition adds", U.forest(rows, 0.15), "<p>The same props, kept by price, by model, by both or by neither. Negative evidence: the whole range is below break-even. Inconclusive: it is not, and the result did not pass the checks for promising either.</p>", sid="needs")
    pts = [[round(m["y2026"]["roi"] * 100, 1), round(m["y2024_25"]["roi"] * 100, 1), m["name"], m["y2026"]["bets"], m["y2024_25"]["bets"], int(m["name"] == Bd.AVERAGE["props"])] for m in p["models"] if all(m[k] and m[k]["bets"] >= 20 for k, _ in Y)]
    models = U.sec(f'All {len(p["models"])} models, both conditions', P.chart("cloud", pts, f"Return in 2026 against return in 2024-25 for {len(pts)} models. Every figure is in the table below.") + versus(p["models"], "Model", 12),
                  f'<p>Each square is one model. The yellow lines are break-even. With this many models, some land in the top right by luck. They bet many of the same props, so they rise and fall together. The Market Hawk models here are their first versions. Listed by name, not by result. Green or red only when the whole 95% range is on one side of zero. {link("docs/edge_audit/model_inventory.psv", "What each model is")}.</p>', sid="models")
    full = [r for r in p["rules"] if r["name"] != "All props"]
    many, few = [r for r in full if r["y2026"] and r["y2026"]["bets"] >= 20], [r for r in full if not r["y2026"] or r["y2026"]["bets"] < 20]
    every = U.sec(f"All {len(full)} rules, both conditions", versus(many, "Rule", 10) + (U.more(f"{len(few)} rules with under 20 bets in 2026", versus(few, "Rule", 12)) if few else ""),
                  "<p>The model is the one average of every model for each rule. No bets in 2024-25 means the prices the rule needs were not saved then, or nothing passed. Listed by name, not by result.</p>", sid="rules")

    began = any(r["tally"]["bets"] for r in rules)
    right = U.sec("Four paper rules", f'<ul class="prules">{"".join(paper_rule(r) for r in rules)}</ul>' + ("" if began else U.note(f"They start with {esc(rules[0]['from'].replace(', 2026', ''))}.")) + paper_bets(rules),
                  f'<p>$5 on paper for each bet, no orders. Judged once, after week 18 of 2027. No past result gave any of them a proven edge. {link("docs/edge_forward_rules.md", "Prop rules")}, {link("docs/td_forward_rules.md", "touchdown rule")}.</p>', sid="paper")
    a = next(m for m in td if m["name"] == Bd.AVERAGE["props"])
    bar = lambda v: f'<span class="mb"><i style="width:{v * 100:.1f}%"></i></span>{share(v, 1)}'
    top = U.table(["Ten likeliest scorers", "Average model", "Sportsbooks"], [[f'{n}<span class="s sub2">{a["top10"][k]["weeks"]} weeks</span>', bar(a["top10"][k]["model"]), bar(a["top10"][k]["books"])] for k, n in Y], cls="ten", sort=False)
    hit = lambda x: f'<b>{share(x["model"], 1)}</b><span class="s sub2">books {share(x["books"], 1)}</span>'
    order = sorted(td, key=lambda m: (not m["name"].startswith("average"), m["name"].lower()))
    right += U.sec("Anytime touchdowns", top + U.note("Share of each week's ten who scored.") + U.more(f"All {len(td)} models", U.table(["Model", "2026", "2024-25"], [[esc(m["name"])] + [hit(m["top10"][k]) for k, _ in Y] for m in order], cap=12, cls="vs", sort=False))
                   + U.more("What betting them returned", versus([{"name": m["name"], **m["bets"]} for m in td], "Model", 12) + U.note("Yes side only, one bet per player and game, when the price beat the other books' average and the model's chance beat the price.")),
                   f'<p>Each week, the ten players the model thinks likeliest to score against the ten the sportsbooks do. In 8 of the 23 weeks of 2024-25 both lists held the same players, so that comparison rests on 15 weeks. T-props-1 and T-props-2 are the same model here. {link("docs/edge_audit/anytime_td_results.md", "Full results")}.</p>', sid="tds")
    ml = b["moneylines"]["models"]
    mean = lambda ms: next(m for m in ms if m["name"].startswith("average"))
    short = lambda k, n: (("y2026", "2026"), (k, n))
    game = [(n, "Longer record: 2014 to 2024", {"y2026": mean(games[k])["y2026"], "long": mean(games[k])["y2014_24"]}, versus(games[k], "Model", 12, short("y2014_24", "2014 to 2024"))) for k, n in (("spreads", "Spreads"), ("totals", "Totals"))]
    game.append(("Moneylines", "Longer record: 2014 to 2026", {"y2026": mean(ml)["y2026"], "long": mean(ml)["all"]}, versus(ml, "Model", 12, short("all", "2014 to 2026"))))
    win = sorted((m for m in ml if m["winners"]), key=lambda m: (not m["name"].startswith("average"), m["name"].lower()))
    right += U.sec("Spreads, totals and moneylines", kinds(game, (("y2026", "2026"), ("long", "Longer record")))
                   + U.note("Nothing here passed its test. Since 2022 there were too few well-priced spread and total bets to tell. The 2014 to 2024 spread gain is a lead, not a finding: some models were built using those seasons, and it does not hold up after allowing for how many models and rules were tried.")
                   + U.more("Moneylines, favorites and underdogs", versus(ml, "Model", 12, (("favorites", "Favorites"), ("underdogs", "Underdogs"))) + U.note("2014 to 2026. 2025 is almost entirely missing."))
                   + U.more("Moneylines, picking the winner", U.table(["Model", "Picked right", "Market"], [[f'{esc(m["name"])}<span class="s sub2">{m["winners"]["games"]:,} games</span>', f'<b>{share(m["winners"]["model"], 1)}</b>', share(m["winners"]["market"], 1)] for m in win], cap=12, cls="vs", sort=False)
                            + U.note("Share of games where the side given the better chance won, 2014 to 2026. Market is the average sportsbook price. 2025 is almost entirely missing.")),
                   f"<p>A good price and a model that likes the side. {games_most(games)} Most models with no bets in 2026 made no forecasts that year, so they were not tested. The moneyline record has almost no 2025 games. Sportsbook prices for spreads, totals and moneylines carry no times, so some of these bets may not have been available. Exchange prices saved more than 6 hours before kickoff are left out. {link('docs/edge_audit/moneyline_results.md', 'Moneyline results')}.</p>", sid="games")
    right += U.more("Rules and sources", U.why([link("docs/edge_audit/report_tables.md", "Every table of the audit") + ", with a label for each row.", link("docs/edge_audit/methodology_v1.md", "How it was tested") + ", written before the results.",
                    "Two or more sportsbooks had to price the same line. One bet per player, prop and game.", "The 95% range treats each week as one block, because bets in a week move together. Under 20 bets no range is shown."]))
    c.records["backtests"] = {"rec": f'{len(p["models"])} models', "open": sum(r["tally"]["open"] for r in rules), "tag": ""}
    return U.page("backtests", tip, left, right, f"<div>{models}</div><div>{every}</div>")


def games_most(games: dict) -> str:
    n = {k: max((m["y2026"]["bets"] for m in games[k] if m["y2026"]), default=0) for k in ("spreads", "totals")}
    return f"No model made more than {n['spreads']} spread bets or {n['totals']} total bets in 2026, too few to read."


# ------------------------------------------------------------------------------------------------ trends

def edge_picks(d: dict) -> dict:
    """The graded picks behind "Do bigger edges win more?", one entry per tracker. p: [edge, profit in units, week, game, chance the price needs, what it was].
    lo, hi and step cut the histogram (the last bar holds everything above hi), a is where the first selection starts."""
    out = {}
    order = lambda t, x: (str(t), str(x))  # noqa: E731
    if d["mix_rec"].height:
        r = sorted(d["mix_rec"].filter(pl.col("result").is_in(["W", "L"])).to_dicts(), key=lambda x: order(x["start_time"], x["player"]))
        g = {k: i for i, k in enumerate(dict.fromkeys(x["an_game_id"] for x in r))}
        p = [[round(float(x["edge"]) * 100, 3), round(float(x["units"]), 4), int(x["week"]), g[x["an_game_id"]], round(D.break_even(float(x["odds"])), 4), f'{x["player"]} {said(x["side"], x["line"], x["market"])}'] for x in r]
        out["mix"] = {"name": "Props mix", "unit": "%", "axis": "Edge at DraftKings", "step": 1, "hi": 8, "a": 0, "p": p, "g": len(g)}
    if d["ats_rec"].height:
        r = sorted(d["ats_rec"].filter(pl.col("result_ats").is_in(["W", "L"])).to_dicts(), key=lambda x: order(x["start_time"], x["game_id"]))
        g = {k: i for i, k in enumerate(dict.fromkeys(x["game_id"] for x in r))}
        p = [[round(float(x["gap"]), 2), round(float(x["units"]), 4), int(x["week"]), g[x["game_id"]], round(D.break_even(float(x["best_odds"])), 4), f'{x["side"]} {signed(float(x["best_line"]), 1)}, {x["label"]}'] for x in r]
        out["ats"] = {"name": "Spreads", "unit": "pts", "axis": "Edge, in points", "step": 0.5, "hi": 8, "a": 3, "p": p, "g": len(g)}
    for k in [k for k, x in out.items() if not x["p"]]:
        del out[k]
    for x in out.values():
        lo = math.floor(min(q[0] for q in x["p"]) / x["step"]) * x["step"]
        x["lo"] = lo if lo < x["a"] else x["a"] - x["step"]
    return out


def edge_table(x: dict) -> str:
    """The same picks by edge, one row per bar of the histogram, for a reader without the chart."""
    bars: dict[float, list] = {}
    for q in x["p"]:
        bars.setdefault(min(x["hi"] - x["step"], math.floor(q[0] / x["step"] + 1e-9) * x["step"]), []).append(q)
    f = (lambda v: pct(v / 100, 0) if v else "0%") if x["unit"] == "%" else (lambda v: f"{v:g}")
    rows = []
    for b in sorted(bars):
        s = Pt.cell([{"game": q[3], "result": "W" if q[1] > 0 else "L", "profit": q[1], "stake": 1.0} for q in bars[b]])
        rows.append([f'{f(b)} or more' if b >= x["hi"] - x["step"] else f'{f(b)} to {f(b + x["step"])}', P.record(s["W"], s["L"]), U.val(s["profit"], signed(s["profit"], 2)), pct(s["roi"])])
    return U.table(["Edge", "Record", "Units", "Return"], rows, sort=False)


# the season charts under names anyone can read; the rule names stay beside them because the test is registered under those
PLAIN = {"mixrec": "Props mix, wins and losses each week", "mixu": "Props mix, units won so far", "kmo": "Good price or good model? Units won since week 11",
         "eng": "Engines against DraftKings, error each week", "clv": "Props mix, price against the closing price", "venue": "Who has the best price?",
         "units": "Every tracker, units won so far", "evalue": "How strong is the evidence?", "K: market EV > 0": "Good price (rule K)", "Mo: model EV > 0": "Model likes it (rule Mo)"}


def plain_words(x: dict) -> dict:
    return {**x, "title": PLAIN.get(x["id"], x["title"]), "series": [{**q, "name": PLAIN.get(q["name"], q["name"])} for q in x["series"]]}


def trends(c: Ctx) -> str:
    d, t = c.d, c.trend
    tip = "<p>Every record on one line, and how each got there. Descriptive records of unvalidated trackers, not advice.</p>" + NOT_PASSED
    rows = []
    for k, nm, tab in (("S1", "Player props, rule S1", "props"), ("S1PA", "S1 on ParlayAPI lines", "props"), ("M", "Props mix", "mix"), ("A", "Engine A-1.0", "engine"), ("B", "Engine B live", "engine"), ("B12", "Engine B-1.2, shadow", "engine"), ("T2", "T-props-2, shadow", "engine"),
                       ("T", "TabPFN rule", "agreement"), ("O", "Outliers, props only", "outliers")):
        if k in c.per and c.per[k]["all"]["n"]:
            rows.append(frow(k, c.per[k]["all"], nm, href=f"#{tab}"))
    g = d["ats_rec"].filter(pl.col("result_ats").is_in(["W", "L"]), pl.col("label") == "Bet Now") if d["ats_rec"].height else d["ats_rec"]
    if g.height:
        x = Pt.cell([{"game": r["game_id"], "result": r["result_ats"], "profit": float(r["units"]), "stake": 1.0} for r in g.iter_rows(named=True)])
        rows.append(frow("M", x, "Spreads, Bet Now", href="#ats"))
    rows.sort(key=lambda r: -(r["v"] or 0))
    clear = sum(1 for r in rows if not r["thin"] and r["lo"] is not None and r["lo"] > 0)
    left = '<div id="all">' + (U.acc(f"{clear} of {len(rows)}", "records have a whole 95% range above break-even",
                               "<p>Return per $1 staked at each tracker's own recorded price, with a 95% range that resamples whole games. Bigger samples have shorter ranges. None of these is a verdict: each tracker has its own test, judged once.</p>")
                               + U.forest(rows, 0.6) if rows else U.note("No bet is graded yet. Records appear here after a tracker's first graded game.")) + "</div>"
    now_row = lambda f: when(f["at"]) if f["at"] and f["age"] is not None else (f["at"] or "never")
    age = lambda f: "Weekly" if f["stale"] is None else "–" if f["age"] is None else f'<b class="w">{f["age"]:.0f} h</b>' if f["stale"] else f'{f["age"]:.0f} h'
    right = U.sec("How fresh is each source?", U.table(["Source", "Latest (ET)", "Age"], [[esc(f["name"]), (esc(now_row(f)), -(f["age"] or 0)), (age(f), f["age"] if f["age"] is not None else 9999)] for f in t["fresh"]], cap=8),
                  f"<p>At the time this page was built. Orange is over {Tr.STALE_HOURS} hours, a display cue only: quiet days between games are normal.</p>", sid="fresh")
    if t["d"]:
        right += U.sec("D1 and D2, interim", U.table(["Rule", "Bets", "Under won", "Return"], [[f'{x["rule"]}<span class="s sub2">{x["weeks"]} weeks</span>', f'{x["bets"]}<span class="s sub2">{"enough" if x["bets"] >= Tr.PASS_N and x["weeks"] >= Tr.PASS_WEEKS else "too few so far"}</span>', f'{x["under"]:.1f}%',
                       f'{U.val(x["roi"], pct(x["roi"] / 100))}<span class="s sub2">{esc(P.minus(x["interval"]))}</span>'] for x in t["d"]]),
                       f"<p>DraftKings and FanDuel line rules, judged once on weeks 9 to 18. A pass needs 30 or more bets, 5 or more weeks and a range above zero. {link('docs/dkfd_rules_report.md', 'Report')}.</p>", sid="d")
    right += U.more("Retired rules", U.why(["<b>R1, R2, R3 and P1.</b> Action Network stopped serving prop lines after week 4, so they could not be graded as registered.",
                    "<b>S1 on Action Network lines.</b> Stopped for the same reason, so weeks 5 to 8 have no official pick. Official S1 reads ParlayAPI DraftKings and FanDuel lines from week 9.", f'{link("docs/an_props_outage.md", "What happened")}.']))
    wk = [str(w) for w in range(t["first"], t["last"] + 1)]
    ch = "".join(f'<div class="tc">{U.sec(x["title"], P.chart("lines", x, x["title"]), f"""<p>{esc(x["note"])}</p>""")}</div>' for x in map(plain_words, t["charts"]))
    below = U.sec("Week by week", f'<div class="flt">{U.pickone("from", "From week", [(w, w) for w in wk], "data-from", str(t["first"]))}{U.pickone("to", "To week", [(w, w) for w in wk], "data-to", str(t["last"]))}</div><div class="tcs">{ch}</div>', "<p>Rebuilt from the saved files each time the page is built.</p>", sid="weeks")
    e = edge_picks(d)
    if e:
        first = next(iter(e.values()))
        names = " and ".join(x["name"] for x in e.values())
        tables = "".join(f'<div data-by="{k}"{"" if x is first else " hidden"}>{edge_table(x)}</div>' for k, x in e.items())
        slim = {k: {z: v for z, v in x.items() if z != "name"} for k, x in e.items()}
        below = U.sec("Do bigger edges win more?", (f'<div class="vw">{U.tabs("by", [(k, x["name"]) for k, x in e.items()], "Tracker")}</div>' if len(e) > 1 else "")
                      + f'<div class="sift" data-sift="{P.data_attr(slim)}" data-r=""></div>' + U.note("Drag across the bars to choose a range. One found after the results are in can look good by luck, so this is not a test.") + U.more("Show the numbers", tables),
                      f"<p>Every graded pick of {names}, one square each, at the price it was recorded at. A props mix edge is the mix's chance less the chance the price needs. A spread's is the points between our line and the best line. The picks in the range move to the week they were played: won above the line, lost below. The 95% range resamples whole games. Pushes are left out.</p>", sid="sift") + below
    c.records["trends"] = {"rec": f"{len(rows)} records", "open": 0, "tag": ""}
    return U.page("trends", tip, left, right, below, apart=False)

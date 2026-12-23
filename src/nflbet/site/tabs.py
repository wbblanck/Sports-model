"""One function per tab. Each returns the pane's HTML and the pick-details templates it needs; every number comes from `data` (dashboard.load) through
the same helpers the trackers and the old page use, so the two pages cannot disagree."""
from __future__ import annotations

import datetime as dt
import json
import math
import re

import polars as pl

from nflbet import dashboard as D
from nflbet.props import live as Lv
from nflbet.gamesim import mix_live as Mx
from nflbet.props import bestprice as Bp
from nflbet.props import explain as Ex
from nflbet.props import market_ev as Mev
from nflbet.site import field as F
from nflbet.site import parts as P
from nflbet.sources.ids import TEAMS
from nflbet.ui import agree as Ag
from nflbet.ui import proptypes as Pt
from nflbet.ui import settle as Sl
from nflbet.ui import trends as Tr
from nflbet.ui import weather as Wx

esc, num, share, pct = P.esc, P.num, P.share, P.pct
MARKET = {**Pt.LABEL, **{k: v for k, v in D.MARKET.items()}}
LOWER = {k: v.lower().replace("td", "TD") for k, v in MARKET.items()}
UNVAL = P.badge("Unvalidated", "warn", "This tracker has not passed a test on new games. It records what a rule or model selected.")


def when(ts: str) -> str:
    """'Sun Dec 27, 1:00 PM' in Eastern time."""
    t = D.to_et(ts)
    return f"{t:%a %b} {t.day}, {t.hour % 12 or 12}:{t:%M} {'AM' if t.hour < 12 else 'PM'}"


def short(ts: str) -> str:
    t = D.to_et(ts)
    return f"{t:%a} {t.hour % 12 or 12}:{t:%M} {'AM' if t.hour < 12 else 'PM'}"


def iso(ts: str) -> str:
    return Lv.parse_ts(ts).strftime("%Y-%m-%dT%H:%M:%SZ")


def link(path: str, text: str) -> str:
    return f'<a href="{P.REPO}{path}">{esc(text)}</a>'


def bet(side: str, line, market: str) -> str:
    return f'<span class="sd {esc(str(side).lower())}">{esc(str(side).capitalize())}</span> <b>{float(line):g}</b> {esc(LOWER.get(market, market))}'


class Ctx:
    """What several tabs share for one build."""

    def __init__(self, data: dict, now: dt.datetime):
        self.d, self.now, self.live = data, now, data["live"]
        self.stats = data["stats"] if "stats" in data else D.load_stats()
        self._team: dict[str, list] | None = None
        self.final = data.get("final_ids") or set()
        runs = data["runs"]
        self.week = int(runs["week"].cast(pl.Int64).max()) if runs.height else 0
        for k in ("mix_runs", "ats_runs", "pa_rec"):
            if data.get(k) is not None and data[k].height:
                self.week = max(self.week, int(data[k]["week"].cast(pl.Int64).max()))
        self.templates: list[str] = []
        self.search: list[dict] = []
        self.board: list[dict] = []        # open sides already recorded by a tracker
        self.records: dict[str, dict] = {}  # rail: tab -> {rec, state, open}
        self._per = None
        self._trend = None

    @property
    def per(self) -> dict:
        """Every tracker's record by prop, with game-resampled ranges (ui/proptypes)."""
        if self._per is None:
            self._per = {k: Pt.breakdown(v) for k, v in Pt.tracker_rows(self.d).items() if v}
        return self._per

    @property
    def trend(self) -> dict:
        if self._trend is None:
            self._trend = Tr.payload(self.d, self.now)
        return self._trend

    def started(self, ts: str) -> bool:
        return Lv.parse_ts(ts) <= self.now

    def team(self, r: dict) -> str:
        """The player's team: as recorded, else from nflverse game logs by player id (that week, or his latest game before it), and only if that team is in this game."""
        if r.get("team"):
            return r["team"]
        if self._team is None:
            self._team = {}
            for q in (self.stats.select("player_id", "week", "team").sort("week").iter_rows() if self.stats is not None and "team" in self.stats.columns else ()):
                self._team.setdefault(q[0], []).append(q[1:])
        t = next((t for w, t in reversed(self._team.get(r["player_id"], [])) if w <= int(r["week"])), "")
        return t if F.FIX.get(t, t) in {F.FIX.get(x, x) for x in (r["away"], r["home"])} else ""

    def last5(self, pid: str, market: str, week: int) -> list[tuple[int, str, float]]:
        try:
            return Ex.recent_games(self.stats, pid, market, int(week)) if self.stats is not None else []
        except Exception:  # noqa: BLE001 - a missing stats table never breaks the page
            return []

    def recent(self, r: dict) -> str:
        """The player's last five games in this stat before the pick's week, against the line."""
        g = self.last5(r["player_id"], r["market"], int(r["week"]))
        if not g:
            return ""
        ln = float(r["line"])
        top = max([v for *_, v in g] + [ln]) * 1.12 or 1
        bars = "".join(f'<li class="{"hit" if (v > ln) == (r["side"] == "over") and v != ln else ""}"><b>{v:g}</b><i style="--f:{v / top:.3f}"></i><span>Wk {w}<br>{esc(o)}</span></li>'
                       for w, o, v in g)
        n = sum((v > ln) == (r["side"] == "over") and v != ln for *_, v in g)
        return (f'<h3>Last {len(g)} games</h3><ul class="last" style="--lnf:{ln / top:.3f}">{bars}</ul>'
                f'<p class="cap">The rule marks the line, {ln:g}. {n} of {len(g)} landed on this side. Context only, not an input.</p>')


# ------------------------------------------------------------------------------------------------ player props (S1)

def s1_flags(r: dict) -> str:
    out = ""
    if r.get("inj_against") == "true":
        out += P.badge("Injury news against", "warn")
    if r.get("depth_against") == "true":
        out += P.badge("Depth chart against", "warn")
    if r.get("inj_self") == "fetch failed" or r.get("depth_note") == "fetch failed":
        out += P.badge("Flag fetch failed", "warn")
    return out


def best_quotes(b: dict | None) -> list:
    return D.venue_quotes(b) if b else []


def s1_details(c: Ctx, rid: str, r: dict, source: str) -> str:
    st = c.started(r["start_time"])
    b = r.get("_best") or {}
    q = best_quotes(b)
    body = P.legend_probs(r["be"], r["p_mkt"], r["p_model"]) + P.edge(r["be"], r["p_mkt"], r["p_model"]) + P.edge_axis()
    news = "; ".join(x for x in (f"{r['player']}: {r['inj_self']}" if r.get("inj_self") and r["inj_self"] != "fetch failed" else "",
                                 r.get("inj_teammates") or "", r.get("depth_note") or "") if x)
    if news:
        body += f'<p class="alert">{esc(news)}</p>'
    if r.get("_why"):
        body += "<h3>Why the rule picked it</h3><ul class=\"why\">" + "".join(f"<li>{esc(x)}</li>" for x in r["_why"]) + "</ul>"
    body += c.recent(r)
    if q:
        size = f', ${float(b["best_size"]):,.0f} available' if num(b.get("best_size")) is not None else ""
        body += (f'<h3>Price at every venue</h3>{P.ladder(q, str(b.get("best_venue") or "").replace(" (ParlayAPI)", ""))}'
                 f'<p class="cap">Best at this line: {esc(b.get("best_venue") or "none")} {P.odds(num(b.get("best_odds")))}{esc(size)}. Record only: S1 is graded at the DraftKings price.</p>')
        if b.get("check"):
            body += '<p class="alert">Check this quote: it beats DraftKings by over 10 cents, which is usually a stale or stray price.</p>'
    extra = [strip_tags(x) for x in (D.yv_price(r), D.px_line(b.get("prophetx"), num(b.get("best_cost"))), D.second_source(r)) if x]
    cov = D.coverage_for_pick(r)
    if extra or cov:
        body += "<h3>More on this pick</h3><ul class=\"why\">" + "".join(f"<li>{x}</li>" for x in extra + ([esc(cov)] if cov else [])) + "</ul>"
    body += f'<p class="cap">Selected by rule S1: the disagree, projection, simulator and price signals all point the same way. {link("docs/s1_live_rules.md", "Rules")}.</p>'
    res = P.result(r["result"], st, r.get("an_game_id") in c.final)
    act = f' · finished with {float(r["actual"]):g}' if num(r.get("actual")) is not None else ""
    return P.details(rid, f'{esc(r["away"])} at {esc(r["home"])} · {when(r["start_time"])} ET', r["player"],
                     f'{bet(r["side"], r["line"], r["market"])} at <b>{P.odds(r["odds"])}</b> {P.venue("DraftKings")} {res}{act}', body)


def strip_tags(h: str) -> str:
    """Old one-line notes as plain text: the page keeps their words and drops their markup."""
    return " ".join(re.sub(r"<[^>]+>", " ", h).split())


def needs(p: tuple[float, float, float], model: str = "Model") -> str:
    """The three chances behind a side, in words."""
    be, mk, md = p
    return f'<span class="ed"><span>Price needs <b>{share(be)}</b></span><span class="{"up" if md > be else ""}">{model} <b>{share(md)}</b></span><span class="{"up" if mk > be else ""}">Market <b>{share(mk)}</b></span></span>'


def turf_row(rid: str, team: str, name: str, bt: str, price: str, ven: str, field: str, foot: str, flags: str = "", data: str = "") -> str:
    """One open side: who, what and at what price, then the strip of turf, then the chances behind it. The whole row opens the details."""
    return (f'<li><button type="button" class="row pk" data-open="{esc(rid)}" {data}><span class="wo">{F.tile(team)}<span><b>{esc(name)}</b><span class="bt">{bt}</span></span></span>'
            f'<span class="pr"><b>{price}</b>{ven}</span>{field}<span class="ft2">{foot}{flags}</span></button></li>')


def graded_rows(c: Ctx, rows: list[dict], tag: str, clim: dict) -> str:
    """One finished side: the stat climbing toward its line through the game, and how it ended."""
    out = ""
    for r in rows:
        rid = f'{tag}-w{r["week"]}-{r["player_id"]}-{r["market"]}'
        d = clim.get(rid)
        act = num(r.get("actual"))
        ln = float(r["line"])
        against = r.get("inj_against") == "true" or r.get("depth_against") == "true"
        chart = F.climb(d["d"], ln, r["side"], d["end"]) if d else f'<p class="cap">{"Did not play, so the bet is void." if act is None else "No play-by-play chart: he had none in this stat." if act == 0 else "No play-by-play chart: the plays do not add up to the official total."}</p>'
        by = f'{abs(act - ln):g} {"under" if act < ln else "over"}' if act is not None else ""
        rep = f' data-rp="{F.dumps({**d["d"], "l": ln, "s": r["side"], "e": d["end"], "r": r["result"], "n": int(not r["market"].endswith("yds"))})}"' if d else ""
        out += (f'<li><button type="button" class="row gd {esc(r["result"])}" data-open="{esc(rid)}" data-res="{esc(r["result"])}" data-news="{1 if against else 0}"{rep}><span class="wo">{F.tile(c.team(r))}<span><b>{esc(r["player"])}</b>'
                f'<span class="bt">{bet(r["side"], r["line"], r["market"])}</span></span></span><span class="pr"><b class="fin">{f"{act:g}".replace("-", "−") if act is not None else "–"}</b><span class="out">{P.result(r["result"], True)}</span></span>{chart}'
                f'<span class="ft2"><span class="ed"><span class="by">{by}</span><span>{esc(r["away"])} at {esc(r["home"])}</span><span>{P.odds(r["odds"])} DraftKings</span></span>{s1_flags(r)}</span></button></li>')
        c.templates.append(s1_details(c, rid, r, tag))
        c.search.append({"t": f'{r["player"]}', "s": f'{r["side"]} {r["line"]:g} {LOWER.get(r["market"], r["market"])}, week {r["week"]}, S1', "k": f'{r.get("team") or ""} {r["away"]} {r["home"]}', "h": f"#props/pick-{rid}"})
    return out


def s1_rows(c: Ctx, rows: list[dict], tag: str) -> str:
    out = ""
    for r in rows:
        rid = f'{tag}-w{r["week"]}-{r["player_id"]}-{r["market"]}'
        st = c.started(r["start_time"])
        act = f'<small>{float(r["actual"]):g}</small>' if num(r.get("actual")) is not None else ""
        against = r.get("inj_against") == "true" or r.get("depth_against") == "true"
        res = f'<span class="rsx">{P.result(r["result"], st, r.get("an_game_id") in c.final)}{act}</span>' if st or r["result"] in P.GLYPH else ""
        out += turf_row(rid, c.team(r), r["player"], bet(r["side"], r["line"], r["market"]), P.odds(r["odds"]), P.venue("DraftKings"), F.strip(c.last5(r["player_id"], r["market"], r["week"]), float(r["line"]), r["side"]),
                        needs((r["be"], r["p_mkt"], r["p_model"])) + res, s1_flags(r), f'data-res="{esc(r["result"])}" data-news="{1 if against else 0}"')
        c.templates.append(s1_details(c, rid, r, tag))
        c.search.append({"t": f'{r["player"]}', "s": f'{r["side"]} {r["line"]:g} {LOWER.get(r["market"], r["market"])}, week {r["week"]}, S1', "k": f'{r.get("team") or ""} {r["away"]} {r["home"]}', "h": f"#props/pick-{rid}"})
    return out


AXIS = '<div class="g axg"><span class="l"></span><span class="t">' + P.edge_axis() + "</span></div>"


def by_game(rows: list[dict], render, c: Ctx) -> str:
    """Rows grouped under their game, in kickoff order."""
    games: dict[tuple, list[dict]] = {}
    for r in rows:
        games.setdefault((r["start_time"], r["away"], r["home"]), []).append(r)
    out = ""
    for (t, a, h), g in sorted(games.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        out += (f'<section class="gm" data-g="{esc(a)}{esc(h)}" data-n="{esc(a)} at {esc(h)}"><h3>{F.tile(a, "s")}<b>{esc(a)}</b><em>at</em>{F.tile(h, "s")}<b>{esc(h)}</b><span>{when(t)}</span>{ring(t, c)}</h3><ul class="rows">{render(g)}</ul></section>')
    return out


def ring(ts: str, c: Ctx) -> str:
    """Countdown to kickoff. The script fills it over the last 72 hours; without a script the kickoff time stands alone."""
    if c.started(ts):
        return '<em class="ko done">Kicked off</em>'
    return f'<em class="ko" data-ko="{iso(ts)}"></em>'


def season_charts(rec: pl.DataFrame) -> str:
    g = rec.filter(pl.col("result").is_in(["W", "L"])).sort("start_time", "player")
    if not g.height:
        return P.empty("Nothing is graded yet.")
    s, pts = 0.0, []
    for r in g.iter_rows(named=True):
        s += r["units"]
        pts.append([round(s, 3), r["result"], f'{r["player"]} {r["side"]} {r["line"]:g} {LOWER.get(r["market"], r["market"])}', int(r["week"]), round(r["units"], 2)])
    wk = [[int(w), round(float(x["units"].sum()), 3), D.summarize(x)["W"], D.summarize(x)["L"]] for (w,), x in sorted(g.group_by("week"), key=lambda kv: kv[0][0])]
    return (P.chart("steps", pts, f"Units after each of {len(pts)} graded picks, ending at {P.signed(s, 2)}.", "tall")
            + P.chart("weeks", wk, "Units by week: " + ", ".join(f"week {w} {P.signed(u, 2)}" for w, u, *_ in wk) + "."))


def group_table(groups: list[tuple[str, pl.DataFrame]], first: str) -> str:
    rows, cls = [], []
    for name, x in groups:
        s = D.summarize(x)
        thin = s["n"] < D.PASS_N
        rows.append([esc(name) + (P.badge("n<30", "thin", "Too few graded bets to read") if thin else ""), P.record(s["W"], s["L"], s["P"]) + (f' <small>{s["pending"]} open</small>' if s["pending"] else ""),
                     P.winbar(s["win"], s["be"]), P.signed(s["units"], 2) + '<span class="u"> units</span>' if s["n"] else "–", pct(s["roi"])])
        cls.append("dim" if thin else "")
    return P.table([first, "Record", "Won, against break-even", "Units", "ROI"], rows, 1, "grp", cls)


def props(c: Ctx) -> str:
    d = c.d
    rec = D.with_probs(d["rec"])
    tot, ci = D.summarize(rec), D.week_ci(rec) if rec.height else None
    wks = rec.filter(pl.col("result").is_in(["W", "L"]))["week"].n_unique() if rec.height else 0
    pa = D.prep(d["pa_rec"]) if d["pa_rec"].height else d["pa_rec"]
    pt = D.summarize(pa) if pa.height else None
    ref = D.REF
    out = P.head("Player props", "Rule S1 bets a prop when four signals agree. Graded at DraftKings' price.", [UNVAL, P.badge("Frozen rules")])
    rows = []
    for (w,), x in rec.group_by("week"):
        rows += D.with_yv(D.with_best(D.with_why(x.sort("start_time", "player").to_dicts(), c.live, "an", c.stats), d.get("best")), d.get("s1_yv"))
    rows.sort(key=lambda r: (r["start_time"], r["player"]))
    rid_ = lambda r: f's1-w{r["week"]}-{r["player_id"]}-{r["market"]}'
    done = [r for r in rows if r["result"] in P.GLYPH]
    lo, hi = ci or (None, None)
    luck = "That range still includes break-even, so luck is not ruled out." if lo is not None and lo <= 0 <= hi else ""
    out += (f'<div class="board1"><p class="huge">{P.record(tot["W"], tot["L"], tot["P"])}</p><div class="b1n"><p><b>{pct(tot["roi"])}</b> per $1 staked this season{f", 95% range {P.span_text(lo, hi)}" if lo is not None else ""}. {luck}</p>'
            f'<p class="cap">Won {share(tot["win"])}, needed {share(tot["be"])}. {P.signed(tot["units"], 2)} units on {tot["n"]} graded picks, 1 unit each. The range resamples whole weeks.</p></div></div>')
    if done:
        out += P.section("Every pick this season", F.wall_of([{"week": r["week"], "team": c.team(r), "player": r["player"], "bet": f'{r["side"]} {r["line"]:g} {LOWER.get(r["market"], r["market"])}', "result": r["result"], "rid": rid_(r)} for r in done if r["result"] in ("W", "L")]),
                         "<p>A lit tile won and a dark one lost. Tap one for the pick.</p>", sid="wall")
    cur = [r for r in rows if r["week"] == c.week and r["result"] not in P.GLYPH]
    body = (by_game(cur, lambda g: s1_rows(c, g, "s1"), c) if cur else P.empty(f"No open pick for week {c.week}. The rule runs when someone starts it by hand."))
    runs = d["runs"]
    if runs.height:
        gs = runs.filter(pl.col("week") == str(c.week)).sort("run_utc", descending=True).unique("an_game_id", keep="first").sort("start_time").to_dicts()
        have = {(r["away"], r["home"]) for r in rows if r["week"] == c.week}
        quiet = [g for g in gs if (g["away"], g["home"]) not in have]
        if quiet:
            body += ('<div class="quiet"><p>No prop met all four signals in ' + ", ".join(f'{esc(g["away"])} at {esc(g["home"])}' for g in quiet) + ".</p></div>")
    out += P.section(f"Week {c.week}: {len(cur)} open" if c.week else "Open picks", body,
                     "<p>The yellow line is the number to beat. The lit side wins the bet, and each ball is where one of his last five games ended. That is context, not an input to the rule.</p>"
                     "<p>Until kickoff a pick can change with the next run. Backtests found the model's extreme probabilities land near 50%, so long gaps are weaker than they look.</p>", sid="props-week")
    weeks = sorted({r["week"] for r in done}, reverse=True)
    if weeks:
        pbp, body = d.get("pbp"), ""
        body += '<div class="ctl"><label class="sel">Week <select data-week>' + "".join(f'<option value="{w}">{w}</option>' for w in weeks) + "</select></label>"
        body += (P.seg("res", [("all", "All"), ("W", "Won"), ("L", "Lost")], "Result") + P.seg("news", [("all", "Any news"), ("1", "News against"), ("0", "None against")], "Injury and depth news") + "</div>")
        for w in weeks:
            mine = [r for r in done if r["week"] == w]
            clim = {}
            for r in mine:
                cd = F.climb_data(pbp, r)
                if cd:
                    clim[rid_(r)] = {"d": cd, "end": 3600}
            ck = F.clocks(pbp, {x["d"]["g"] for x in clim.values()}) if clim else {}
            for x in clim.values():
                x["end"] = max(3600, ck[x["d"]["g"]][-1][1] if x["d"]["g"] in ck else 3600, x["d"]["q"][-1][1])
            s = D.summarize(rec.filter(pl.col("week") == w))
            rp = (f'<div class="rp" data-replay="{F.dumps(ck)}"><button type="button" class="btn go" data-play>Replay the week</button><input type="range" min="0" max="1000" value="1000" aria-label="Time in the week"><p class="rpt" aria-live="off"><b></b><span></span></p></div>' if ck else "")
            body += (f'<div class="wk" data-w="{w}"{"" if w == weeks[0] else " hidden"}>{rp}<p class="wkh"><b>{P.record(s["W"], s["L"], s["P"])}</b>, {P.signed(s["units"], 2)} units</p>'
                     f'<ul class="rows grs">{graded_rows(c, mine, "s1", clim)}</ul></div>')
        out += P.section("How they played out", body, "<p>Each chart follows the stat through the game, play by play, from nflverse. The yellow line is the prop&rsquo;s line and the lit side wins.</p>", sid="played")
    ref = D.REF
    out += P.section("What this record can and cannot say", '<div class="say">' + P.meter("Graded bets", tot["n"], D.PASS_N) + P.meter("Weeks with a result", wks, D.PASS_WEEKS)
                     + f'<p class="cap">Season test: at least {D.PASS_N} bets in at least {D.PASS_WEEKS} weeks, and a range entirely above break-even. This page does not decide that.</p>'
                     + f'<p class="cap">2025, same rule: {P.record(ref["w"], ref["l"])}, {pct(ref["roi"])}, range {pct(ref["lo"], 0)} to {pct(ref["hi"], 0)}.</p></div>')
    open_ = [r for r in rows if r["result"] == "pending" and not c.started(r["start_time"])]
    for r in open_:
        c.board.append({"src": "S1", "rid": f'props/pick-s1-w{r["week"]}-{r["player_id"]}-{r["market"]}', "open": f's1-w{r["week"]}-{r["player_id"]}-{r["market"]}', "key": (r["player_id"], r["market"], r["side"], float(r["line"])),
                        "start": r["start_time"], "away": r["away"], "home": r["home"], "name": r["player"], "team": c.team(r), "bet": bet(r["side"], r["line"], r["market"]),
                        "price": P.odds(r["odds"]), "ven": "DraftKings", "p": (r["be"], r["p_mkt"], r["p_model"]), "track": F.strip(c.last5(r["player_id"], r["market"], r["week"]), float(r["line"]), r["side"]), "flags": s1_flags(r)})
    c.records["props"] = {"rec": P.record(tot["W"], tot["L"], tot["P"]), "open": len(open_)}
    if pa.height:
        wk = int(pa["week"].max())
        off = {(r["player_id"], r["market"], r["side"], r["week"]) for r in rows}
        pr = D.with_why(pa.filter(pl.col("week") == wk).sort("start_time", "player").to_dicts(), c.live, "parlay", c.stats)
        same = sum((r["player_id"], r["market"], r["side"], r["week"]) in off for r in pr)
        out += P.section("S1 on ParlayAPI lines", f'<p class="lead">{len(pr)} picks in week {wk}. {same} are also official S1 picks.</p>'
                         + P.more(f"Show the {len(pr)} picks", by_game(pr, lambda g: s1_rows(c, g, "s1pa"), c)),
                         f"<p>Same rule, scored on ParlayAPI's DraftKings and FanDuel lines since week 5. The books-disagree vote compares those two books only.</p><p>{P.record(pt['W'], pt['L'], pt['P'])}, {P.signed(pt['units'], 2)} units. Kept apart and never pooled with official S1.</p>",
                         "sepr", "parlay")
    out += P.section("Season so far", season_charts(rec), "<p>Each step is one graded pick, in kickoff order, at the DraftKings price recorded with it.</p>")
    if rec.height:
        g = lambda k, f: [(f(m), x) for (m,), x in sorted(rec.group_by(k), key=lambda kv: kv[0][0])]
        fl = [("Injury news against", rec.filter(pl.col("inj_against") == "true")), ("Depth chart against", rec.filter(pl.col("depth_against") == "true")),
              ("No news against", rec.filter(pl.col("inj_against") != "true", pl.col("depth_against") != "true")), ("Not recorded (before Oct 3)", rec.filter(pl.col("inj_against").is_null()))]
        out += P.section("Record by group", group_table(g("market", lambda m: MARKET.get(m, m)), "Prop") + group_table([x for x in fl if x[1].height], "News flag")
                         + group_table(g("side", lambda s: s.capitalize()), "Side") + group_table(g("week", lambda w: f"Week {w}"), "Week"),
                         "<p>The tick on each bar is break-even for the prices taken. Pushes and voids take no units.</p><p>News flags are descriptive. S1 still records flagged picks; dropping them would be a new rule that needs its own test.</p>")
    return out + P.appendix(s1_appendix(c))


def s1_appendix(c: Ctx) -> str:
    d, out = c.d, ""
    ch = D.changes(d["picks"], d["runs"], c.week, c.now)
    if ch:
        kept = sum(x["kept"] for x in ch)
        out += (f"<h3>Pick stability, week {c.week}</h3><p class=\"cap\">{len(ch)} different picks appeared; {kept} are in the deciding run and {len(ch) - kept} dropped out as lines, prices or injury news moved.</p>"
                + P.table(["Player", "Bet", "Game", "Price", "Runs", "Deciding run"],
                          [[esc(x["player"]), f'{esc(x["side"])} {x["line_last"]:g} {esc(LOWER.get(x["market"], x["market"]))}', esc(x["game"].replace("@", " at ")),
                            P.odds(x["odds_first"]) + ("" if x["odds_first"] == x["odds_last"] else f' to {P.odds(x["odds_last"])}'), f'{x["n_seen"]} of {x["n_runs"]}', "kept" if x["kept"] else "dropped"] for x in ch], 3))
    rl = D.run_log(d["picks"], d["runs"], c.live)
    if rl:
        ok = lambda r, k: "n/a" if not r["flags_era"] else "saved" if r[k] else "missing"
        out += "<h3>Run log</h3>" + P.table(["Run (ET)", "Games", "Props", "Picks", "Before kickoff", "Injuries", "Depth"],
                                             [[when(r["run"]), str(r["games"]), f'{r["props"]:,}', str(r["picks"]), "–" if r["lead"] is None else f'{r["lead"] / 60:.1f} h' if r["lead"] >= 90 else f'{r["lead"]:.0f} min',
                                               ok(r, "inj"), ok(r, "depth")] for r in rl[:12]])
        out += '<p class="cap">A late run has fewer games left to score. The injury and depth responses are saved with every run.</p>'
    for h in (D.parlay_card(d.get("pcmp", pl.DataFrame())), D.best_price_card(d.get("best")), D.openmarkets_card(d.get("ocmp", pl.DataFrame())), D.polymarket_card(d.get("polymarket"))):
        out += recast(h)
    return (out + "<h3>Rules</h3><ul class=\"why\">"
            f"<li>DraftKings props where the disagree, projection, simulator and price signals all point the same way. Locked before the season. {link('docs/s1_live_rules.md', 'Tracker rules')}, {link('docs/simulator_confirm.md', 'season test')}.</li>"
            "<li>The official pick for a game is the last run before kickoff. Runs are started by hand, so a game with no run before kickoff has no official pick, and a missed week is not filled in later. Nothing is edited after kickoff. A player who does not play is void.</li>"
            "<li>Results come from nflverse player stats and snap counts, which can lag a game by hours. Injury news is ESPN at the time of each run, saved in data/live/injuries.</li>"
            f"<li>Weekly recaps, on why each pick landed where it did: {link('docs/recaps/', 'docs/recaps')}.</li></ul>")


def recast(h: str) -> str:
    """An old card (heading, table, note) in the new ledger style: same words and numbers, new markup."""
    if not h:
        return ""
    h = re.sub(r'<div class="card">|</div>\s*$', "", h)
    h = re.sub(r"<(/?)h2>", r"<\1h3>", h).replace('<div class="tablewrap">', '<div class="tw" tabindex="0" role="region" aria-label="Table, scrolls sideways">')
    return re.sub(r'<p class="note"[^>]*>', '<p class="cap">', h)


# ------------------------------------------------------------------------------------------------ spreads

ATS_MARK = {"Bet Now": "l1", "Wait": "l2", "Monitor": "l3", "No Value": "l4", D.YV_NO_LINE: "l5"}


def lab(t: str) -> str:
    return f'<span class="lab {ATS_MARK.get(t, "l4")}"><i></i>{esc(t)}</span>'


def ats(c: Ctx) -> str:
    d = c.d
    runs, rec, yv = d["ats_runs"], d["ats_rec"], d.get("ats_yv")
    out = P.head("Spreads", "For each game our rating picks a side, then finds the best number for it. The gap is how many points better that number is than our own line.", [UNVAL, P.badge("Record only")])
    if not runs.height:
        return out + P.empty("No runs yet. An S1 run, started by hand, records the week's games.")
    g = rec.filter(pl.col("result_ats").is_in(["W", "L", "P"])) if rec.height else rec
    by = []
    for lb in ("Bet Now", "Wait", "Monitor", "No Value"):
        x = g.filter(pl.col("label") == lb)
        w, l, p = (int((x["result_ats"] == k).sum()) for k in ("W", "L", "P"))
        clv = x["clv"].cast(pl.Float64).drop_nulls()
        u = float(x["units"].cast(pl.Float64).sum())
        by.append({"lab": lb, "w": w, "l": l, "p": p, "n": w + l, "u": u, "clv": float(clv.mean()) if clv.len() else None})
    bn = by[0]
    cl_ = Pt.cell([{"game": r["game_id"], "result": r["result_ats"], "profit": float(r["units"]), "stake": 1.0} for r in g.filter(pl.col("label") == "Bet Now", pl.col("result_ats") != "P").iter_rows(named=True)]) if g.height else Pt.cell([])
    wk = int(runs["week"].cast(pl.Int64).max())
    bnw = g.filter(pl.col("label") == "Bet Now")["week"].n_unique()
    out += P.evidence(P.record(bn["w"], bn["l"], bn["p"]), "Bet Now games, 2026 season",
                      [("Units", P.signed(bn["u"], 2), "1 unit each, at the recorded number and price"), ("Beat the close by", P.signed(bn["clv"], 2) + " pts" if bn["clv"] is not None else "–", "mean, against nflverse's closing spread"),
                       ("Backtest", "No edge", "the rating does not beat closing spreads, 2022 to 2025")], (cl_["roi"], cl_["lo"], cl_["hi"], "Range resamples games."),
                      foot=P.meter("Bet Now games graded", bn["n"] + bn["p"], 30) + P.meter("Weeks", bnw, 10) + '<p class="cap">The season-end test uses Bet Now games only.</p>')
    cur = runs.filter(pl.col("week").cast(pl.Int64) == wk)
    latest = cur.sort("run_utc", descending=True).unique("game_id", keep="first").sort(["start_time", "game_id"]).to_dicts()
    yvi: dict = {}
    if yv is not None and yv.height:
        for y in yv.sort("run_utc").iter_rows(named=True):
            yvi.setdefault(y["game_id"], {})[y["run_utc"]] = y
    latest = [D.yv_view(r, (yvi.get(r["game_id"]) or {}).get(r["run_utc"]) or (list(yvi[r["game_id"]].values())[-1] if r["game_id"] in yvi else None)) for r in latest]
    graded = {r["game_id"]: r for r in rec.to_dicts()} if rec.height else {}
    latest.sort(key=lambda r: (c.started(r["start_time"]), D.LABEL_ORDER.get(r["label"], 9), -(num(r.get("gap")) or 0)))
    for r in latest:
        h = r["side_is_home"] in (True, "true")
        r["_h"], r["_fair"], r["_best"], r["_cons"], r["_exch"] = h, D.side_view(r["fair"], h), None if r.get("_yv") == "none" else D.side_view(r["best_line"], h), D.side_view(r.get("consensus"), h), D.side_view(r.get("exchange"), h)
    rows = "".join(ats_row(c, r, graded.get(r["game_id"])) for r in latest)
    counts = {lb: sum(r["label"] == lb and not c.started(r["start_time"]) for r in latest) for lb in D.LABEL_ORDER}
    legend = '<ul class="labs">' + "".join(f'<li>{lab(k)}<b>{counts[k]}</b><span>{esc(D.LABEL_MEANS[k])}</span></li>' for k in D.LABEL_ORDER if counts[k] or k != D.YV_NO_LINE) + "</ul>"
    key_ = ('<p class="key"><span><i class="k0"></i>The line: our own number for the game</span><span><i class="k2"></i>Best number you can get, points better than ours</span>'
            '<span><i class="k1"></i>Market consensus</span><span><i class="kn">3</i>Where the margin 3 or 7 falls</span></p>')
    ax = '<div class="g axg"><span class="l"></span><span class="t">' + P.axis(GAP, lambda v: P.signed(v, 0), "Worse than our number", "Better than our number") + "</span></div>"
    out += P.section(f"Week {wk}", key_ + f'<ul class="rows">{rows}</ul>{ax}',
                     f'<p>Every number is from the side our rating backs: −3 means it gives three points.</p><p>Labels use the best number at your venues ({esc(D.YV_VENUES)}). Tap a game for the official five-book number.</p>'
                     f'<p>Latest run {when(cur["run_utc"].max())} ET.</p>', sid="games")
    out += P.section("What the labels mean", legend, "<p>Labels follow rules written before the season. They are tracker records, not recommendations.</p>")
    out += P.section("Record by label", P.table(["Label", "Record", "Units", "Beat the close by"], [[lab(b["lab"]) + (P.badge("n<30", "thin") if b["n"] < 30 else ""), P.record(b["w"], b["l"], b["p"]), P.signed(b["u"], 2), P.signed(b["clv"], 2) + " pts" if b["clv"] is not None else "–"] for b in by], 1, "", ["dim" if b["n"] < 30 else "" for b in by]),
                     "<p>At the recorded best number and price, official five-book tracker. No Value games are graded for reference only.</p>")
    c.records["ats"] = {"rec": P.record(bn["w"], bn["l"], bn["p"]), "open": sum(1 for r in latest if not c.started(r["start_time"]) and r["label"] in ("Bet Now", "Wait", "Monitor"))}
    return out + P.appendix(f'<ul class="why"><li>Expected closing-line value is the part of the gap the line has moved toward the rating by kickoff in the past: 0.235 times the gap. The rating does not beat closing spreads (2022 to 2025 backtest); its case is closing-line value from opening lines (2008 to 2024).</li>'
                            f'<li>Your-venues labels apply the same rules at the best number at {esc(D.YV_VENUES)}, at −120 or cheaper with $10 behind it.</li><li>Rules: {link("docs/ats_live_rules.md", "live rules")}, {link("docs/your_venues_rules.md", "your venues")}, {link("docs/ats_declaration.md", "declaration")}.</li></ul>')


GAP = 6.0            # right edge of the spread track: six points better than our number


def ats_row(c: Ctx, r: dict, g: dict | None) -> str:
    st, h, fair, best, cons = c.started(r["start_time"]), r["_h"], r["_fair"], r["_best"], r["_cons"]
    rid = f'ats-{r["game_id"]}'
    od = num(r.get("best_odds"))
    res = (g or {}).get("result_ats")
    state = P.result(res if res in ("W", "L", "P") else None, True) if st else ""
    gap = num(r.get("gap"))
    marks = "".join(f'<i class="kn" style="left:{P.at(k - fair, GAP):.2f}%">{abs(k)}</i>' for k in (-7, -3, 3, 7) if -GAP * 2 / 3 < k - fair < GAP and abs(k - fair) > 0.35)
    if best is not None:
        x = P.at(best - fair, GAP)
        up = best >= fair
        z = P.at((cons if cons is not None else best) - fair, GAP)
        z = max(x, z) if up else min(x, z)
        marks += (f'<i class="bar" style="left:{min(P.LINE, x):.2f}%;width:{abs(x - P.LINE):.2f}%"></i>'
                  + P.tag(z, up, P.signed(best - fair, 1)))
    if cons is not None:
        marks += f'<i class="mk" style="left:{P.at(cons - fair, GAP):.2f}%"></i>'
    track = (f'<span class="tr {"up" if best is not None and best >= fair else "dn"}" role="img" aria-label="Our number {esc(D.fmt_line(round(fair, 1)))}, market {esc(D.fmt_line(cons))}, best {esc(D.fmt_line(best))}">{marks}</span>')
    where = f'{"vs" if h else "at"} {r["away"] if h else r["home"]}'
    title = f'{r["side"]} {D.fmt_line(best) if best is not None else ""}'.strip()
    price, ven = (P.odds(od), P.venue(r.get("best_book"))) if best is not None else ("–", "")
    row = P.row(rid, title, where, f'{lab(r["label"])} <small>{short(r["start_time"])}</small>', price, ven, track, state or ring(r["start_time"], c),
                P.badge("QB news", "warn") if r.get("qb_note") else "", f'data-lab="{esc(r["label"])}"')
    kc = D.keys_crossed(best, fair) if best is not None and r.get("key") in (True, "true") else []
    body = f'<p class="lead">{esc(D.label_reason(r, best, fair)) if best is not None else "None of your venues quotes this side at −120 or cheaper with $10 behind it."}</p>'
    clv = num(r.get("exp_clv"))
    body += P.dl([("Our line", esc(D.fmt_line(round(fair, 1)))), ("Market consensus", esc(D.fmt_line(cons))), ("Exchanges", esc(D.fmt_line(r["_exch"]))), ("Gap", f"{gap:.1f} pts" if gap is not None and best is not None else "–"),
                  ("Key number crossed", ", ".join(str(abs(k)) for k in kc) or "none"), ("Expected move by kickoff", f"{P.signed(clv, 2)} pts" if clv is not None else "–")]
                 + ([("Beat the close by", P.signed(num(g["clv"]), 1) + " pts")] if g and num(g.get("clv")) is not None and res in ("W", "L", "P") else []))
    if r.get("qb_note"):
        body += f'<p class="alert">Quarterback news: {esc(r["qb_note"])}</p>'
    if r.get("_yv") == "priced":
        try:
            vs_ = json.loads(r["_venues"])
        except ValueError:
            vs_ = {}
        body += "<h3>At your venues</h3>" + P.table(["Venue", "Number", "Price", "Available"], [[esc(n), esc(D.fmt_line(D.side_view(hl, h))), P.american(float(co)), f"${float(sz):,.0f}" if num(sz) is not None else "–"] for n, (hl, co, sz) in vs_.items()])
    o = r.get("_official") or r
    bk = [(n, D.side_view(o.get(k), h)) for k, n in D.BOOK_COLS]
    body += "<h3>Official tracker, five books</h3>" + P.table(["Book", "Number"], [[esc(n) + (" (best)" if n == o.get("best_book") else ""), esc(D.fmt_line(v))] for n, v in bk if v is not None])
    body += f'<p class="cap">Official: {esc(o["side"])} {esc(D.fmt_line(D.side_view(o["best_line"], h)))} at {P.odds(num(o.get("best_odds")))}, {esc(o.get("best_book") or "")}, labeled {esc(o["label"])}. The season record is graded on this number.</p>'
    c.templates.append(P.details(rid, f'{esc(r["away"])} at {esc(r["home"])} · {when(r["start_time"])} ET', title, f'{lab(r["label"])} {P.odds(od) if best is not None else ""} {P.venue(r.get("best_book")) if best is not None else ""}', body))
    c.search.append({"t": f'{r["away"]} at {r["home"]}', "s": f'{title}, {r["label"]}, spread', "h": f"#ats/pick-{rid}"})
    if not st and r["label"] in ("Bet Now", "Wait", "Monitor") and best is not None:
        c.board.append({"src": "ATS", "rid": f"ats/pick-{rid}", "open": rid, "key": (r["game_id"], "spread"), "start": r["start_time"], "away": r["away"], "home": r["home"], "name": title, "team": "", "bet": "spread, " + lab(r["label"]),
                        "price": P.odds(od), "ven": r.get("best_book"), "track": f'<span class="fs tk">{re.sub(r"</em>", " pts</em>", track)}</span>', "flags": P.badge("QB news", "warn") if r.get("qb_note") else ""})
    return row


# ------------------------------------------------------------------------------------------------ props mix

def mix_rows(c: Ctx) -> list[dict]:
    """This week's mix picks with their venues, Pinnacle and closing-line columns and the prices at page build, as the old page joined them."""
    d = c.d
    cur, mb = D.mix_current(d["mix_props"], d["mix_runs"], d["mix_rec"], d.get("mix_best")), d.get("mix_best")
    if not cur.height:
        return []
    if mb is not None and mb.height:
        keys = ["run_utc", "an_game_id", "player_id", "market", "side"]
        cur = cur.join(mb.select(*keys, *["venues"], *[k for k in ("venues_opp", "prophetx") if k in mb.columns]).unique(keys, keep="last"), on=keys, how="left")
    try:
        cur = D.with_pinnacle(cur, d.get("pinn_runs"), d.get("mix_clv"))
    except Exception as e:  # noqa: BLE001 - display only
        print(f"Pinnacle/CLV display skipped: {type(e).__name__}: {e}")
    nw = d.get("mix_now")
    if nw is not None and nw.height:
        keys = ["an_game_id", "player_id", "market", "side"]
        ln = nw.select(*keys, pl.col("run_utc").alias("live_at"), pl.col("best_venue").alias("live_best_venue"), pl.col("best_cost").alias("live_best_cost"),
                       pl.col("best_size").alias("live_best_size"), pl.col("venues").alias("live_venues"), pl.col("venues_opp").alias("live_venues_opp"))
        cur = cur.join(ln.unique(keys, keep="last"), on=keys, how="left")
    out = []
    for r in cur.to_dicts():
        bk, bo = D.mix_book(r)
        r["_book"], r["_odds"] = bk, bo
        r["_cost"] = float(r["best_cost"]) if bk != "DraftKings" and r.get("best_cost") not in (None, "") else D.break_even(bo)
        pm = float(r["p_over_dk"]) if r["side"] == "over" else 1 - float(r["p_over_dk"])
        r["_fair"], r["_src"] = D.market_fair(r, pm)
        r["_p"], r["_dkfair"], r["_dkbe"] = float(r["p_side"]), pm, D.break_even(float(r["odds"]))
        r["_mev"], r["_kev"] = D.model_ev(r["_p"], r["_cost"]), Mev.ev(r["_fair"], r["_cost"])
        r["_nv"] = sum(1 for q in D.venue_quotes(r) if q[3])
        out.append(r)
    return out


def good_to(r: dict) -> str:
    """The worst American price at which the model's and the market's return both stay at or above zero, rounded in the bettor's favour."""
    a = Bp.american(min(r["_p"], r["_fair"]))
    a = math.ceil(a - 1e-9)
    return P.odds(100 if -100 < a < 100 else a)


def mix_details(c: Ctx, rid: str, r: dict) -> str:
    st = c.started(r["start_time"])
    q = D.venue_quotes(r)
    body = P.legend_probs(r["_cost"], r["_fair"], r["_p"]) + P.edge(r["_cost"], r["_fair"], r["_p"]) + P.edge_axis()
    both = r["_mev"] > 0 and r["_kev"] > 0
    body += P.dl([("Model EV", pct(r["_mev"])), ("Market EV", pct(r["_kev"]))] + ([("Both stay positive down to", good_to(r))] if both and not st else [])
                 + [("At DraftKings", f'{P.odds(float(r["odds"]))}, model EV {pct(D.model_ev(r["_p"], r["_dkbe"]))}')])
    body += (f'<p class="cap">Model EV is the mix\'s chance over the price\'s cost, minus 1. Market EV uses the {esc(r["_src"])} instead of our model. Neither is a proven edge: '
             "the mix's 55%+ sides returned −0.3% at DraftKings in 2025.</p>")
    if q:
        body += f'<h3>Price at every venue, saved {when(r["run_utc"])} ET</h3>' + P.ladder(q, r["_book"], r["_fair"], r["_p"])
        px = D.px_line(r.get("prophetx"), r["_cost"])
        body += f'<p class="cap">{esc(strip_tags(px))}</p>' if px else ""
    if r.get("live_at"):
        lq = D.venue_quotes({"venues": r.get("live_venues")})
        body += f'<h3>When this page was built, {when(r["live_at"])} ET</h3>'
        if lq:
            lb = str(r.get("live_best_venue") or lq[0][0]).replace(" (ParlayAPI)", "")
            lc = num(r.get("live_best_cost")) or lq[0][1]
            lf, _ = Mev.live_fair(r.get("live_venues"), r.get("live_venues_opp"), r.get("live_best_venue"))
            lf = lf if lf is not None else r["_dkfair"]
            body += P.ladder(lq, lb, lf) + (f'<p class="cap">Best then: {esc(lb)} {P.american(lc)}, market EV {pct(Mev.ev(lf, lc))}. Novig, Polymarket US and Kalshi were read at build time; '
                                            "DraftKings and FanDuel come from the newest saved ParlayAPI pull. For display only: the pick is graded at its own run's price.</p>")
        else:
            body += '<p class="cap">No venue quoted this line at that time.</p>'
    body += c.recent(r)
    ref = []
    if r.get("pinn_line") not in (None, ""):
        ps = float(r["pinn_over"]) if r["side"] == "over" else 1 - float(r["pinn_over"])
        ref.append((f'Pinnacle, {when(r["pinn_snap"])}', f'{share(ps, 1)} {esc(r["side"])} {float(r["pinn_line"]):g}'))
    for src, name in (("pinnacle", "Pinnacle"), ("dk", "DraftKings"), ("fd", "FanDuel")):
        if num(r.get(f"clv_{src}")) is not None:
            ref.append((f"Closing-line value, {name}", pct(num(r[f"clv_{src}"]))))
        elif num(r.get(f"lm_{src}")) is not None:
            ref.append((f"{name} line move", P.signed(num(r[f"lm_{src}"]), 1) + " pts"))
    if ref:
        body += "<h3>Reference</h3>" + P.dl(ref) + '<p class="cap">Record only, never an input to a pick. Pinnacle takes small prop bets and is not a US venue.</p>'
    body += f'<p class="cap">Recorded because the mix gives this side 55% or more. {link("docs/mix_live_rules.md", "Rules")}.</p>'
    act = f' · finished with {float(r["actual"]):g}' if num(r.get("actual")) is not None else ""
    res = P.result(r["result"], st, r.get("an_game_id") in c.final)
    return P.details(rid, f'{esc(r["away"])} at {esc(r["home"])} · {when(r["start_time"])} ET', r["player"], f'{bet(r["side"], r["line"], r["market"])} at <b>{P.odds(r["_odds"])}</b> {P.venue(r["_book"])} {res}{act}', body)


def mix(c: Ctx) -> str:
    d = c.d
    runs, rec = d["mix_runs"], d["mix_rec"]
    out = P.head("Props mix", "DraftKings' price blended with our game simulator. Every side the mix gives 55% or more is recorded.", [UNVAL, P.badge("Frozen rules")])
    if not runs.height:
        return out + P.empty("No runs yet.")
    m = c.per.get("M", {}).get("all") or Pt.cell([])
    r = rec.with_columns(pl.col("units").cast(pl.Float64), pl.col("odds").cast(pl.Float64)) if rec.height else rec
    tot = D.summarize(r.with_columns(pl.col("odds").map_elements(D.break_even, return_dtype=pl.Float64).alias("be"))) if r.height else D.summarize(pl.DataFrame())
    g = r.filter(pl.col("result").is_in(["W", "L"])) if r.height else r
    ub = float(g["units_best"].cast(pl.Float64).sum()) if g.height and "units_best" in g.columns else None
    try:
        j = Mx.judge(d["mix_props"], runs)
    except Exception:  # noqa: BLE001 - stats feed unavailable
        j = {"n": 0}
    cells = [("Won", share(tot["win"]), f'break-even {share(tot["be"])}'), ("Units at DraftKings", P.signed(tot["units"], 2), "1 unit per pick"),
             ("At the best price", pct(ub / g.height) if ub is not None else "–", f"{P.signed(ub, 2)} units, record only"),
             ("Log loss, mix and DraftKings", f'{j["ll_mix"]:.4f} <small>and</small> {j["ll_dk"]:.4f}' if j.get("n") else "–", f'{j["n"]:,} props from week 10, lower is better' if j.get("n") else "from week 10")]
    out += P.evidence(P.record(tot["W"], tot["L"], tot["P"]), f'2026 season, {tot["pending"]} open', cells, (m["roi"], m["lo"], m["hi"], "Range resamples whole games."),
                      foot='<p class="cap">Judged once after week 18, on weeks 10 to 18 and on log loss. Week 9 is in this record but not in that test. On 2025 the mix beat DraftKings\' own price on log loss, mostly by recalibrating it, and its 55%+ sides returned −0.3%.</p>')
    rows = mix_rows(c)
    wk = int(runs["week"].cast(pl.Int64).max())
    open_ = [x for x in rows if not c.started(x["start_time"]) and x["result"] == "pending"]
    up, mk, both = sum(x["_mev"] > 0 for x in rows), sum(x["_kev"] > 0 for x in rows), sum(x["_mev"] > 0 and x["_kev"] > 0 for x in rows)
    books = sorted({x["_book"] for x in rows}, key=lambda b: (b != "DraftKings", b))
    ctl = ('<div class="ctl" data-list="mixl">' + P.seg("chk", [("all", f"All <i>{len(rows)}</i>"), ("model", f"Model EV above 0 <i>{up}</i>"), ("market", f"Market EV above 0 <i>{mk}</i>"), ("both", f"Both <i>{both}</i>")], "Checks") + '<div class="flt">'
           + '<label class="sel">Game <select data-sel="game"><option value="all">All games</option>' + "".join(f'<option value="{esc(a)}{esc(h)}">{esc(a)} at {esc(h)}</option>' for a, h in dict.fromkeys((x["away"], x["home"]) for x in sorted(rows, key=lambda x: x["start_time"]))) + "</select></label>"
           + '<label class="sel">Best price at <select data-sel="book"><option value="all">Any venue</option>' + "".join(f'<option value="{esc(b)}">{esc(b)}</option>' for b in books) + "</select></label>"
           + '<label class="sel">Edge <select data-sel="min"><option value="-99">Any</option>' + "".join(f'<option value="{k}">{k}+ pts</option>' for k in (0, 1, 2, 3, 4)) + "</select></label>"
           + '<label class="sel">Priced at <select data-sel="at"><option value="best">Best price</option><option value="dk">DraftKings</option></select></label>'
           + '<label class="sel">Venues <select data-sel="nv"><option value="0">Any number</option>' + "".join(f'<option value="{k}">{k} or more</option>' for k in range(2, max([x["_nv"] for x in rows] or [1]) + 1)) + "</select></label>"
           + '<label class="sel">Sort <select data-sort><option value="game">By game</option><option value="edge">Edge at best price</option><option value="dk">Edge at DraftKings</option><option value="mev">Model EV</option><option value="kev">Market EV</option></select></label></div>'
           + P.seg("up", [("all", "All games"), ("1", "Still to come")], "Games") + '</div><p class="cnt" aria-live="polite" data-cnt="mixl"></p>')

    def render(gr: list[dict]) -> str:
        o = ""
        for x in sorted(gr, key=lambda x: -(x["_p"] - x["_cost"])):
            rid = f'mix-w{x["week"]}-{x["player_id"]}-{x["market"]}'
            st = c.started(x["start_time"])
            res = P.result(x["result"], st, x.get("an_game_id") in c.final) if st or x["result"] in P.GLYPH else f'<span class="ev2"><b>{pct(x["_mev"])}</b><small>market {pct(x["_kev"])}</small></span>'
            act = f'<small>{float(x["actual"]):g}</small>' if num(x.get("actual")) is not None else ""
            k = "both" if x["_mev"] > 0 and x["_kev"] > 0 else ""
            o += P.row(rid, x["player"], x.get("team") or "", bet(x["side"], x["line"], x["market"]), P.odds(x["_odds"]), P.venue(x["_book"]), P.edge(x["_cost"], x["_fair"], x["_p"]), res + act, "",
                       f'data-model="{int(x["_mev"] > 0)}" data-market="{int(x["_kev"] > 0)}" data-both="{int(bool(k))}" data-book="{esc(x["_book"])}" data-nv="{x["_nv"]}" data-up="{int(not st)}" '
                       f'data-edge="{(x["_p"] - x["_cost"]) * 100:.2f}" data-dk="{(x["_p"] - x["_dkbe"]) * 100:.2f}" data-mev="{x["_mev"]:.4f}" data-kev="{x["_kev"]:.4f}"')
            c.templates.append(mix_details(c, rid, x))
            c.search.append({"t": x["player"], "s": f'{x["side"]} {x["line"]:g} {LOWER.get(x["market"], x["market"])}, week {x["week"]}, props mix', "k": f'{x.get("team") or ""} {x["away"]} {x["home"]}', "h": f"#mix/pick-{rid}"})
            if not st and x["result"] == "pending":
                c.board.append({"src": "Mix", "rid": f"mix/pick-{rid}", "open": rid, "key": (x["player_id"], x["market"], x["side"], float(x["line"])), "start": x["start_time"], "away": x["away"], "home": x["home"],
                                "name": x["player"], "team": c.team(x), "bet": bet(x["side"], x["line"], x["market"]), "price": P.odds(x["_odds"]), "ven": x["_book"], "p": (x["_cost"], x["_fair"], x["_p"]),
                                "track": F.strip(c.last5(x["player_id"], x["market"], x["week"]), float(x["line"]), x["side"]), "flags": "", "both": k == "both", "to": good_to(x) if k else ""})
        return o
    lst = by_game(rows, render, c) + AXIS if rows else P.empty("No side is at 55% or more this week.")
    mp = [[round(x["_kev"] * 100, 2), round(x["_mev"] * 100, 2), x["player"], f'{x["side"]} {x["line"]:g} {LOWER.get(x["market"], x["market"])}', P.odds(x["_odds"]) + " " + x["_book"], f'mix-w{x["week"]}-{x["player_id"]}-{x["market"]}'] for x in open_]
    if mp:
        out += P.section("Where the model and the market agree", P.chart("map", mp, f"{len(mp)} open picks placed by market EV across and model EV up. {sum(a > 0 and b > 0 for a, b, *_ in mp)} are positive on both.", "map"),
                         "<p>Each dot is an open pick at its best price. The top right corner is the only place where both checks are positive. Tap a dot for the pick.</p>")
    out += P.section(f"Week {wk}, {len(rows)} picks", P.key("Mix") + ctl + f'<div id="mixl" class="list" data-cap="30">{lst}</div>',
                     f'<p>Prices are from the run saved {when(max(x["run_utc"] for x in rows)) if rows else "–"} ET. The number at the right is model EV, with market EV under it.</p><p>Model EV is the model\'s view, not a measured edge: the mix has not beaten DraftKings on return. Market EV is line shopping, not a forecast, and is unvalidated: a pre-registered test on 2025 found too few bets to tell.</p>', sid="mix-week")
    km = c.trend["charts"][2]
    fr = Mev.forward_rows(rec, d.get("mix_best"))
    if fr.height:
        fs = []
        for k, col, nm, sub in (("K", "market_ev", "Rule K", "market EV above 0"), ("Mo", "model_ev", "Rule Mo", "model EV above 0")):
            x = fr.filter(pl.col(col) > 0)
            w, l = int((x["units"] > 0).sum()), int((x["units"] <= 0).sum())
            fs.append([nm, sub, P.record(w, l), P.signed(float(x["units"].sum()), 2), pct(float(x["units"].mean())) if x.height else "–", str(x["week"].n_unique())])
        out += P.section("Does either check pay?", P.table(["Rule", "Keeps picks with", "Record", "Units", "Return", "Weeks"], fs, 2) + P.chart("lines", km, km["title"], "tall"),
                         "<p>Weeks 11 to 18 at the best price. The test was written down in advance and is judged once, after week 18: 30 or more bets, 5 or more weeks, and a range above zero.</p>")
    cl = d.get("mix_clv")
    if cl is not None and cl.height:
        rs = []
        for src, nm in (("pinnacle", "Pinnacle"), ("dk", "DraftKings"), ("fd", "FanDuel")):
            v = cl.filter(pl.col("source") == src)["clv_ev"].cast(pl.Float64, strict=False).drop_nulls()
            if v.len():
                rs.append([nm, f"{v.len():,}", pct(float(v.mean())), share(float((v > 0).mean()))])
        if rs:
            out += P.section("Against the closing line", P.table(["Close from", "Picks", "Mean value", "Above zero"], rs) + P.chart("lines", c.trend["charts"][4], c.trend["charts"][4]["title"]),
                             "<p>What each pick at DraftKings' price would return if that venue's closing price is the truth. Record only. A pick has a close only if someone started the closing-price job before kickoff.</p>")
    vt = Mx.venue_table(d.get("mix_best"))
    if vt.height:
        n = int(vt["quoted"].max())
        out += P.section("Who has the best price?", P.table(["Venue", "Quoted", "Cheapest or tied", "Share", "Cents against DraftKings"],
                                                            [[esc(v["venue"].replace(" (ParlayAPI)", "")), f'{v["quoted"]:,}', f'{v["cheapest"]:,}', P.winbar(v["cheapest"] / n, None), P.signed(v["cents_vs_dk"], 2)] for v in vt.iter_rows(named=True)]),
                         f"<p>{n:,} picks this season, each at its last run before kickoff, fees included. Positive cents means cheaper than DraftKings per $1 of payout.</p><p>An exchange counts only with $10 or more behind its price. ProphetX includes its 2% commission and never enters the recorded best price.</p>")
    c.records["mix"] = {"rec": P.record(tot["W"], tot["L"], tot["P"]), "open": len(open_)}
    return out + P.appendix('<ul class="why"><li>Weights were fit on 2024. ' + link("docs/mix_live_rules.md", "Tracker rules") + ".</li><li>Market EV: the median of the other venues' vig-free chances, leaving out the venue with the best price. It falls back to DraftKings when fewer than two other venues quote both sides. A test on 2025 found too few bets to tell. "
                            + link("docs/market_ev_report.md", "Report") + ".</li><li>Closing-line value: " + link("docs/props_clv_rules.md", "rules") + ".</li></ul>")


# ------------------------------------------------------------------------------------------------ engine

def tr_name(k: str) -> tuple[str, str]:
    """A tracker's short name and a qualifier for the second line."""
    full = Pt.TRACKERS[k][0]
    nm = full.replace(" paper fills at Novig", "").replace(", main lines only", "")
    return nm, "main lines only" if k.endswith("_main") else ""


def frow(k: str, x: dict, name: str = "", sub: str = "", unit: str = "bets", cls: str = "") -> dict:
    return {"name": esc(name or tr_name(k)[0]), "sub": sub or f'{x["n"]:,} {unit[:-1] if x["n"] == 1 else unit}, {P.record(x["W"], x["L"])}', "v": x["roi"], "lo": x["lo"], "hi": x["hi"], "thin": Pt.verdict(x) in ("thin", "none"), "cls": cls}


def engine(c: Ctx) -> str:
    d = c.d
    out = P.head("Engine", "Two frozen forecasting engines take paper positions at Novig when their chance beats the all-in cost by 3 points.", [UNVAL, P.badge("Paper only"), P.badge("Frozen engines")])
    ps = d.get("engine_paper")
    per = c.per
    if ps and any(r["fills"] for r in ps["engines"].values()):
        rows = [frow(k, per[k]["all"], sub=("main lines only, " if k.endswith("_main") else "every line, ") + f'{per[k]["all"]["n"]:,} fills', unit="fills", cls="sub" if k.endswith("_main") else "") for k in ("A", "A_main", "B", "B_main") if k in per]
        figs = [(pct(per[k]["all"]["roi"]), f'{nm}: return after Novig fees on {per[k]["all"]["n"]:,} paper fills') for k, nm in (("A", "Engine A-1.0"), ("B", "Engine B live")) if k in per]
        out += P.section("", P.finding(figs, P.forest(rows, 0.3, "fills"),
                         '<p class="cap">Return on cost, measured from break-even. Ranges resample whole games. Most fills are alternate lines of the same player and stat, so the main-lines rows are the fairer count.</p><p class="cap">' + esc(D.LIVE_NOTE) + "</p>")
                         if rows else P.empty("No fill is graded yet."), sid="fills")
        t = []
        for e, r in ps["engines"].items():
            ci = r.get("roi_interval")
            t.append([esc(D.LIVE_NAMES.get(e, e)), f'{r["fills"]:,}', f'{r["void"]:,}', f'${r["cost"]:,.0f}', ("+" if r["profit"] >= 0 else "−") + f'${abs(r["profit"]):,.0f}', pct(r["roi"]), f"{pct(ci[0])} to {pct(ci[1])}" if ci else "after week 18", f'{r["mean_edge"] * 100:.1f} pts' if r["mean_edge"] is not None else "–"])
        out += P.table(["Engine", "Fills", "Void", "Cost", "Profit", "Return", "Range by week", "Mean edge"], t)
    else:
        out += P.empty("No paper fills yet. They are recorded when the Engine Test M job is started by hand after a sample week.")
    out += preview(c, d.get("engine_preview"), D.LIVE_NAMES, False)
    sh = [frow(k, per[k]["all"], sub=("main lines only, " if k.endswith("_main") else "every line, ") + f'{per[k]["all"]["n"]:,} fills', cls="sub" if k.endswith("_main") else "") for k in ("B12", "B12_main", "T2", "T2_main") if k in per]
    if sh:
        out += P.section("Shadow record", P.forest(sh, 0.3, "fills") + preview(c, d.get("engine_preview_b12t2"), D.SHADOW_NAMES, True), "<p>Engine B-1.2 and T-props-2 (TabPFN on B-1.2's inputs) fill under the same rules, from MIN at NE on Dec 10. They cover fewer weeks than the engines above, so the two sets are not a like-for-like comparison. "
                         + link("docs/engine/paper_rules_b12_t2.md", "Rules") + ".</p>", "sepr", "shadow")
    tm = d.get("engine_interim")
    if tm:
        wk = tm.get("weeks_in", [])
        rows = [{"name": esc(D.ENGINE_NAMES.get(e, e)), "sub": f'log loss {r["log_loss"]:.4f}', "v": -r["diff"][0], "lo": -r["diff"][2] if len(wk) >= 2 else None, "hi": -r["diff"][1] if len(wk) >= 2 else None,
                 "txt": (P.signed(r["diff"][0], 3), f'{P.signed(r["diff"][1], 3)} to {P.signed(r["diff"][2], 3)}')} for e, r in tm["engines"].items()]
        f4 = lambda v, q=3: P.signed(v, 3)
        out += P.section("Test M, engines against DraftKings", P.forest(rows, 0.09, "weeks", f4, lambda v: P.signed(v, 2), "Worse than DraftKings", "Better than DraftKings", "Log loss")
                         + f'<div class="mts">{P.meter("Props", tm["props"], 2000)}{P.meter("Weeks in", len(wk), 8)}</div>'
                         + P.table(["Week", "Props", "DraftKings", "A-1.0", "B-1.1"], [[f"Week {esc(w)}", f'{r["n"]:,}', D._ll(r["dk"]), D._ll(r.get("A")), D._ll(r.get("B"))] for w, r in tm.get("by_week", {}).items()], tight=True)
                         + P.table(["Prop", "Props", "DraftKings", "A-1.0", "B-1.1"], [[esc(MARKET.get(m, m)), f'{r["n"]:,}', D._ll(r["dk"]), D._ll(r.get("A")), D._ll(r.get("B"))] for m, r in tm.get("by_market", {}).items()], tight=True),
                         f"<p>How well each engine's chance of the over fits what happened, against DraftKings' vig-free chance ({D._ll(tm['dk_log_loss'])}). Log loss: lower is better. The figure at the right is the engine\'s minus DraftKings\', so plus means DraftKings was closer; the dot is drawn on the losing side.</p><p>Interim. Pass or fail is decided once, after week 18, on all eight weeks.</p>", sid="testm")
    else:
        out += P.section("Test M", P.empty("No sample week is graded yet."))
    f = d.get("engine_fills")
    if f is not None and f.height:
        w = int(f["week"].cast(pl.Int64).max())
        cur = f.filter(pl.col("week").cast(pl.Int64) == w).with_columns(pl.col("edge").cast(pl.Float64)).sort("edge", descending=True)
        out += P.section(f"Largest edges, week {w}", P.more("Show the first 60 fills", P.table(["Engine", "Player", "Bet", "Chance", "Cost", "Edge", "Result", "Profit"],
                         [[esc(r["engine"]), esc(r["player"]), f'{esc(r["side"])} {float(r["line"]):g} {esc(LOWER.get(r["market"], r["market"]))}', share(num(r["p"]), 1), share(num(r["all_in"]), 1), f'{r["edge"] * 100:.1f} pts', esc(r["result"] or "open"),
                           P.signed(num(r["profit"]), 2)] for r in cur.head(60).to_dicts()], 3)), f"<p>{cur.height:,} fills in the last graded week, largest edge first.</p>")
    c.records["engine"] = {"rec": pct(ps["engines"]["A"]["roi"]) if ps and "A" in ps["engines"] else "–", "open": 0, "tag": "A-1.0 return"}
    return out + P.appendix('<ul class="why"><li>For each Novig contract with a recorded book before kickoff, an engine takes the side whose chance beats its all-in cost at 1,000 contracts by 0.03 or more. Profit is per fill on a $10 payout. A player who did not play is void. '
                            + link("docs/engine/paper_rules.md", "Paper rules") + f", {link('docs/engine_preregistration.md', 'pre-registration')}.</li><li>No order is ever sent. Each engine is scored on its own.</li></ul>")


def preview(c: Ctx, pv, names: dict, shadow: bool) -> str:
    df, run = pv if pv else (pl.DataFrame(), None)
    who = "models" if shadow else "engines"
    now = c.now.astimezone(D.ET).strftime("%Y-%m-%d %H:%M")
    last = f'Last run {when(run["run_utc"].replace("+00:00", "Z"))} ET. ' if run else ""
    up = df.filter(pl.col("kickoff_et") > now) if df.height else df
    miss = [g for g in (run or {}).get("games_without_sides") or [] if str(g.get("kickoff_et") or "") > now]
    note = ""
    if miss:
        whys: dict[str, list[str]] = {}
        for g in miss:
            whys.setdefault(str(g.get("why")), []).append(" at ".join(str(g["game_id"]).split("_")[2:4]))
        note = "".join(f"<li>{esc(k[:1].upper() + k[1:])}: {esc(', '.join(v))}.</li>" for k, v in whys.items())
        note = P.more(f"{len(miss)} upcoming games have no sides, and why", f'<ul class="why">{note}</ul>')
    if not up.height:
        body = P.empty(f"The {who} have no side for a game still to come. {last}Sides appear once a Novig order book is recorded, usually within 6 hours of kickoff.") + note
        return f"<h3>Before kickoff</h3>{body}" if shadow else P.section("Before kickoff", body)
    up = up.with_columns(pl.col("edge").cast(pl.Float64))
    main = up.filter(pl.col("main")) if "main" in up.columns else up
    rows = "".join(f'<li><div class="g row flat"><span class="l"><span class="nm"><b>{esc(r["player"])}</b><small>{esc(names.get(r["engine"], r["engine"]))}</small></span><span class="bt">{bet(r["side"], r["line"], r["market"])}</span></span>'
                   f'<span class="p"><b>{P.american(num(r["all_in"]))}</b>{P.venue("Novig")}</span><span class="t">{P.edge(float(r["all_in"]), float(r["all_in"]), float(r["p"])).replace(chr(60) + "i class=" + chr(34) + "mk", chr(60) + "i hidden class=" + chr(34) + "mk")}</span><span class="r"><small>{esc(r["kickoff_et"][5:])}</small></span></div></li>'
                   for r in main.sort(["kickoff_et", "edge"], descending=[False, True]).head(120).to_dicts())
    body = f'<ul class="rows">{rows}</ul>{AXIS}' + note
    txt = f"<p>{up.height:,} sides, {main.height:,} on main lines (the Novig line closest to 50/50). {last}Provisional: sides come and go until the last book before kickoff.</p>"
    return f"<h3>Before kickoff</h3>{txt}{body}" if shadow else P.section("Before kickoff", body, txt)


# ------------------------------------------------------------------------------------------------ TabPFN: forecasts only

def tabpfn(c: Ctx) -> str:
    """Ranges only. No line, price, side or result is ever drawn here, and there is no break-even line to hang them on."""
    fc, man = c.d.get("tabpfn") or (pl.DataFrame(), None)
    out = P.head("TabPFN", "Forecast ranges for pass and rush attempts. No side, no price, no pick.", [UNVAL, P.badge("Forecasts only")])
    c.records["tabpfn"] = {"rec": "Forecasts", "open": 0, "tag": ""}
    if not man or not fc.height:
        return out + P.empty("No forecasts are saved yet.")
    for m, label, unit in (("pass_att", "Pass attempts", "attempts"), ("rush_att", "Rush attempts", "carries")):
        x = fc.filter(pl.col("market") == m).sort("game_id", "team", "mean", descending=[False, False, True]).to_dicts()
        if not x:
            out += P.section(label, P.empty("No forecast is saved for this market yet."))
            continue
        top = max(r["q90"] for r in x) * 1.08
        w = lambda v: v / top * 100
        li = ""
        for r in x:
            gm = r["game_id"].split("_")
            c.search.append({"t": r["player_name"] or r["player_id"], "s": f"{label.lower()} forecast, TabPFN", "h": "#tabpfn"})
            li += (f'<li class="fc"><span class="fcn"><b>{esc(r["player_name"] or r["player_id"])}</b><small>{esc(r["team"])}, {esc(gm[2])} at {esc(gm[3])}</small></span>'
                   f'<span class="fct" role="img" aria-label="Expected {r["mean"]:.1f}. Middle half {r["q25"]} to {r["q75"]}, middle 80 percent {r["q10"]} to {r["q90"]}"><i class="w80" style="left:{w(r["q10"]):.1f}%;width:{w(r["q90"] - r["q10"]):.1f}%"></i>'
                   f'<i class="w50" style="left:{w(r["q25"]):.1f}%;width:{w(r["q75"] - r["q25"]):.1f}%"></i><i class="wm" style="left:{w(r["q50"]):.1f}%"></i></span>'
                   f'<span class="fcv"><b>{r["mean"]:.1f}</b><small>{r["q25"]} to {r["q75"]}</small></span></li>')
        games = sorted({tuple(r["game_id"].split("_")[2:4]) for r in x})
        body = f'<ul class="fcl">{li}</ul><p class="key"><span><i class="w80"></i>Middle 80%</span><span><i class="w50"></i>Middle half</span><span><i class="wm"></i>Median</span><span>The number is the expected {unit}, with the middle half under it.</span></p>'
        if m == "pass_att":
            late = int(man["week"]) < c.week
            note = (", ".join(f"{esc(a)} at {esc(h)}" for a, h in games[:3]) + (f" and {len(games) - 3} more games" if len(games) > 3 else "")
                    + f'. Saved {when(man["run_utc"].replace("+00:00", "Z"))} ET.' + (f" No week {c.week} forecast is saved yet." if late else ""))
            body = P.finding([(f'Week {esc(man["week"])}', note)], f"<h2>{label}</h2>" + body)
        out += P.section("" if m == "pass_att" else label, body)
    return out + P.appendix(f'<ul class="why"><li>{esc(man["season"])} week {esc(man["week"])}, {esc(man.get("version") or "T-props-1")}, run {when(man["run_utc"].replace("+00:00", "Z"))} ET.</li>'
                            "<li>T-props-1 was built on the faulty active-quarterback input found on 2026-12-09, which pulls some starters' pass attempts too low. It stays frozen for its test. T-props-2 is the version on the corrected input (Engine and Prop types tabs).</li>"
                            "<li>Accuracy is graded once, after week 18. Each run is started by hand, and a game that kicks off before its forecast is saved is dropped, not filled in later. Backups appear with small numbers because they may be asked to play.</li>"
                            f"<li>Passing, rushing and receiving yards and receptions are tracked as Engine B-1.1, because TabPFN and TabICLv2 did not beat it on 2024 and 2025. {link('docs/props_tracking_rules.md', 'Tracking rules')}, {link('docs/props_bakeoff.md', 'model comparison')}, {link('docs/props_tabpfn_price_preregistration.md', 'price test')}.</li></ul>")


# ------------------------------------------------------------------------------------------------ outliers

def matchup(game) -> str:
    return esc(" at ".join(x.strip() for x in str(game).split("@")))


def mu(game) -> str:
    """The same matchup in team letters, for a narrow column."""
    a = [x.strip() for x in str(game).split("@")]
    return f'<span title="{matchup(game)}">{esc(" at ".join(TEAMS.get(x, x) for x in a))}</span>'


def dots(vals: list[float], span: float, step: float) -> str:
    """Every value as one dot, stacked in bins, on the same line as everything else."""
    bins: dict[int, int] = {}
    out = ""
    for v in sorted(vals):
        k = round(v / step)
        n = bins[k] = bins.get(k, 0) + 1
        out += f'<i style="left:{P.at(k * step, span):.2f}%;--n:{n - 1}"{" class=neg" if v < 0 else ""}></i>'
    return f'<span class="dots" style="--m:{max(bins.values())}" role="img" aria-label="{len(vals)} values, {sum(v > 0 for v in vals)} above zero">{out}</span>'


def board_lead(c: Ctx, rows: list[dict]) -> str:
    """Every open prop as a dot, placed by the weaker of its two checks: right of the line, both hold."""
    ps = [(b["p"], bool(b.get("both"))) for b in rows if b.get("p") and "Mix" in b["srcs"]]
    if not ps:
        return ""
    sp, step, bins, out = 0.06, 0.0025, {}, ""
    for (be, mk, md), ok in sorted(ps, key=lambda x: (x[1], min(x[0][1], x[0][2]) - x[0][0])):
        v = max(-sp * 2 / 3, min(sp, min(mk, md) - be))
        k = (0.5 + int(v / step)) if v >= 0 else (int(v / step) - 0.5)      # half steps, so no dot sits on the line itself
        n = bins[k] = bins.get(k, 0) + 1
        out += f'<i style="left:{P.at(k * step, sp):.2f}%;--n:{n - 1}" class="{"hit" if ok else "neg"}"></i>'
    n, both = len(ps), sum(ok for _, ok in ps)
    mo, ma = sum(p[2] > p[0] for p, _ in ps), sum(p[1] > p[0] for p, _ in ps)
    rec, m = c.records.get("mix") or {}, c.per.get("M", {}).get("all")
    cells = [("Model above", f"{mo}", f"of {n}, above what the price needs"), ("Market above", f"{ma}", f"of {n}, by the other venues' median (DraftKings when fewer than two quote)"),
             ("Mix return", pct(m["roi"]) if m else "–", f'per $1, 95% range {P.span_text(m["lo"], m["hi"])}, {rec.get("rec")}' if m and m.get("lo") is not None else "too few results")]
    return ('<div class="ev lead"><div class="g"><div class="l">' + f'<p class="rec">{both}</p><p class="s">of {n} open props are above their price on both checks</p></div>'
            + f'<div class="t"><span class="dots" style="--m:{max(bins.values())}" role="img" aria-label="{n} open props by their weaker check. {both} are above the line.">{out}</span>'
            + f'{P.axis(sp, lambda v: P.signed(v * 100, 0), "One or both below", "Both above")}</div></div>'
            + '<dl class="ks">' + "".join(f'<div class="kc"><dt>{k}</dt><dd>{v}</dd><dd class="s">{t}</dd></div>' for k, v, t in cells) + "</dl></div>")


def outliers(c: Ctx) -> str:
    d, s = c.d, c.d.get("out_sum") or {}
    out = P.head("Outliers", "Sides where one venue's price stands clear of the rest: 5% better than the next best and 3% better than Pinnacle's fair price.", [UNVAL, P.badge("Record only")])
    rec = d.get("out_rec")
    cl = [float(v) for v in rec["clv_power"].to_list() if num(v) is not None] if rec is not None and rec.height else []
    if s.get("graded"):
        ci = s.get("ci")
        sp = 0.09
        out += ('<div class="ev"><div class="g"><div class="l">' + f'<p class="rec">{pct(s["mean_clv"])}</p><p class="s">mean closing-line value, {s["graded"]:,} graded sides</p></div>'
                + f'<div class="t">{dots(cl, sp, 0.005)}{P.axis(sp, lambda v: pct(v, 0), "Close was better", "Recorded price was better")}</div></div>'
                + '<dl class="ks">' + "".join(f'<div class="kc"><dt>{k}</dt><dd>{v}</dd><dd class="s">{t}</dd></div>' for k, v, t in (
                    ("Beat the close", share(s["share_pos"]), f'of {s["graded"]:,} with a Pinnacle close'), ("Recorded", f'{s["recorded"]:,}', f'{s["no_close"]:,} have no close'),
                    ("Weeks with closes", f'{len(s.get("by_week", {}))}', "week " + ", ".join(s.get("by_week", {}))), ("95% range", f"{pct(ci[0])} to {pct(ci[1])}" if ci else "None yet", "needs two weeks of closes")))
                + '</dl><div class="evf"><p class="cap"><b>This test could not be judged in 2026.</b> It needs sides with a Pinnacle close from 5 or more weeks, and at most 4 can have them by week 18. Under the rule as first written that counts as a fail; on 2026-12-22, after seeing the week count, Will chose to record it as not judged. The record keeps running for information only.</p></div></div>')
    cur = d.get("out_cur")
    stamp = c.now.strftime("%Y-%m-%dT%H:%M:%SZ")
    n_open = 0
    if cur is None or not cur.height:
        body = P.empty("No poll yet.")
    else:
        at = when(cur["poll_utc"][0])
        live = cur.filter(pl.col("starts") > stamp) if "starts" in cur.columns else None
        if live is None:
            body = P.empty(f"Nothing qualified at the last poll, {at} ET.")
        elif not live.height:
            body = P.empty(f"All {cur.height} sides from the last poll, {at} ET, are in games that have kicked off.")
        else:
            li = ""
            for i, r in enumerate(sorted(live.to_dicts(), key=lambda r: -(num(r["edge_power"]) or 0))):
                cost, fair, gap = num(r["best_cost"]), num(r["fair_power"]), num(r["gap_next"])
                rid = f"out-{i}"
                nxt = min(cost * (1 + gap), 0.999)
                tr = P.edge(cost, fair, fair).replace('class="mk"', 'class="mk" hidden')
                teams = [x.strip() for x in str(r["game"]).split("@")]
                li += P.row(rid, str(r["side"]), "", f'{matchup(r["game"])}, {short(r["starts"])}', P.american(cost), P.venue(r["venue"]), tr, f'<b>{pct(gap)}</b><small>over next best</small>')
                body_ = P.dl([("Best price", f'{P.american(cost)} at {esc(r["venue"])}'), ("Next best", P.american(nxt)), ("Gap", pct(gap)), ("Pinnacle fair price", P.american(fair)), ("Edge, power method", pct(num(r["edge_power"]))),
                              ("Edge, proportional method", pct(num(r["edge_mult"]))), ("Available", f'${num(r["best_depth"]):,.0f}' if num(r["best_depth"]) is not None else "–"), ("Pinnacle move since first seen", f'{P.signed(num(r["move_pp"]), 1)} pts' if num(r["move_pp"]) is not None else "–")])
                c.templates.append(P.details(rid, f'{matchup(r["game"])} · {when(r["starts"])} ET', str(r["side"]), esc(r["kind"]), body_ + f'<p class="cap">{link("docs/outliers_live_rules.md", "Rules")}.</p>'))
                c.search.append({"t": str(r["side"]), "s": f'{matchup(r["game"])}, outlier', "h": f"#outliers/pick-{rid}"})
                c.board.append({"src": "Outliers", "rid": f"outliers/pick-{rid}", "open": rid, "key": ("out", i), "start": r["starts"], "away": teams[0], "home": teams[-1], "name": str(r["side"]), "team": "", "bet": esc(r["kind"]), "price": P.american(cost),
                                "ven": r["venue"], "track": tr, "flags": ""})
                n_open += 1
            body = f'<ul class="rows">{li}</ul>{AXIS}<p class="cap">Poll at {at} ET. Bars show how far Pinnacle\'s fair chance sits above what the price needs.</p>'
    out += P.section("At the last poll", body, "<p>Pinnacle is polled only when someone starts the job by hand, so this list is as old as its poll time. DraftKings and FanDuel prices count only when under 60 minutes old.</p>", sid="now")
    if rec is not None and rec.height:
        last = rec.sort("first_utc", descending=True).head(40).to_dicts()
        out += P.section("Latest recorded sides", P.table(["Side", "Game", "Best at", "Price", "Edge", "Closing value", "Recorded"],
                         [[esc(r["side"]), mu(r["game"]), esc(r["venue"]), P.american(num(r["best_cost"])), pct(num(r["edge_power"])), pct(num(r.get("clv_power"))) if num(r.get("clv_power")) is not None else esc(r["status"]), when(r["first_utc"])] for r in last], 3, cap=12),
                         "<p>The last 40, newest first. Each side is recorded the first time it qualifies. Closing value is Pinnacle's closing fair chance over the recorded price, minus 1.</p>")
    c.records["outliers"] = {"rec": pct(s.get("mean_clv")) if s.get("graded") else "–", "open": n_open, "tag": "vs close"}
    return out + P.appendix(f'<ul class="why"><li>Venues compared: DraftKings, FanDuel, Novig, Kalshi and Polymarket US, with Pinnacle included in the next-best comparison. The 3% edge has to hold under both ways of removing the vig. {link("docs/outliers_live_rules.md", "Rules")}.</li>'
                            "<li>The job skips a start under 15 minutes after the last poll and stops at 55 PinnRadar calls a day. A side has no close when the job has no Pinnacle quote within 30 minutes of kickoff or the line moved.</li></ul>")


# ------------------------------------------------------------------------------------------------ agreement

FLAG = ("M", "A", "B", "T", "O")


def lamps(label: str) -> str:
    on = label.split("+")
    return '<span class="lamps">' + "".join(f'<i class="{"on" if f in on else ""}" title="{esc(Pt.AG_NAME[f])}">{f}</i>' for f in FLAG) + "</span>"


def heat(rows: list[tuple[str, str, list[dict | None]]], cols: list[str], first: str, gcol: int) -> str:
    """Return by group and prop. Blue is a gain, brick a loss, strength follows size up to 30%. A ring means the whole range is on one side of zero."""
    body = ""
    for name, cls, cells in rows:
        td = ""
        for i, x in enumerate(cells):
            if x is None or not x["n"]:
                td += '<td class="hx"></td>'
                continue
            v = Pt.verdict(x)
            tip = f'{P.record(x["W"], x["L"])} over {x["games"]} games' + (f', 95% range {pct(x["lo"], 0)} to {pct(x["hi"], 0)}' if x["lo"] is not None else "")
            td += (f'<td class="hc {v}{" gc" if i >= gcol else ""} {"u" if x["roi"] >= 0 else "d"}" style="--h:{min(abs(x["roi"]) / .3, 1) * (0.4 if v == "thin" else 1):.2f}" title="{esc(tip)}"><b>{pct(x["roi"], 0)}</b><small>{x["n"]:,}</small></td>')
        body += f'<tr class="{cls}"><th scope="row">{name}</th>{td}</tr>'
    return (f'<div class="tw heat" tabindex="0" role="region" aria-label="Table, scrolls sideways"><table><thead><tr><th scope="col" class="l">{first}</th>' + "".join(f'<th scope="col"{" class=gc" if i >= gcol else ""}>{esc(h)}</th>' for i, h in enumerate(cols))
            + f'</tr></thead><tbody>{body}</tbody></table></div><p class="cap">Return on money staked, with the bet count under it. Blue is a gain and red a loss, stronger up to 30%. Outlined: the whole 95% range is on one side of break-even. Faded: under {Pt.MIN_BETS} bets or {Pt.MIN_GAMES} games, too few to read.</p>')


AGREE_NOTE = ('<p class="cap">If agreement helps, the top two rows should sit to the right of the bottom one. All graded sides from week 11 on, 1 unit each. The cheapest price flatters rows with more trackers, because they get the best of '
              "several prices. If a row only looks good on one setting, the price is doing the work. With this many rows a few will look good by luck.</p>")


def agreement(c: Ctx) -> str:
    d, s, led = c.d, c.d.get("agree_sum"), c.d.get("agree_led")
    out = P.head("Agreement", "What happened when trackers flagged the same player, stat, line and side. Descriptive, not advice, and not the one-time verdict after week 18.", [UNVAL, P.badge("Record only"), P.badge("In-sample")])
    c.records["agreement"] = {"rec": "–", "open": 0, "tag": ""}
    if not s or not s.get("rows") or led is None or not led.height:
        return out + P.empty("No ledger yet.")
    names = '<ul class="who">' + "".join(f"<li><i>{f}</i>{esc(Pt.AG_NAME[f])}</li>" for f in FLAG) + "</ul>"
    tabs = {}
    for basis in ("cheap", "dear"):
        gr = [(k, kind, g) for k, kind, g in Pt.agree_groups(Pt.agree_pick_rows(led, basis)) if any(r["result"] in ("W", "L") for r in g)]
        fr, ht = [], []
        for k, kind, g in gr:
            x = Pt.cell(g)
            nm = {"2+": "Two or more agree", "3+": "Three or more agree", "1": "One tracker alone"}[k] if kind == "roll" else lamps(k)
            row = {**frow("", x, name="x", unit="sides"), "name": nm, "cls": kind}
            fr.append(row)
            ht.append((nm, kind, [Pt.cell([r for r in g if r["market"] == m]) for m in Pt.AG_COLS] + [Pt.cell([r for r in g if r["market"] not in Pt.AG_COLS]), x]))
        tabs[basis] = (fr, ht)
        if basis == "cheap" and fr:
            c.records["agreement"] = {"rec": pct(fr[0]["v"]), "open": 0, "tag": "2+ return"}
    pr = P.seg("basis", [("cheap", "Cheapest price among them"), ("dear", "Dearest price among them")], "Price each side at")
    roll = ""
    for b in tabs:
        rr = [r for r in tabs[b][0] if r["cls"] == "roll"]
        figs = [(pct(r["v"]), f"return when {w}") for nm, w in (("Two or more agree", "two or more trackers agree"), ("One tracker alone", "one tracker stands alone")) for r in rr if r["name"] == nm]
        roll += P.finding(figs, P.forest(rr, 0.3, "sides"), AGREE_NOTE, attr=f'data-b="{b}"' + ("" if b == "cheap" else " hidden")) if rr else ""
    combo = ""
    for b in tabs:
        cs = [r for r in tabs[b][0] if r["cls"] == "combo"]
        full, few = [r for r in cs if not r["thin"]], [r for r in cs if r["thin"]]
        combo += (f'<div data-b="{b}"{"" if b == "cheap" else " hidden"}>' + (P.forest(full, 0.6, "sides") if full else P.empty("No combination has enough sides yet."))
                  + (P.more(f"{len(few)} more combinations with too few sides to read", P.forest(few, 0.6, "sides")) if few else "") + "</div>")
    heats = "".join(f'<div data-b="{b}"{"" if b == "cheap" else " hidden"}>{heat(tabs[b][1], [Pt.LABEL[m] for m in Pt.AG_COLS] + ["Other props", "All props"], "Flagged by", 7)}</div>' for b in tabs)
    out += P.section("", f'<div class="ctl">{pr}</div>' + roll, sid="pay")
    out += P.section("Every combination", names + combo, "<p>Lit letters are the trackers that flagged the side, and only those. Many sides are the same player at several lines, so the counts overstate the evidence. The range counts games and does not.</p>")
    out += P.section("By prop", heats, "<p>With this many cells a few will look good by luck. Read whole rows first.</p>")
    stamp = c.now.strftime("%Y-%m-%dT%H:%M:%SZ")
    multi = led.filter(pl.col("n_src").cast(pl.Int64) >= 2)
    cur, fin = multi.filter(pl.col("kickoff") > stamp), multi.filter(pl.col("kickoff") <= stamp, pl.col("phase").is_in(["sample", "new_markets"]))

    def rows(df: pl.DataFrame, lim: int) -> str:
        h = []
        for r in Ag.one_per_prop(df.sort(["kickoff", "n_src"], descending=[True, True]).to_dicts())[:lim]:
            costs = [(f, num(r.get(f"cost_{f}"))) for f in FLAG]
            costs = [x for x in costs if x[1] is not None]
            lo = min(costs, key=lambda x: x[1])
            res = {"win": "W", "loss": "L", "push": "P", "void": "void"}.get(r["result"])
            h.append([esc(r["player"]), f'{esc(r["side"])} {float(r["line"]):g} {esc(LOWER.get(r["market"], r["market"]))}', lamps(r["srcs"]), P.american(lo[1]) + " " + P.venue(r.get(f"venue_{lo[0]}")), esc(r["game"].replace("|", " / ")),
                      (f'{len(r["alts"])} more' if r["alts"] else "") + (P.badge("Opposite side: " + r["opp"].replace("+", ", "), "warn") if r.get("opp") else ""), P.result(res, r["kickoff"] <= stamp, False)])
        return P.table(["Player", "Bet", "Flagged by", "Cheapest", "Teams", "Other lines", "Result"], h, 3)
    c.records["agreement"]["open"] = cur.height
    out += P.section("Sides two or more trackers share", (rows(cur, 200) if cur.height else P.empty("No game still to come has a shared side in the last ledger. Engine sides join within hours of kickoff."))
                     + (P.more(f"Finished sides, latest 60 of {len(Ag.one_per_prop(fin.to_dicts())):,}", rows(fin, 60)) if fin.height else ""),
                     f'<p>Ledger built {when(s["built_utc"])} ET with {s["rows"]:,} sides. Nothing here is a new pick except the TabPFN rule: a forecast that beats the best DraftKings or FanDuel price by 3% or more, pass and rush attempts only.</p>', sid="shared")
    ph_html = ""
    for phase, title, note in (("sample", "Sample: games from Sunday, Dec 6 on", "Counted in the one look after week 18."), ("new_markets", "New markets, from Dec 18 on", "Engine sides in markets only the engines flag, and engine flags on touchdowns, interceptions and TD passes. Reported, never counted in the one look."),
                               ("descriptive", "Weeks 11, 12 and Thursday of week 13", "Visible before the rules were written, so never counted.")):
        ph = s["phases"].get(phase, {"rows": 0, "labels": [], "with_close": 0, "weeks": []})
        ph_html += f'<h3>{title}</h3><p class="cap">{note} {ph["rows"]:,} sides, {ph["with_close"]:,} with a Pinnacle close.</p>'
        if ph["rows"]:
            ph_html += P.table(["Flagged by", "Sides", "Record", "Void", "Open", "Closing-line value"], [[lamps(r["label"]), f'{r["n"]:,}', P.record(r["win"], r["loss"], r["push"]), str(r["void"]), str(r["pending"]),
                               ", ".join(f'{f} {pct(v["clv_mean"])} ({v["clv_n"]})' for f, v in r["legs"].items() if v["clv_n"]) or "no close yet"] for r in ph["labels"][:30]], cap=8)
    ol = s.get("one_look", {}).get("comparisons", {})
    if ol:
        ph_html += "<h3>The one look after week 18</h3>" + P.table(["Tracker's own price", "Agree", "Alone", "Weeks", "Status"], [[f'{lamps(r["ref"])} {"with another model" if r["kind"] == "model" and r["ref"] != "O" else "with Outliers" if r["kind"] == "O" else "with a model"}',
                    f'{pct(r["agree_clv"])} ({r["agree_n"]} of 30)', f'{pct(r["alone_clv"])} ({r["alone_n"]} of 30)', f'{r["agree_weeks"]} of 5', "enough rows" if r["eligible"] else "too few rows"] for r in ol.values()])
        ph_html += '<p class="cap">Closing-line value when another tracker agrees, against when it stands alone. Judged only with 30 or more rows with a close in each group from 5 or more weeks. No verdict until then.</p>'
    out += P.section("The planned test", ph_html, f"<p>Judged once after week 18, on closing-line value, not on the returns above. {link('docs/agreement_rules.md', 'Rules')}.</p>", sid="test")
    return out + P.appendix(f'<ul class="why"><li>{s["unmatched_outliers"]:,} outlier players were left out because no single roster match was found. Game lines are not in the ledger. Engine sides are provisional until the week is run. The B flag stays on Engine B-1.1.</li></ul>')


# ------------------------------------------------------------------------------------------------ prop types

def proptypes(c: Ctx) -> str:
    out = P.head("Prop types", "How each tracker has done on each kind of prop. A window onto the records, not a test.", [UNVAL, P.badge("Descriptive")])
    per = c.per
    c.records["proptypes"] = {"rec": f"{len(per)} records", "open": 0, "tag": ""}
    if not per:
        return out + P.empty("No graded bets yet.")
    ll = Pt.engine_logloss(c.d.get("engine_interim"))
    panes, opts = "", []
    order = ["M", "S1", "S1PA", "A", "A_main", "B", "B_main", "B12", "B12_main", "T2", "T2_main", "T", "O"]
    for i, k in enumerate([k for k in order if k in per]):
        b = per[k]
        nm, q = tr_name(k)
        opts.append(f'<option value="{k}">{esc(nm)}{", " + q if q else ""}</option>')
        unit = Pt.TRACKERS[k][1]
        rows = []
        for m, x in list(b["by_market"].items()) + [("all", b["all"])]:
            if not x["n"]:
                continue
            extra = f', closing value {pct(x["clv"])} on {x["clv_n"]:,}' if x["clv"] is not None else ""
            lm = (ll.get(k) or {}).get(m)
            extra += f', log loss {P.signed(lm["d"], 3)} against DraftKings' if lm else ""
            rows.append({**frow(k, x, "All props" if m == "all" else Pt.LABEL.get(m, m), f'{P.record(x["W"], x["L"], x["P"])}, {P.signed(x["profit"], 2) + " units" if unit == "units" else ("+" if x["profit"] >= 0 else "−") + "$" + format(abs(x["profit"]), ",.0f")}{extra}'), "cls": "roll" if m == "all" else ""})
        wk = ", ".join(map(str, b["weeks"]))
        panes += f'<div data-t="{k}"{"" if i == 0 else " hidden"}>{P.forest(rows, 0.6)}<p class="cap">Weeks {wk}. {esc(Pt.TRACKERS[k][2])}</p></div>'
    cells = [(k, m, x) for k in order if k in per for m, x in per[k]["by_market"].items() if Pt.verdict(x) in ("pos", "neg", "flat")]
    hit = {v: [(k, m, x) for k, m, x in cells if Pt.verdict(x) == v] for v in ("pos", "neg")}
    if cells:
        full = lambda k: ", ".join(q for q in tr_name(k) if q)
        hrows = [frow(k, x, Pt.LABEL.get(m, m), f'{full(k)}. {x["n"]:,} bets, {P.record(x["W"], x["L"])}') for v in ("pos", "neg") for k, m, x in sorted(hit[v], key=lambda t: -abs(t[2]["roi"]))]
        out += P.section("", P.finding([(str(len(hit["pos"])), f"of {len(cells)} tracker and prop pairs with enough bets sit entirely above break-even"), (str(len(hit["neg"])), "sit entirely below it")],
                                       P.forest(hrows, 0.6) if hrows else "",
                                       f'<p class="cap">A pair counts here with {Pt.MIN_BETS} or more graded bets. With this many pairs some clear the line by luck alone, and the trackers share many of the same sides. A clear range is a reason to look again, not a result.</p>'), sid="clear")
    out += P.section("One tracker at a time", f'<div class="ctl"><label class="sel big">Tracker <select data-tracker>{"".join(opts)}</select></label></div>{panes}',
                     "<p>Most of these are noise this early. A coin-flip bet moves the return by about 14 points at 50 bets, so read the range, not the dot. A prop earns a second look only when its whole range clears the line.</p><p>Dropping or adding a prop for a tracker would be a new rule with its own test.</p>", sid="one")
    cols = [m for m in Pt.MARKETS if any(m in b["by_market"] for b in per.values())]
    gc = [g for g in Pt.GROUPS if any(g in b["by_group"] for b in per.values())]
    hr = []
    for k in [k for k in order if k in per]:
        nm, q = tr_name(k)
        hr.append((esc(nm) + (f"<small>{q}</small>" if q else ""), "", [per[k]["by_market"].get(m) for m in cols] + [per[k]["by_group"].get(g) for g in gc] + [per[k]["all"]]))
    out += P.section("Every tracker, every prop", heat(hr, [Pt.LABEL.get(m, m) for m in cols] + gc + ["All"], "Tracker", len(cols)), "<p>Trackers are not independent: the same side can sit in several of them.</p>")
    return out + P.appendix('<ul class="why"><li>Returns are profit over money staked, at the price each tracker recorded. Ranges resample whole games, 4,000 times with a fixed seed. Official S1 on its own tab resamples weeks, so its range there differs.</li>'
                            "<li>TabPFN's forecasts and the per-prop forecast tracking are not bets and have no record here. Only the TabPFN rule attaches a price, on pass and rush attempts.</li>"
                            "<li>Log loss is the engine's minus DraftKings' on the same props in Test M so far. Lower is better, so a positive number means DraftKings was closer.</li></ul>")


# ------------------------------------------------------------------------------------------------ weather

def weather(c: Ctx) -> str:
    out = P.head("Weather totals", "Two frozen rules take the under when wind or rain is in the forecast.", [UNVAL, P.badge("Record only")])
    games, why = {}, ""
    try:
        games = {g["game_id"]: g for g in Sl.script("wind_live").schedule()}
    except Exception as e:  # noqa: BLE001 - the picks still show, without results
        why = type(e).__name__
        out += f'<p class="alert">Results are not shown: nflverse could not be read when this page was built ({esc(why)}).</p>'
    dotsd, body, rl = [], "", []
    for name, k, title, rules, about in Wx.TRACKERS:
        try:
            rows = Wx.picks(Sl.script(name), k, games)
        except Exception as e:  # noqa: BLE001
            body += P.section(title, P.empty(f"This tracker could not be read ({type(e).__name__})."))
            continue
        done = [r for r in rows if r["result"] in ("W", "L", "P")]
        w, l, p = (sum(r["result"] == q for r in done) for q in ("W", "L", "P"))
        x = Pt.cell([{"game": r["game_id"], "result": r["result"], "profit": float(r["units"]), "stake": 1.0} for r in done])
        u = sum(float(r["units"]) for r in done)
        li = ""
        for r in rows:
            fc = f'{float(r["forecast_kn"]):.1f} kn wind' if k == "forecast_kn" else f'{float(r["wind_mph"]):.1f} mph wind, {float(r["precip_mm"] or 0):.1f} mm rain or snow'
            st = Lv.parse_ts(r["kickoff_utc"]) <= c.now if r["kickoff_utc"].count(":") > 1 else dt.datetime.fromisoformat(r["kickoff_utc"].replace("Z", "+00:00")) <= c.now
            ptsv = r.get("points")
            under = r["line"] - ptsv if ptsv is not None and r["line"] is not None else None
            tr = '<span class="tr"></span>'
            if under is not None:
                q = P.at(under, 30)
                up = under > 0
                tr = (f'<span class="tr {"up" if up else "dn"}" role="img" aria-label="{abs(under):g} points {"under" if up else "over"} the total"><i class="bar" style="left:{min(P.LINE, q):.2f}%;width:{abs(q - P.LINE):.2f}%"></i>'
                      + P.tag(q, up, P.signed(under, 1)) + "</span>")
                dotsd.append([float(r["forecast_kn"]) if k == "forecast_kn" else round(float(r["wind_mph"]) * 0.868976, 1), under, f'{r["away_team"]} at {r["home_team"]}, week {r["week"]}', f'{ptsv:g} points, total {r["line"]:g}', 0 if k == "forecast_kn" else 1])
            li += (f'<li><div class="g row flat"><span class="l"><span class="nm"><b>{esc(r["away_team"])} at {esc(r["home_team"])}</b><small>week {esc(r["week"])}</small></span><span class="bt">Under <b>{r["line"]:g}</b>, {fc}</span></span>'
                   f'<span class="p"><b>{P.odds(num(r["under_price"]))}</b>{P.venue(r.get("book"))}</span><span class="t">{tr}</span><span class="r">{P.result(r["result"], st)}<small>{f"{ptsv:g} points" if ptsv is not None else ""}</small></span></div></li>')
        rl.append((title, w, l, p))
        ax = '<div class="g axg"><span class="l"></span><span class="t">' + P.axis(30, lambda v: P.signed(v, 0), "Points over the total", "Points under the total") + "</span></div>"
        body += P.section(title, P.evidence(P.record(w, l, p), f"{len(done)} graded, {len(rows) - len(done)} open", [("Units", P.signed(u, 2), "1 unit per pick at the recorded under price")], (x["roi"], x["lo"], x["hi"], "Descriptive, no verdict yet. Range resamples games."), 0.9, cls="mini")
                          + (f'<ul class="rows">{li}</ul>{ax}' if rows else P.empty("No pick is recorded yet.")), f"<p>{esc(about)} {link(rules, 'Rules')}.</p>", sid=name.replace("_", ""))
    if dotsd:
        out += P.section("Forecast wind and the final score", P.chart("wind", dotsd, f"{len(dotsd)} graded games: forecast wind across, points under the total up. {sum(v[1] > 0 for v in dotsd)} finished under.", "tall"),
                         "<p>Every graded pick from both rules. The shaded band is the first rule's 8 to 15 knots. Above the line, the under won.</p>")
    c.records["weather"] = {"rec": P.record(*rl[0][1:]) if rl else "–", "open": 0, "tag": "wind"}
    return out + body + P.appendix('<ul class="why"><li>The two rules keep separate records and are never pooled. The 8 to 15 knot rule is frozen. Picks are graded on nflverse final scores.</li></ul>')


# ------------------------------------------------------------------------------------------------ trends

def trends(c: Ctx) -> str:
    d, t = c.d, c.trend
    out = P.head("Trends", "Every record on one line, and how each got there. Descriptive records of unvalidated trackers, not advice.", [UNVAL, P.badge("Descriptive")])
    rows = []
    for k, nm, tab in (("S1", "Player props, rule S1", "props"), ("S1PA", "S1 on ParlayAPI lines", "props"), ("M", "Props mix", "mix"), ("A", "Engine A-1.0", "engine"), ("B", "Engine B live", "engine"), ("B12", "Engine B-1.2, shadow", "engine"), ("T2", "T-props-2, shadow", "engine"), ("T", "TabPFN rule", "agreement"), ("O", "Outliers, props only", "outliers")):
        if k in c.per and c.per[k]["all"]["n"]:
            r = frow(k, c.per[k]["all"], nm)
            rows.append({**r, "name": f'<a href="#{tab}">{r["name"]}</a>'})
    g = d["ats_rec"].filter(pl.col("result_ats").is_in(["W", "L"]), pl.col("label") == "Bet Now") if d["ats_rec"].height else d["ats_rec"]
    if g.height:
        x = Pt.cell([{"game": r["game_id"], "result": r["result_ats"], "profit": float(r["units"]), "stake": 1.0} for r in g.iter_rows(named=True)])
        r = frow("M", x, "Spreads, Bet Now")
        rows.insert(3, {**r, "name": f'<a href="#ats">{r["name"]}</a>'})
    clear = sum(1 for r in rows if not r["thin"] and r["lo"] is not None and r["lo"] > 0)
    out += P.section("", P.finding([(f"{clear} of {len(rows)}", "records below have a whole 95% range above break-even")], P.forest(rows, 0.6),
                     "<p class=\"cap\">Return per $1 staked at each tracker's own recorded price, with a 95% range that resamples whole games. Bigger samples have shorter ranges. None of these is a verdict: each tracker has its own test, judged once.</p>")
                     if rows else P.empty("No bet is graded yet. Records appear here after a tracker's first graded game."), sid="all")
    wk = list(range(t["first"], t["last"] + 1))
    op = lambda s: "".join(f'<option value="{w}"{" selected" if w == s else ""}>{w}</option>' for w in wk)
    ch = "".join(f'<div class="tc"><h3>{esc(x["title"])}</h3>{P.chart("lines", x, x["title"])}<p class="cap">{esc(x["note"])}</p></div>' for x in t["charts"])
    out += P.section("Week by week", f'<div class="ctl"><label class="sel">From week <select data-from>{op(t["first"])}</select></label><label class="sel">To week <select data-to>{op(t["last"])}</select></label></div><div class="tcs">{ch}</div>',
                     "<p>Rebuilt from the saved files each time the page is built. A line with under two weeks of history says so.</p>", sid="weeks")
    if t["d"]:
        out += P.section("D1 and D2, interim", P.table(["Rule", "Bets", "Weeks", "Under won", "Return", "Range", "Status"], [[f'{x["rule"]}', str(x["bets"]), str(x["weeks"]), f'{x["under"]:.1f}%', pct(x["roi"] / 100), esc(P.minus(x["interval"])),
                         "enough bets" if x["bets"] >= Tr.PASS_N and x["weeks"] >= Tr.PASS_WEEKS else "too few so far"] for x in t["d"]]), f"<p>DraftKings and FanDuel line rules, judged once on weeks 9 to 18. A pass needs 30 or more bets, 5 or more weeks and a range above zero. {link('docs/dkfd_rules_report.md', 'Report')}.</p>", sid="d")
    out += P.section("Retired", '<ul class="ret"><li><b>R1, R2, R3 and P1</b><span>Action Network stopped serving prop lines after week 4, so they could not be graded as registered.</span></li><li><b>S1 on Action Network lines</b><span>Stopped for the same reason, so weeks 5 to 8 have no official pick. Official S1 reads ParlayAPI DraftKings and FanDuel lines from week 9.</span></li></ul>' + f'<p class="cap">{link("docs/an_props_outage.md", "What happened")}.</p>')
    now_row = lambda f: when(f["at"]) if f["at"] and f["age"] is not None else (f["at"] or "never")
    fr = [[esc(f["name"]), esc(now_row(f)), "–" if f["age"] is None else f'{f["age"]:.0f} h', P.badge("Weekly") if f["stale"] is None else P.badge("Over 48 hours old", "warn") if f["stale"] else P.badge("Fresh", "ok")] for f in t["fresh"]]
    out += P.section("How fresh is each source?", P.table(["Source", "Latest (ET)", "Age", "Status"], fr, 2), f"<p>At the time this page was built. The {Tr.STALE_HOURS} hour mark is a display cue only: quiet days between games are normal.</p>", sid="fresh")
    c.records["trends"] = {"rec": f"{len(rows)} records", "open": 0, "tag": ""}
    return out


# ------------------------------------------------------------------------------------------------ board: an index of sides already recorded

SRC = {"S1": ("Player props, rule S1", "S1"), "Mix": ("Props mix", "Mix"), "ATS": ("Spreads", "Spread"), "Outliers": ("Outliers", "Outlier")}


def kickoff(g: tuple[str, str, str], sides: list[dict]) -> str:
    """The next game: two tiles, the clock, and what the trackers have on it."""
    t, a, h = g
    n = {k: sum(k in b["srcs"] for b in sides) for k in SRC}
    said = ", ".join(f"{v} {SRC[k][1].lower() if k != 'S1' else 'S1'}" for k, v in n.items() if v)
    return (f'<section class="next"><p class="nx">Next kickoff, {when(t)} ET</p><div class="duel"><span>{F.tile(a, "xl")}<b>{esc(a)}</b></span><em>at</em><span>{F.tile(h, "xl")}<b>{esc(h)}</b></span></div>'
            f'<div class="nc"><div class="clk" data-clk="{iso(t)}" role="timer" aria-label="Time to kickoff"><span><b>–</b>days</span><span><b>–</b>hours</span><span><b>–</b>min</span><span><b>–</b>sec</span></div>'
            f'<button type="button" class="btn go" data-goto="{esc(a)}{esc(h)}">{len(sides)} recorded side{"s" if len(sides) != 1 else ""} on this game<small>{said}</small></button></div></section>')


def standings(c: Ctx) -> str:
    """Every tracker with a win-loss record, as a league table. Return and range are the same figures as the Trends page."""
    names = [("props", "S1", "Player props"), ("mix", "M", "Props mix"), ("ats", "ATS", "Spreads, Bet Now")]
    ar = c.d["ats_rec"]
    ar = ar.filter(pl.col("result_ats").is_in(["W", "L"]), pl.col("label") == "Bet Now") if ar.height else ar
    ats = Pt.cell([{"game": r["game_id"], "result": r["result_ats"], "profit": float(r["units"]), "stake": 1.0} for r in ar.iter_rows(named=True)]) if ar.height else None
    out = ""
    for tab, key, nm in names:
        x = ats if key == "ATS" else (c.per.get(key) or {}).get("all")
        r = c.records.get(tab, {}).get("rec")
        if not r or r == "–":
            continue
        w = [int(v) for v in re.findall(r"\d+", r)]
        roi = f'<td><b>{pct(x["roi"])}</b><small>{P.span_text(x["lo"], x["hi"]) if x.get("lo") is not None else "too few"}</small></td>' if x else "<td>–<small></small></td>"
        out += f'<tr><th scope="row"><a href="#{tab}">{nm}</a>{f"<small>{w[2]} push</small>" if len(w) > 2 and w[2] else ""}</th><td class="n">{w[0]}</td><td class="n">{w[1]}</td><td class="n">{f"{w[0] / (w[0] + w[1]):.3f}".lstrip("0")}</td>{roi}</tr>'
    return ('<section class="sec" id="stand"><div class="sh"><h2>Standings</h2></div><table class="lg"><thead><tr><th scope="col">Tracker</th><th scope="col">W</th><th scope="col">L</th><th scope="col">Pct</th><th scope="col">Per $1</th></tr></thead>'
            f'<tbody>{out}</tbody></table><p class="cap">Season to date. The small figures are 95% ranges that resample whole games. If a range runs from minus to plus, luck is not ruled out. A tracker needs more than .500 because prices are not even.</p></section>')


def board(c: Ctx) -> str:
    out = P.head("This week", "NFL bets our trackers recorded for upcoming games. None is proven to make money.", [UNVAL])
    m: dict[tuple, dict] = {}
    for b in sorted(c.board, key=lambda b: b["src"] != "Mix"):       # the mix entry carries the best price, so it leads when S1 has the same side
        if b["key"] in m:
            m[b["key"]]["srcs"].append(b["src"])
            m[b["key"]]["flags"] += b["flags"]
        else:
            m[b["key"]] = {**b, "srcs": [b["src"]]}
    rows = [{**b, "start_time": b["start"]} for b in m.values()]
    n = lambda f: sum(1 for b in rows if f(b))
    views = [("both", "Both checks", n(lambda b: b.get("both")))] + [(k, SRC[k][1] if k != "ATS" else "Spreads", n(lambda b, k=k: k in b["srcs"])) for k in ("S1", "ATS", "Mix", "Outliers")] + [("all", "Everything", len(rows))]
    first = next((v for v, _, k in views if k), "all")

    def render(g: list[dict]) -> str:
        o = ""
        for b in sorted(g, key=lambda b: ("ATS" not in b["srcs"], -((b["p"][2] - b["p"][0]) if b.get("p") else 0))):
            tags = '<span class="tgs">' + "".join(f'<span class="tg">{SRC[s][1]}</span>' for s in b["srcs"]) + (f'<span class="tg hold">Both checks hold to <b>{b["to"]}</b></span>' if b.get("to") else "") + "</span>"
            team = b["team"] or (b["name"].split() or [""])[0]
            foot = (needs(b["p"], "Mix" if "Mix" in b["srcs"] else "Model") if b.get("p") else "") + tags
            o += turf_row(b["open"], team, b["name"], b["bet"], b["price"], P.venue(b["ven"]), b["track"], foot, b["flags"],
                          f'data-src="{" ".join(b["srcs"])} all{" both" if b.get("both") else ""}" data-edge="{(b["p"][2] - b["p"][0]) * 100 if b.get("p") else -99:.2f}"')
        return o
    if not rows:
        return out + P.empty("No tracker has a side for a game still to come. Runs are started by hand before each game window. The records are in the tabs.")
    seg = ('<div class="seg views" role="group" aria-label="Show">' + "".join(f'<button type="button" data-f="src" data-v="{v}" aria-pressed="{"true" if v == first else "false"}"{" disabled" if not k else ""}>{t} <i>{k}</i></button>' for v, t, k in views) + "</div>")
    games = sorted({(b["start"], b["away"], b["home"]) for b in rows})
    per = lambda a, h: sum(1 for b in rows if (b["away"], b["home"]) == (a, h))
    slate = ('<div class="slate seg" role="group" aria-label="Game"><button type="button" data-f="game" data-v="all" aria-pressed="true" class="alls"><b>All</b><small>' + f"{len(games)} games</small></button>"
             + "".join(f'<button type="button" data-f="game" data-v="{esc(a)}{esc(h)}" aria-pressed="false" aria-label="{esc(a)} at {esc(h)}, {per(a, h)} sides"><span class="pair">{F.tile(a)}{F.tile(h)}</span><small>{short(t)}</small></button>' for t, a, h in games) + "</div>")
    srt = '<label class="sel">Sort <select data-sort><option value="game">By kickoff</option><option value="edge">Largest edge</option></select></label>'
    out += kickoff(games[0], [b for b in rows if (b["away"], b["home"]) == games[0][1:]]) + standings(c)
    out += (f'<section class="sec" id="sides"><div class="sh"><h2>This week&rsquo;s sides</h2><div class="nt"><p>The yellow line is the number to beat. The lit side wins the bet, and each ball is where one of his last five games ended. '
            'On a spread the line is our own number for the game.</p></div></div>'
            f'<div class="ctl main" data-list="boardl">{slate}{seg}{srt}</div><p class="cnt" aria-live="polite" data-cnt="boardl"></p><div id="boardl" class="list" data-cap="30" data-first="{first}">{by_game(rows, render, c)}<i hidden></i></div></section>')
    out += P.section("Every open prop against its price", board_lead(c, rows), "<p>Each dot is one prop from the props mix, placed by the weaker of its two checks.</p>") if any(b.get("p") and "Mix" in b["srcs"] for b in rows) else ""
    out += ('<div class="notes"><p><b>Both checks</b> means the props mix rates the side above what its price needs, and so does the median of the other venues. <b>Both hold to</b> is the worst price at which that is still true. It is arithmetic on two estimates, not a proven edge.</p>'
            "<p>This page adds no picks. It lists what each tracker's own rule already recorded. <b>S1</b> is the four-signal props rule, <b>Mix</b> is DraftKings' price blended with our simulator, <b>Outlier</b> is one price clear of the rest. Wind, rain and engine paper sides stay on their own pages.</p></div>")
    c.records["board"] = {"rec": "", "open": len(rows)}
    return out

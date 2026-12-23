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
        self.pids: set[str] = set()        # players whose photo a page asks for (ui.face)
        self.templates: list[str] = []
        self.search: list[dict] = []
        self.board: list[dict] = []        # open sides already recorded by a tracker
        self.records: dict[str, dict] = {}  # menu: tab -> {rec, state, open}
        self.s1: list[dict] = []           # every official S1 pick this season, for site/trade
        self.spreads: list[dict] = []      # this week's spread rows, for site/trade
        self.ats = None                    # the season record of the spread labels, for site/trade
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


def s1_rows(c: Ctx, rows: list[dict], tag: str) -> str:
    out = ""
    for r in rows:
        rid = f'{tag}-w{r["week"]}-{r["player_id"]}-{r["market"]}'
        st = c.started(r["start_time"])
        act = f'<small>{float(r["actual"]):g}</small>' if num(r.get("actual")) is not None else ""
        out += P.row(rid, r["player"], c.team(r), bet(r["side"], r["line"], r["market"]), P.odds(r["odds"]), P.venue("DraftKings"), P.edge(r["be"], r["p_mkt"], r["p_model"]),
                     P.result(r["result"], st, r.get("an_game_id") in c.final) + act, s1_flags(r))
        s1_index(c, rid, r, tag)
    return out


def s1_index(c: Ctx, rid: str, r: dict, tag: str) -> None:
    """The pick's details and its place in the search."""
    c.templates.append(s1_details(c, rid, r, tag))
    c.search.append({"t": f'{r["player"]}', "s": f'{r["side"]} {r["line"]:g} {LOWER.get(r["market"], r["market"])}, week {r["week"]}, S1', "k": f'{r.get("team") or ""} {r["away"]} {r["home"]}', "h": f"#props/pick-{rid}"})


AXIS = '<div class="g axg"><span class="l"></span><span class="t">' + P.edge_axis() + "</span></div>"


def by_game(rows: list[dict], render, c: Ctx) -> str:
    """Rows grouped under their game, in kickoff order."""
    games: dict[tuple, list[dict]] = {}
    for r in rows:
        games.setdefault((r["start_time"], r["away"], r["home"]), []).append(r)
    out = ""
    for (t, a, h), g in sorted(games.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        out += (f'<section class="gm" data-g="{esc(a)}{esc(h)}" data-n="{esc(a)} at {esc(h)}"><h3>{F.tile(a)}<b>{esc(a)}</b><em>at</em>{F.tile(h)}<b>{esc(h)}</b><span>{when(t)}</span>{ring(t, c)}</h3><ul class="rows">{render(g)}</ul></section>')
    return out


def ring(ts: str, c: Ctx) -> str:
    """Countdown to kickoff. The script fills it over the last 72 hours; without a script the kickoff time stands alone."""
    if c.started(ts):
        return '<em class="ko done">Kicked off</em>'
    return f'<em class="ko" data-ko="{iso(ts)}"></em>'


def group_table(groups: list[tuple[str, pl.DataFrame]], first: str) -> str:
    rows, cls = [], []
    for name, x in groups:
        s = D.summarize(x)
        thin = s["n"] < D.PASS_N
        rows.append([esc(name) + (P.badge("n<30", "thin", "Too few graded bets to read") if thin else ""), P.record(s["W"], s["L"], s["P"]) + (f' <small>{s["pending"]} open</small>' if s["pending"] else ""),
                     P.winbar(s["win"], s["be"]), P.signed(s["units"], 2) + '<span class="u"> units</span>' if s["n"] else "–", pct(s["roi"])])
        cls.append("dim" if thin else "")
    return P.table([first, "Record", "Won, against break-even", "Units", "ROI"], rows, 1, "grp", cls)


def plain(title: str, line: str, badges: list[str], body: str) -> str:
    """The page as a plain table: what a browser without scripts shows, and what stays if the drawn page fails. The script replaces it."""
    return f'<div class="plain">{P.head(title, line, badges)}{body}</div>'


def about(summary: str, body: str) -> str:
    return f'<details class="about"><summary>{summary}</summary><div class="abb">{body}</div></details>'


def props(c: Ctx) -> str:
    d = c.d
    rec = D.with_probs(d["rec"])
    tot, ci = D.summarize(rec), D.week_ci(rec) if rec.height else None
    wks = rec.filter(pl.col("result").is_in(["W", "L"]))["week"].n_unique() if rec.height else 0
    pa = D.prep(d["pa_rec"]) if d["pa_rec"].height else d["pa_rec"]
    pt = D.summarize(pa) if pa.height else None
    rows = []
    for (w,), x in rec.group_by("week"):
        rows += D.with_yv(D.with_best(D.with_why(x.sort("start_time", "player").to_dicts(), c.live, "an", c.stats), d.get("best")), d.get("s1_yv"))
    rows.sort(key=lambda r: (r["start_time"], r["player"]))
    c.s1 = rows
    rid_ = lambda r: f's1-w{r["week"]}-{r["player_id"]}-{r["market"]}'
    for r in rows:
        s1_index(c, rid_(r), r, "s1")
    open_ = [r for r in rows if r["result"] == "pending" and not c.started(r["start_time"])]
    for r in open_:
        c.board.append({"src": "S1", "r": r, "open": rid_(r), "key": (r["player_id"], r["market"], r["side"], float(r["line"])), "start": r["start_time"], "away": r["away"], "home": r["home"], "name": r["player"], "team": c.team(r),
                        "bet": bet(r["side"], r["line"], r["market"]), "price": P.odds(r["odds"]), "ven": "DraftKings", "p": (r["be"], r["p_mkt"], r["p_model"]),
                        "news": [t for k, t in (("inj_against", "Injury news"), ("depth_against", "Lineup news")) if r.get(k) == "true"]})
    c.records["props"] = {"rec": P.record(tot["W"], tot["L"], tot["P"]), "open": len(open_)}
    lo, hi = ci or (None, None)
    luck = "That range still includes break-even, so luck is not ruled out." if lo is not None and lo <= 0 <= hi else ""
    body = (f'<p class="lead"><b>{P.record(tot["W"], tot["L"], tot["P"])}</b>, {pct(tot["roi"])} per $1 staked this season{f", 95% range {P.span_text(lo, hi)}" if lo is not None else ""}. {luck}</p>'
            f'<p class="cap">Won {share(tot["win"])}, needed {share(tot["be"])}. {P.signed(tot["units"], 2)} units on {tot["n"]} graded picks, 1 unit each. The range resamples whole weeks.</p>')
    if rows:
        body += P.table(["Player", "Bet", "Game", "Kickoff (ET)", "DraftKings", "Result"],
                        [[esc(r["player"]), bet(r["side"], r["line"], r["market"]), f'{esc(r["away"])} at {esc(r["home"])}', when(r["start_time"]), P.odds(r["odds"]),
                          P.result(r["result"], c.started(r["start_time"]), r.get("an_game_id") in c.final) + (f' {float(r["actual"]):g}' if num(r.get("actual")) is not None else "")] for r in reversed(rows)], 4)
    else:
        body += P.empty("No pick is recorded yet. The rule runs when someone starts it by hand.")
    out = plain("Player props", "Rule S1 bets a prop when four signals agree. Graded at DraftKings' price.", [UNVAL, P.badge("Frozen rules")], body)

    quiet, runs = "", d["runs"]
    if runs.height:
        gs = runs.filter(pl.col("week") == str(c.week)).sort("run_utc", descending=True).unique("an_game_id", keep="first").sort("start_time").to_dicts()
        have = {(r["away"], r["home"]) for r in rows if r["week"] == c.week}
        no = [g for g in gs if (g["away"], g["home"]) not in have]
        quiet = "<p>No prop met all four signals in " + ", ".join(f'{esc(g["away"])} at {esc(g["home"])}' for g in no) + ".</p>" if no else ""
    ref = D.REF
    more = P.section("How a pick is made", f'<div class="prose"><p>Rule S1 bets a prop when four signals agree. The rules are frozen and it is graded at DraftKings&rsquo; price.</p><p>Until kickoff a pick can change with the next run. Backtests found the model\'s extreme probabilities land near 50%, so long gaps are weaker than they look. '
                     f'The last five games are context, not an input to the rule.</p>{quiet}</div>')
    more += P.section("What this record can and cannot say", '<div class="say">' + P.meter("Graded bets", tot["n"], D.PASS_N) + P.meter("Weeks with a result", wks, D.PASS_WEEKS)
                      + f'<p class="cap">Season test: at least {D.PASS_N} bets in at least {D.PASS_WEEKS} weeks, and a range entirely above break-even. This page does not decide that. The range resamples whole weeks.</p>'
                      + f'<p class="cap">2025, same rule: {P.record(ref["w"], ref["l"])}, {pct(ref["roi"])}, range {pct(ref["lo"], 0)} to {pct(ref["hi"], 0)}.</p></div>')
    if pa.height:
        wk = int(pa["week"].max())
        off = {(r["player_id"], r["market"], r["side"], r["week"]) for r in rows}
        pr = D.with_why(pa.filter(pl.col("week") == wk).sort("start_time", "player").to_dicts(), c.live, "parlay", c.stats)
        same = sum((r["player_id"], r["market"], r["side"], r["week"]) in off for r in pr)
        more += P.section("S1 on ParlayAPI lines", f'<p class="lead">{len(pr)} picks in week {wk}. {same} are also official S1 picks.</p>'
                          + P.more(f"Show the {len(pr)} picks", by_game(pr, lambda g: s1_rows(c, g, "s1pa"), c)),
                          f"<p>Same rule, scored on ParlayAPI's DraftKings and FanDuel lines since week 5. The books-disagree vote compares those two books only.</p><p>{P.record(pt['W'], pt['L'], pt['P'])}, {P.signed(pt['units'], 2)} units. Kept apart and never pooled with official S1.</p>",
                          "sepr", "parlay")
    if rec.height:
        g = lambda k, f: [(f(m), x) for (m,), x in sorted(rec.group_by(k), key=lambda kv: kv[0][0])]
        fl = [("Injury news against", rec.filter(pl.col("inj_against") == "true")), ("Depth chart against", rec.filter(pl.col("depth_against") == "true")),
              ("No news against", rec.filter(pl.col("inj_against") != "true", pl.col("depth_against") != "true")), ("Not recorded (before Oct 3)", rec.filter(pl.col("inj_against").is_null()))]
        more += P.section("Record by group", group_table(g("market", lambda m: MARKET.get(m, m)), "Prop") + group_table([x for x in fl if x[1].height], "News flag")
                          + group_table(g("side", lambda s: s.capitalize()), "Side") + group_table(g("week", lambda w: f"Week {w}"), "Week"),
                          "<p>The tick on each bar is break-even for the prices taken. Pushes and voids take no units.</p><p>News flags are descriptive. S1 still records flagged picks; dropping them would be a new rule that needs its own test.</p>")
    return out + about("Rules, other records and sources", more + P.appendix(s1_appendix(c)))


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
    title, line, tags = "Spreads", "For each game our rating picks a side, then finds the best number for it. The edge is how many points better that number is than our own line.", [UNVAL, P.badge("Record only")]
    if not runs.height:
        return plain(title, line, tags, P.empty("No runs yet. An S1 run, started by hand, records the week's games."))
    g = rec.filter(pl.col("result_ats").is_in(["W", "L", "P"])) if rec.height else rec
    by = []
    for lb in ("Bet Now", "Wait", "Monitor", "No Value"):
        x = g.filter(pl.col("label") == lb)
        w, l, p = (int((x["result_ats"] == k).sum()) for k in ("W", "L", "P"))
        clv = x["clv"].cast(pl.Float64).drop_nulls()
        by.append({"lab": lb, "w": w, "l": l, "p": p, "n": w + l, "u": float(x["units"].cast(pl.Float64).sum()), "clv": float(clv.mean()) if clv.len() else None})
    bn = by[0]
    cl_ = Pt.cell([{"game": r["game_id"], "result": r["result_ats"], "profit": float(r["units"]), "stake": 1.0} for r in g.filter(pl.col("label") == "Bet Now", pl.col("result_ats") != "P").iter_rows(named=True)]) if g.height else Pt.cell([])
    wk = int(runs["week"].cast(pl.Int64).max())
    bnw = g.filter(pl.col("label") == "Bet Now")["week"].n_unique()
    p100 = lambda v, k=0: None if v is None else round(v * 100, k)
    eq, got = [], 0.0
    for r in g.filter(pl.col("label") == "Bet Now").sort("start_time", "game_id").iter_rows(named=True) if g.height else ():
        got += float(r["units"])
        eq.append([int(r["week"]), f'{r["side"]} {P.minus(D.fmt_line(D.side_view(r["best_line"], r["side_is_home"] in (True, "true"))))}, {r["away"]} at {r["home"]}', round(float(r["units"]), 2), round(got, 2), F.FIX.get(r["side"], r["side"]), r["result_ats"]])
    c.ats = {"W": bn["w"], "L": bn["l"], "P": bn["p"], "units": round(bn["u"], 2), "roi": p100(cl_["roi"], 1), "lo": p100(cl_["lo"]), "hi": p100(cl_["hi"]), "weeks": bnw, "eq": eq,
             "labs": [[b["lab"], b["w"], b["l"], round(b["u"], 2), b["p"], None if b["clv"] is None else round(b["clv"], 2)] for b in by]}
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
    c.spreads = latest
    rows = [ats_row(c, r, graded.get(r["game_id"])) for r in latest]
    past = [x for x, r in zip(rows, latest) if c.started(r["start_time"])]
    counts = {lb: sum(r["label"] == lb and not c.started(r["start_time"]) for r in latest) for lb in D.LABEL_ORDER}
    legend = '<ul class="labs">' + "".join(f'<li>{lab(k)}<b>{counts[k]}</b><span>{esc(D.LABEL_MEANS[k])}</span></li>' for k in D.LABEL_ORDER if counts[k] or k != D.YV_NO_LINE) + "</ul>"
    cols = ["Side", "Label", "Game", "Kickoff (ET)", "Price", "Edge", "Result"]
    body = (f'''<p class="lead"><b>{P.record(bn["w"], bn["l"], bn["p"])}</b> on Bet Now games, {pct(cl_["roi"])} per $1 staked this season{f", 95% range {P.span_text(cl_['lo'], cl_['hi'])}" if cl_["lo"] is not None else ""}.</p>'''
            + P.table(cols, rows, 4))
    more = P.section("What the labels mean", legend, "<p>Labels follow rules written before the season. They are tracker records, not recommendations.</p>")
    if past:
        more += P.section("Games already started this week", P.table(cols, past, 4))
    more += P.section("Record by label", P.table(["Label", "Record", "Units", "Beat the close by"], [[lab(b["lab"]) + (P.badge("n<30", "thin") if b["n"] < 30 else ""), P.record(b["w"], b["l"], b["p"]), P.signed(b["u"], 2), P.signed(b["clv"], 2) + " pts" if b["clv"] is not None else "–"] for b in by], 1, "", ["dim" if b["n"] < 30 else "" for b in by]),
                      "<p>At the recorded best number and price, official five-book tracker, against nflverse's closing spread. No Value games are graded for reference only.</p>")
    more += P.section("The season test", '<div class="say">' + P.meter("Bet Now games graded", bn["n"] + bn["p"], 30) + P.meter("Weeks", bnw, 10) + '<p class="cap">The season-end test uses Bet Now games only. In the backtest the rating does not beat closing spreads, 2022 to 2025.</p></div>')
    c.records["ats"] = {"rec": P.record(bn["w"], bn["l"], bn["p"]), "open": sum(1 for r in latest if not c.started(r["start_time"]) and r["label"] in ("Bet Now", "Wait", "Monitor"))}
    more += P.appendix(f'<ul class="why"><li>Every number is from the side our rating backs: −3 means it gives three points. Labels use the best number at your venues ({esc(D.YV_VENUES)}). A game\'s details show the official five-book number. Latest run {when(cur["run_utc"].max())} ET.</li>'
                       "<li>Expected closing-line value is the part of the edge the line has moved toward the rating by kickoff in the past: 0.235 times the edge. The rating does not beat closing spreads (2022 to 2025 backtest); its case is closing-line value from opening lines (2008 to 2024).</li>"
                       f'<li>Your-venues labels apply the same rules at the best number at {esc(D.YV_VENUES)}, at −120 or cheaper with $10 behind it.</li><li>Rules: {link("docs/ats_live_rules.md", "live rules")}, {link("docs/your_venues_rules.md", "your venues")}, {link("docs/ats_declaration.md", "declaration")}.</li></ul>')
    return plain(title, line, tags, body) + about("Rules, the season test and sources", more)


def ats_row(c: Ctx, r: dict, g: dict | None) -> list[str]:
    """One game as table cells, with its details panel, search entry and place on the board."""
    st, h, fair, best, cons = c.started(r["start_time"]), r["_h"], r["_fair"], r["_best"], r["_cons"]
    rid = f'ats-{r["game_id"]}'
    od = num(r.get("best_odds"))
    res = (g or {}).get("result_ats")
    state = P.result(res if res in ("W", "L", "P") else None, True) if st else ""
    gap = num(r.get("gap"))
    title = f'{r["side"]} {D.fmt_line(best) if best is not None else ""}'.strip()
    row = [f'<button type="button" class="tx" data-open="{esc(rid)}">{esc(title)}</button>' + (P.badge("QB news", "warn") if r.get("qb_note") else ""), lab(r["label"]), f'{esc(r["away"])} at {esc(r["home"])}', when(r["start_time"]),
           f'{P.odds(od)} {esc(r.get("best_book") or "")}' if best is not None else "–", f"{P.signed(gap, 1)} pts" if gap is not None and best is not None else "–", state or P.result(None, False)]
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
        c.board.append({"src": "ATS", "r": r, "open": rid, "key": (r["game_id"], "spread"), "start": r["start_time"], "away": r["away"], "home": r["home"], "name": title, "team": "", "bet": "spread, " + lab(r["label"]),
                        "price": P.odds(od), "ven": r.get("best_book"), "news": ["QB news"] if r.get("qb_note") else []})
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


# ------------------------------------------------------------------------------------------------ board: an index of sides already recorded

SRC = {"S1": ("Player props", "S1"), "Mix": ("Props mix", "Mix"), "ATS": ("Spreads", "Spread"), "Outliers": ("Outliers", "Outlier")}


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
        if not w[0] + w[1]:
            continue
        roi = f'<td><b>{pct(x["roi"])}</b><small>{P.span_text(x["lo"], x["hi"]) if x.get("lo") is not None else "too few"}</small></td>' if x else "<td>–<small></small></td>"
        out += f'<tr><th scope="row"><a href="#{tab}">{nm}</a>{f"<small>{w[2]} push</small>" if len(w) > 2 and w[2] else ""}</th><td class="n">{w[0]}</td><td class="n">{w[1]}</td><td class="n">{f"{w[0] / (w[0] + w[1]):.3f}".lstrip("0")}</td>{roi}</tr>'
    if not out:
        return P.section("Standings", P.empty("No bet is graded yet."), sid="stand")
    return ('<section class="sec" id="stand"><div class="sh"><h2>Standings</h2></div><table class="lg"><thead><tr><th scope="col">Tracker</th><th scope="col">W</th><th scope="col">L</th><th scope="col">Pct</th><th scope="col">Per $1</th></tr></thead>'
            f'<tbody>{out}</tbody></table><p class="cap">Season to date. The small figures are 95% ranges that resample whole games. If a range runs from minus to plus, luck is not ruled out. A tracker needs more than .500 because prices are not even.</p></section>')


def board(c: Ctx) -> str:
    m: dict[tuple, dict] = {}
    for b in sorted(c.board, key=lambda b: b["src"] != "Mix"):       # the mix entry carries the best price, so it leads when S1 has the same side
        if b["key"] in m:
            m[b["key"]]["srcs"].append(b["src"])
            m[b["key"]]["news"] = m[b["key"]]["news"] + b["news"]
        else:
            m[b["key"]] = {**b, "srcs": [b["src"]]}
    rows = sorted(m.values(), key=lambda b: (b["start"], b["away"], "ATS" not in b["srcs"], -((b["p"][2] - b["p"][0]) if b.get("p") else 0)))
    c.records["board"] = {"rec": "", "open": len(rows)}
    title, line = "This week", "NFL bets our trackers recorded for upcoming games. None is proven to make money."
    if rows:
        body = P.table(["Pick", "Bet", "Game", "Kickoff (ET)", "Best price", "Price needs", "Model", "Recorded by"],
                       [[esc(b["name"]) + "".join(P.badge(t, "warn") for t in b["news"]), b["bet"], f'{esc(b["away"])} at {esc(b["home"])}', when(b["start"]), f'{b["price"]} {esc(b["ven"] or "")}', share(b["p"][0], 1) if b.get("p") else "–", share(b["p"][2], 1) if b.get("p") else "–",
                         ", ".join(SRC[k][0] for k in b["srcs"])] for b in rows], 4)
    else:
        body = P.empty("No tracker has a side for a game still to come. Runs are started by hand before each game window. The records are in the tabs.")
    note = P.section("How to read this page", "<div class=\"prose\"><p>This page adds no picks. It lists what each tracker's own rule already recorded. <b>Player props</b> is the four-signal rule S1, <b>Props mix</b> is DraftKings' price blended with our simulator, <b>Outliers</b> are prices clear of the rest. Wind, rain and engine paper sides stay on their own pages.</p>"
                     "<p><b>Both checks</b> means the props mix rates the side above what its price needs, and so does the median of the other venues. It is arithmetic on two estimates, not a proven edge. Each pick's Props mix details give the worst price at which that is still true.</p></div>")
    if any(b.get("p") and "Mix" in b["srcs"] for b in rows):
        note += P.section("Every open prop against its price", board_lead(c, rows), "<p>Each dot is one prop from the props mix, placed by the weaker of its two checks.</p>")
    return plain(title, line, [UNVAL], body) + about("How to read this page, and every tracker's record", note + standings(c))

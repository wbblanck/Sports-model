"""Assemble the dashboard: one self-contained document with every tab, the stylesheet, the script and the font inlined. No network call is made
by the page, and nothing here writes a tracker record."""
from __future__ import annotations

import base64
import datetime as dt
import json
import traceback
from pathlib import Path

import polars as pl

from nflbet import dashboard as D
from nflbet.props import live as Lv
from nflbet.site import field as F
from nflbet.site import parts as P
from nflbet.site import tabs as T
from nflbet.ui import settle as Sl

ASSETS = Path(__file__).parent / "assets"
TITLE = "NFL betting research"
ABOUT = "NFL sides recorded by our betting models, measured against the price each needs, with every model's full record. Unvalidated research, not advice."

# id, name, group, one line for search. The board is built last because the other tabs fill it.
TABS = [("board", "This week", "", "Sides for games still to come"),
        ("props", "Player props", "Live trackers", "Rule S1"), ("ats", "Spreads", "Live trackers", "Against the spread"), ("mix", "Props mix", "Live trackers", "DraftKings blended with the simulator"),
        ("outliers", "Outliers", "Live trackers", "One price clear of the rest"), ("weather", "Weather totals", "Live trackers", "Wind and rain unders"),
        ("engine", "Engine", "Models", "Paper fills and Test M"), ("tabpfn", "TabPFN", "Models", "Forecasts only"),
        ("proptypes", "Prop types", "Across trackers", "Record by kind of prop"), ("agreement", "Agreement", "Across trackers", "Where trackers agree"), ("trends", "Trends", "Across trackers", "Every record over time")]
# old links and section names keep working
ALIAS = {"s1": "props", "week": "props", "weekly": "props", "parlay": "props", "pa": "props", "spreads": "ats", "openers": "ats", "propsmix": "mix", "simulator": "mix", "tab-engine": "engine", "forecasts": "tabpfn",
         "wind": "weather", "totals": "weather", "agree": "agreement", "agreeheat": "agreement", "types": "proptypes", "history": "trends", "home": "board"}


def pane(c: T.Ctx, tid: str, name: str) -> str:
    try:
        body = getattr(T, tid)(c)
    except Exception as e:  # noqa: BLE001 - one unreadable source must not take the page down
        traceback.print_exc()
        print(f"tab {tid} could not be built: {type(e).__name__}: {e}")
        body = P.head(name, "", [T.UNVAL]) + P.empty(f"This tab could not be built from the saved files ({P.esc(type(e).__name__)}). The other tabs are unaffected, and the "
                                                    '<a href="classic.html">previous dashboard</a> may still show it.')
        c.records.setdefault(tid, {"rec": "–", "open": 0})
    return f'<section class="pane" id="{tid}" data-tab="{tid}" aria-label="{P.esc(name)}"{"" if tid == "board" else " hidden"}>{body}</section>'


def updates(data: dict, now: dt.datetime) -> str:
    pg = data.get("pages") or {}
    stamp = lambda t: T.when(t.strftime("%Y-%m-%dT%H:%M:%SZ")) + " ET"
    dk = f'DraftKings and FanDuel prices come from the tracker pull at {stamp(pg["snap_at"])}.' if pg.get("snap_at") else "No DraftKings or FanDuel pull is saved."
    return (f'<p>Built {stamp(now)}. Nothing on the page updates by itself.</p>'
            f'<p>Novig, Polymarket US and Kalshi were read when it was built, for {pg.get("n", 0)} open props mix picks. {dk} Records and grades use each pick\'s own run, not these prices.</p>'
            + (f"<p>{D.settle_note(pg.get('settle'))}</p>" if pg.get("settle") else "")
            + f'<p><a href="{D.ACTIONS}">Refresh now</a> opens the Refresh all job: new prices, trackers, grades and a rebuilt page. Recent runs took from 6 minutes to nearly 2 hours. '
            f'<a href="{D.REDRAW}">Redraw only</a> rebuilds the page from data already saved.</p><p>For either: sign in to GitHub, press Run workflow, then reload this page when the run is done.</p>'
            '<p><a class="btn" href="classic.html">Open the previous dashboard</a></p>')


def html(data: dict, now: dt.datetime) -> str:
    c = T.Ctx(data, now)
    built = {t: pane(c, t, n) for t, n, *_ in TABS if t != "board"}
    built["board"] = pane(c, "board", "This week")
    nav, grp = "", None
    for t, n, g, _ in TABS:
        if g != grp:
            nav += ("</ul>" if grp is not None else "") + (f"<h2>{g}</h2>" if g else "") + "<ul>"
            grp = g
        r = c.records.get(t, {})
        tag = f'<small>{P.esc(r["tag"])}</small>' if r.get("tag") and r.get("rec") not in (None, "", "–") else ""
        nav += (f'<li><a href="#{t}" data-to="{t}"><span>{n}</span><span class="nr">{r.get("rec") or (str(r["open"]) + " open" if r.get("open") else "")}{tag}</span></a></li>')
        c.search.append({"t": n, "s": "Page", "h": f"#{t}"})
    nav += "</ul>"
    up = sorted({(b["start"], b["away"], b["home"]) for b in c.board})
    nxt = (f'<span>Next kickoff <b>{P.esc(up[0][1])} at {P.esc(up[0][2])}</b>, {T.short(up[0][0])} <em class="ko" data-ko="{T.iso(up[0][0])}"></em></span>' if up else "")
    stamp = now.strftime("%Y-%m-%dT%H:%M:%SZ")
    status = f'<span>Built <b>{T.short(stamp)} ET</b> <em data-ago="{stamp}"></em></span>{nxt}'
    seen, find = set(), []
    for s in c.search:
        if (s["t"], s["s"]) not in seen:
            seen.add((s["t"], s["s"]))
            find.append(s)
    blob = lambda x: json.dumps(x, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
    b64 = lambda f: base64.b64encode((ASSETS / f).read_bytes()).decode()
    font = b64("line-sans.woff2")
    css = f'@font-face{{font-family:"Line Sans";src:url(data:font/woff2;base64,{font}) format("woff2");font-weight:400 800;font-stretch:75% 125%;font-display:block}}@font-face{{font-family:"Saira XCond";src:url(data:font/woff2;base64,{b64("saira-xcond.woff2")}) format("woff2");font-weight:800;font-display:block}}:root{{--teams:url(data:image/webp;base64,{b64("teams.webp")})}}' + (ASSETS / "site.css").read_text() + (ASSETS / "field.css").read_text()
    icon = "data:image/svg+xml," + "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='6' fill='%231c5a35'/%3E%3Cpath d='M20 0v32' stroke='%23ffd60a' stroke-width='4'/%3E%3Cpath d='M4 16h11' stroke='%23fff' stroke-width='5'/%3E%3C/svg%3E"
    return (f'<!doctype html><html lang="en" data-theme="dark"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="robots" content="noindex">'
            f'<title>{TITLE}</title><meta name="description" content="{ABOUT}"><meta name="color-scheme" content="light dark"><link rel="icon" href="{icon}"><style>{css}</style>'
            '<script>try{var t=localStorage.getItem("theme");document.documentElement.dataset.theme=t==="light"||t==="auto"&&matchMedia("(prefers-color-scheme:light)").matches?"light":"dark";if(localStorage.getItem("calm")==="1")document.documentElement.dataset.calm="1"}catch(e){}document.documentElement.classList.add("js")</script></head><body>'
            '<a class="skip" href="#main">Skip to content</a><noscript><p class="alert">JavaScript is off, so every page is shown one after another and picks do not open. The full tables are below.</p></noscript>'
            f'<nav class="rail" id="rail" aria-label="Trackers"><a class="brand" href="#board"><i aria-hidden="true"></i>{TITLE}</a>{nav}<p class="stand">Unvalidated research.<br>Not a recommendation.</p></nav>'
            f'<div class="page"><header class="top"><div class="status">{status}</div><div class="acts">'
            '<button type="button" class="btn" data-search aria-keyshortcuts="/">Search <kbd>/</kbd></button>'
            f'<div class="pop"><button type="button" class="btn" data-pop aria-expanded="false" aria-controls="menu">Settings</button><div class="menu" id="menu" hidden>'
            '<div class="mrow"><span>Theme</span><div class="seg" role="group" aria-label="Theme"><button type="button" data-theme-set="dark">Night</button><button type="button" data-theme-set="light">Day</button><button type="button" data-theme-set="auto">Auto</button></div></div>'
            '<div class="mrow"><span>Motion</span><div class="seg" role="group" aria-label="Motion"><button type="button" data-calm="0">On</button><button type="button" data-calm="1">Calm</button></div></div>'
            f'<h2>How this page updates</h2>{updates(data, now)}</div></div><a class="btn pri" href="{D.ACTIONS}">Refresh now</a></div></header>'
            f'<main id="main" tabindex="-1">{"".join(built[t] for t, *_ in TABS)}</main><footer class="foot">Unvalidated trackers. Every page records what a rule or model selected; none is a recommendation.</footer></div>'
            '<div class="dock"><button type="button" data-step="-1" aria-label="Previous page"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg></button>'
            '<button type="button" class="here" data-rail aria-haspopup="dialog"><b></b><small></small></button><button type="button" data-step="1" aria-label="Next page"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7"/></svg></button></div>'
            '<dialog class="sheet" id="drawer" aria-label="Pick details"><div class="dh"><button type="button" class="btn" data-share aria-live="polite">Copy link</button><button type="button" class="btn" data-close>Close</button></div><div class="dbody"></div></dialog>'
            '<dialog class="sheet nav" id="navs" aria-label="Pages"><div class="dh"><b>Pages</b><button type="button" class="btn" data-close>Close</button></div><div class="dbody"></div></dialog>'
            '<dialog class="find" id="find" aria-label="Search"><div class="fh"><input type="search" placeholder="Player, team, game or page" autocomplete="off" spellcheck="false" aria-controls="hits" aria-label="Search"><button type="button" class="btn" data-close>Close</button></div><ul id="hits" role="listbox" aria-label="Results"></ul></dialog>'
            f'<div class="tip" id="tip" hidden></div>{"".join(c.templates)}'
            f'<script type="application/json" id="find-data">{blob(find)}</script><script type="application/json" id="alias">{blob(ALIAS)}</script>'
            f'<script>{(ASSETS / "site.js").read_text()}</script></body></html>')


def build_site(out_dir: Path, now: dt.datetime | None = None, fetch: bool = True) -> Path:
    """Write index.html (this dashboard) and classic.html (the previous one, from the same data)."""
    now = now or Lv.now_utc()
    data = D.load()
    rows, snap_at, settled = pl.DataFrame(), None, None
    if fetch:
        settled = Sl.apply(data, D.SEASON, now=now)         # grade finished games' pending picks in memory (display only)
        if not settled["ok"]:
            print(f"grading at build unavailable: {settled['error']}")
        try:
            rows, snap_at = D.live_quotes(data, now)
        except Exception as e:  # noqa: BLE001 - the page still builds from the records
            print(f"live prices unavailable: {type(e).__name__}: {e}")
        try:
            import nflreadpy as nr
            data["pbp"] = nr.load_pbp([D.SEASON]).select(F.PBP)      # draws how graded picks played out; without it those charts are left off
        except Exception as e:  # noqa: BLE001 - the page still builds from the records
            print(f"play-by-play unavailable: {type(e).__name__}: {e}")
    data["mix_now"] = rows
    data["pages"] = {"refreshed": now, "snap_at": snap_at, "n": rows.height, "actions": D.ACTIONS, "settle": settled}
    return write(out_dir, data, now)


def write(out_dir: Path, data: dict, now: dt.datetime) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "index.html"
    try:
        (out_dir / "classic.html").write_text(D.page(D.build(data, now)))
    except Exception as e:  # noqa: BLE001 - the new page does not depend on the old one
        print(f"previous dashboard not built: {type(e).__name__}: {e}")
    out.write_text(html(data, now))
    (out_dir / ".nojekyll").write_text("")
    print(f"pages: {out} ({data['mix_now'].height if data.get('mix_now') is not None else 0} open picks priced live)")
    return out

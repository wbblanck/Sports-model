"""Assemble the dashboard: one document with every tab, the stylesheets, the scripts and the font inlined, and beside it the player photos in photos/, the team and sportsbook marks in logos.css,
the forecasts of All models in models.js and the retro game in retro.js.
The page asks no other site for anything, and nothing here writes a tracker record."""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import json
import re
import shutil
import traceback
from pathlib import Path

import polars as pl

from nflbet import dashboard as D
from nflbet.props import live as Lv
from nflbet.site import field as F
from nflbet.site import grid as G
from nflbet.site import more as M
from nflbet.site import parts as P
from nflbet.site import tabs as T
from nflbet.site import trade as X
from nflbet.site import ui as U
from nflbet.ui import settle as Sl

ASSETS = Path(__file__).parent / "assets"
TITLE = "NFL betting research"
ABOUT = "NFL sides recorded by our betting models, measured against the price each needs, with every model's full record. Unvalidated research, not advice."

# id, name, group, one line for search. The board is built last because the other tabs fill it.
TABS = [("board", "This week", "", "Sides for games still to come"),
        ("props", "Player props", "Live trackers", "Rule S1"), ("ats", "Spreads", "Live trackers", "Against the spread"), ("mix", "Props mix", "Live trackers", "DraftKings blended with the simulator"),
        ("outliers", "Outliers", "Live trackers", "One price clear of the rest"), ("weather", "Weather totals", "Live trackers", "Wind and rain unders"),
        ("engine", "Engine", "Models", "Paper fills and Test M"), ("tabpfn", "TabPFN", "Models", "Forecasts only"), ("allmodels", "All models", "Models", "Every model's forecast for each player prop"),
        ("simulator", "Simulator", "Models", "The game simulator's forecasts and how far off it has been"),
        ("proptypes", "Prop types", "Across trackers", "Record by kind of prop"), ("agreement", "Agreement", "Across trackers", "Where trackers agree"), ("backtests", "Backtests", "Across trackers", "2026 beside 2024-25, and the four paper rules"), ("trends", "Trends", "Across trackers", "Every record over time")]
HOME = ("board", "props", "ats")
MORE = tuple(t for t, _ in U.MORE)
# old links and section names keep working
ALIAS = {"s1": "props", "week": "props", "weekly": "props", "parlay": "props", "pa": "props", "spreads": "ats", "openers": "ats", "propsmix": "mix", "sim": "simulator", "gamesim": "simulator", "tab-engine": "engine", "forecasts": "tabpfn", "models": "allmodels", "markethawk": "allmodels",
         "wind": "weather", "totals": "weather", "agree": "agreement", "agreeheat": "agreement", "types": "proptypes", "backtest": "backtests", "audit": "backtests", "history": "trends", "home": "board"}


def pane(c: T.Ctx, tid: str, name: str) -> str:
    try:
        body = getattr(M if tid in MORE else T, tid)(c)
    except Exception as e:  # noqa: BLE001 - one unreadable source must not take the page down
        traceback.print_exc()
        print(f"tab {tid} could not be built: {type(e).__name__}: {e}")
        body = (lambda text: U.page(tid, "", U.note(text)) if tid in MORE else P.head(name, "", [T.UNVAL]) + P.empty(text))(f"This tab could not be built from the saved files ({P.esc(type(e).__name__)}). The other tabs are unaffected, and the "
                                                    '<a href="classic.html">previous dashboard</a> may still show it.')
        c.records.setdefault(tid, {"rec": "–", "open": 0})
    return f'<section class="pane" id="{tid}" data-tab="{tid}" aria-label="{P.esc(name)}"{"" if tid == "board" else " hidden"}>{body}</section>'


def updates(data: dict, now: dt.datetime) -> str:
    pg = data.get("pages") or {}
    stamp = lambda t: T.when(t.strftime("%Y-%m-%dT%H:%M:%SZ")) + " ET"
    dk = f'DraftKings and FanDuel prices come from the tracker pull at {stamp(pg["snap_at"])}.' if pg.get("snap_at") else "No DraftKings or FanDuel pull is saved."
    return (f'<p>Built {stamp(now)}, <span data-ago="{now:%Y-%m-%dT%H:%M:%SZ}"></span>. Nothing on the page updates by itself.</p>'
            f'<p>Novig, Polymarket US and Kalshi were read when it was built, for {pg.get("n", 0)} open props mix picks. {dk} Records and grades use each pick\'s own run, not these prices.</p>'
            + (f"<p>{D.settle_note(pg.get('settle'))}</p>" if pg.get("settle") else "")
            + '<p>Refresh now opens the Refresh all job: new prices, trackers, grades and a rebuilt page. Recent runs took from 6 minutes to nearly 2 hours. '
            f'<a href="{D.REDRAW}">Redraw only</a> rebuilds the page from data already saved.</p><p>For either: sign in to GitHub, press Run workflow, then reload this page when the run is done.</p>'
            f'<a class="pb" href="{D.ACTIONS}">Refresh now</a><p><a href="classic.html">Open the previous dashboard</a></p>')


def photographed(h: str, ph: dict[str, str]) -> str:
    """Put each player's small photo in the rows that asked for one; where there is none, his team's mark."""
    def one(m):
        f = ph.get(m[2])
        if not f:
            return f'<i class="tl {m[1]}" aria-hidden="true"></i>'
        src = f"photos/{f}" if "." in f else f"photos/s/{f}.webp"
        big = ";background-size:149% auto;background-position:50% 40%" if "." in f else ""
        return f'<i class="tl k {m[1]}" aria-hidden="true"><i style="background-image:url({src}){big}"></i></i>'
    return re.sub(r'<i class="tl k (\w*)" aria-hidden="true"><i data-ph="([^"]+)"></i></i>', one, h)


def drawn(c: T.Ctx) -> dict:
    """The data behind This week and Player props. If it cannot be put together, those pages keep their plain tables."""
    try:
        return X.payload(c)
    except Exception as e:  # noqa: BLE001 - the plain tables are already on the page
        traceback.print_exc()
        print(f"This week and Player props stay as plain tables: {type(e).__name__}: {e}")
        return {}


def html(data: dict, now: dt.datetime) -> str:
    c = T.Ctx(data, now)
    built = {t: pane(c, t, n) for t, n, *_ in TABS if t != "board"}
    built["board"] = pane(c, "board", "This week")
    data_ = drawn(c)
    built = {t: photographed(h, data_.get("ph", {})) for t, h in built.items()}
    c.d["week_files"] = {w: photographed(h, data_.get("ph", {})) for w, h in (c.d.get("week_files") or {}).items()}
    if lists := c.d.get("pair_file"):
        lists["h"] = [photographed(h, data_.get("ph", {})) for h in lists["h"]]
    # "home": the pages always in the bar. The rest are listed on More, each with its record.
    link = lambda t, n: f'<a href="#{t}" data-to="{t}">{n}</a>'
    home = "".join(link(t, n) for t, n, *_ in TABS if t in HOME) + link("more", "More")
    rest = ""
    for t, n, *_ in TABS:
        r = c.records.get(t, {})
        c.search.append({"t": n, "s": "Page", "h": f"#{t}"})
        if t not in HOME:
            tag = f' {P.esc(r["tag"])}' if r.get("tag") and r.get("rec") not in (None, "", "–") else ""
            rest += f'<li><a href="#{t}"><span>{n}</span><span>{r.get("rec") or (str(r["open"]) + " open" if r.get("open") else "")}{tag}</span></a></li>'
    seen, find = set(), []
    for s in c.search:
        if (s["t"], s["s"]) not in seen:
            seen.add((s["t"], s["s"]))
            find.append(s)
    blob = lambda x: json.dumps(x, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
    b64 = lambda f: base64.b64encode((ASSETS / f).read_bytes()).decode()
    text = lambda f: (ASSETS / f).read_text()
    css = (f'@font-face{{font-family:"Hanken Grotesk";src:url(data:font/woff2;base64,{b64("hanken.woff2")}) format("woff2");font-weight:400 800;font-display:block}}'
           f'@font-face{{font-family:"Field Numerals";src:url(data:font/woff2;base64,{b64("field-numerals.woff2")}) format("woff2");font-display:block}}'
           + text("base.css"))
    # the marks are a file of their own, the same from one build to the next: a browser keeps it, so a rebuilt page does not send them again
    marks = f'<link rel="stylesheet" href="logos.css?v={hashlib.sha256((ASSETS / "logos.css").read_bytes()).hexdigest()[:8]}">'
    look = text("site.css") + text("trade.css") + text("charts.css") + text("bowl.css") + text("more.css") + text("glass.css")
    icon = "data:image/svg+xml," + "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='6' fill='%2310141a'/%3E%3Cpath d='M4 11h24' stroke='%23ffd60a' stroke-width='3'/%3E%3Cpath d='M4 25h8v-5h8v-6h8' fill='none' stroke='%2321c07a' stroke-width='4'/%3E%3C/svg%3E"
    fade = lambda i, v, a: f'<linearGradient id="{i}" x1="0" x2="0" y1="0" y2="1"><stop stop-color="var(--{v})" stop-opacity="{a}"/><stop offset="1" stop-color="var(--{v})" stop-opacity="0"/></linearGradient>'
    return (f'<!doctype html><html lang="en" data-theme="dark"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><meta name="robots" content="noindex">'
            f'<title>{TITLE}</title><meta name="description" content="{ABOUT}"><meta name="color-scheme" content="dark light"><link rel="icon" href="{icon}"><style>{css}</style>{marks}<style>{look}</style>'
            '<script>try{var t=localStorage.getItem("theme");document.documentElement.dataset.theme=t==="light"||t==="auto"&&matchMedia("(prefers-color-scheme:light)").matches?"light":"dark";if(localStorage.getItem("calm")==="1")document.documentElement.dataset.calm="1"}catch(e){}document.documentElement.classList.add("js")</script></head><body>'
            '<a class="skip" href="#main">Skip to content</a><noscript><p>JavaScript is off, so every page is shown one after another and picks do not open. The full tables are below.</p></noscript>'
            f'<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs>{fade("sg", "up", ".5")}{fade("sr", "dn", ".5")}{fade("sn", "ring", ".3")}</defs></svg>'
            f'<nav class="bar" aria-label="Pages">{home}<button type="button" data-search aria-keyshortcuts="/">Search</button><div id="note"></div><a class="pb" href="{D.ACTIONS}">Refresh now</a></nav>'
            f'<main id="main" tabindex="-1"><div id="app" class="ui" hidden></div><div class="old"><div class="page">{"".join(built[t] for t in HOME)}</div></div><div class="ui eight">{"".join(built[t] for t in MORE)}</div>'
            f'<section class="more" id="more" aria-label="More" hidden><h1 tabindex="-1">More</h1><ul>{rest}</ul><button type="button" class="ln" data-search>Search players, teams and games</button>'
            '<h2>Settings</h2><div class="set"><span>Theme</span><div role="group" aria-label="Theme"><button type="button" data-theme-set="dark">Night</button><button type="button" data-theme-set="light">Day</button><button type="button" data-theme-set="auto">Auto</button></div></div>'
            '<div class="set"><span>Motion</span><div role="group" aria-label="Motion"><button type="button" data-calm="0">On</button><button type="button" data-calm="1">Calm</button></div></div>'
            f'<h2>How this page updates</h2>{updates(data, now)}</section></main><footer class="foot">Unvalidated trackers. Every page records what a rule or model selected; none is a recommendation.</footer><nav class="tabs" aria-label="Pages">{home}<i class="lens" aria-hidden="true" hidden></i></nav>'
            '<div class="old"><dialog class="sheet" id="drawer" aria-label="Pick details"><div class="dh"><button type="button" class="btn" data-share aria-live="polite">Copy link</button><button type="button" class="btn" data-close>Close</button></div><div class="dbody"></div></dialog>'
            '<dialog class="find" id="find" aria-label="Search"><div class="fh"><input type="search" placeholder="Player, team, game or page" autocomplete="off" spellcheck="false" aria-controls="hits" aria-label="Search"><button type="button" class="btn" data-close>Close</button></div><ul id="hits" role="listbox" aria-label="Results"></ul></dialog>'
            f'<div class="tip" id="tip" hidden></div></div>{photographed("".join(c.templates), data_.get("ph", {}))}'
            f'<script type="application/json" id="find-data">{blob(find)}</script><script type="application/json" id="alias">{blob(ALIAS)}</script><script type="application/json" id="trade-data">{blob(data_)}</script>'
            f'<script>{text("bowl.js")}</script><script>{text("trade.js")}</script><script>{text("sift.js")}</script><script>{text("more.js")}</script><script>{text("site.js")}</script></body></html>')


BACK = ('<a href="index.html" style="position:fixed;right:16px;bottom:16px;z-index:99;padding:13px 18px;background:#12161b;color:#fff;'
        'font:600 15px system-ui,sans-serif;text-decoration:none;box-shadow:0 0 0 1px #fff">Back to the new dashboard</a>')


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
    data["mix_now"], data["photo_fetch"] = rows, fetch
    data["pages"] = {"refreshed": now, "snap_at": snap_at, "n": rows.height, "actions": D.ACTIONS, "settle": settled}
    return write(out_dir, data, now)


def write(out_dir: Path, data: dict, now: dt.datetime) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / "index.html"
    try:
        (out_dir / "classic.html").write_text(D.page(D.build(data, now)).replace("<body>", "<body>" + BACK, 1))
    except Exception as e:  # noqa: BLE001 - the new page does not depend on the old one
        print(f"previous dashboard not built: {type(e).__name__}: {e}")
    out.write_text(html(data, now))
    for name, src in (data.get("photo_files") or {}).items():
        f = out_dir / "photos" / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(src) if isinstance(src, bytes) else shutil.copyfile(src, f)
    shutil.copyfile(ASSETS / "logos.css", out_dir / "logos.css")
    (out_dir / "models.js").write_text(M.every_model(data))      # read only when All models is opened
    (out_dir / "grid.js").write_text(G.file(M.HAWK | M.SLOW | M.OWN, data))      # read only when Prop types is opened
    for name, script in G.bet_files().items():                                                     # the bets behind a square of it, read when one is tapped
        (out_dir / name).write_text(script)
    for week, rows in (data.get("week_files") or {}).items():                                    # an earlier week's picks, read when that week is chosen
        (out_dir / f"picks-{week}.js").write_text(f'(window.PICKS=window.PICKS||{{}})["{week}"]={json.dumps(rows, ensure_ascii=False).replace("</", "<" + chr(92) + "/")};')
    if (data.get("pair_file") or {}).get("p"):                                                      # each model pair's picks by week, read when a pair is tapped
        (out_dir / "pair-picks.js").write_text("window.PAIRPICKS=" + json.dumps(data["pair_file"], separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/") + ";")
    (out_dir / "retro.js").write_text(M.retro_file(data))        # read only when Simulator is opened
    (out_dir / ".nojekyll").write_text("")
    print(f"pages: {out} ({data['mix_now'].height if data.get('mix_now') is not None else 0} open picks priced live)")
    return out

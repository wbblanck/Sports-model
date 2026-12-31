"""Shared pieces of the dashboard. Every chart here is positioned HTML, so it stays sharp and readable at any width without a script.

Fixed encodings on every tab: the vertical line = break-even, model = solid blue bar, market (vig removed) = hollow ring,
win = check, loss = cross, push or void = hollow. Colour is never the only signal. The rules are in DESIGN.md.
"""
from __future__ import annotations

import html
import json

from nflbet.props import bestprice as Bp

VENUE = {"DraftKings": "DK", "FanDuel": "FD", "Novig": "NV", "Kalshi": "KA", "Polymarket US": "PM", "ProphetX": "PX", "BettorEdge": "BE",
         "Bovada": "BOV", "BetRivers": "BR", "BetMGM": "MGM", "Caesars": "CZR", "Hard Rock": "HR", "Sleeper": "SL", "Underdog": "UD", "PrizePicks": "PP"}
GLYPH = {"W": "✓", "L": "✗", "P": "–", "void": "∅"}
WORD = {"W": "Won", "L": "Lost", "P": "Push", "void": "Void"}
REPO = "https://github.com/wbblanck/Sports-model/blob/main/"


def esc(x) -> str:
    return html.escape(str(x), quote=True)


def num(x) -> float | None:
    try:
        return None if x in (None, "", "None") else float(x)
    except (TypeError, ValueError):
        return None


def minus(s: str) -> str:
    return s.replace("-", "−")


def signed(x: float | None, d: int = 1, suffix: str = "") -> str:
    if x is None:
        return "–"
    if round(x, d) == 0:
        return f"{0:.{d}f}{suffix}"
    return minus(f"{x:+.{d}f}") + suffix


def pct(x: float | None, d: int = 1) -> str:
    """A signed percentage, for returns."""
    return "–" if x is None else signed(x * 100, d, "%")


def share(x: float | None, d: int = 0) -> str:
    """An unsigned percentage, for probabilities and shares."""
    return "–" if x is None else f"{x * 100:.{d}f}%"


def odds(o: float | None) -> str:
    return "–" if o is None else minus(f"{o:+.0f}")


def american(cost: float | None) -> str:
    return "–" if cost is None or not 0 < cost < 1 else odds(Bp.american(cost))


def record(w: int, l: int, p: int = 0) -> str:  # noqa: E741
    return f"{w}–{l}" + (f"–{p}" if p else "")


def venue(name: str | None) -> str:
    n = str(name or "").replace(" (ParlayAPI)", "")
    return f'<abbr class="ven" title="{esc(n)}">{esc(VENUE.get(n, n[:3].upper()))}</abbr>' if n else ""


def badge(text: str, kind: str = "", title: str = "") -> str:
    return f'<span class="badge {kind}"' + (f' title="{esc(title)}"' if title else "") + f">{esc(text)}</span>"


def data_attr(x) -> str:
    return esc(json.dumps(x, separators=(",", ":"), ensure_ascii=False))


# ------------------------------------------------------------------------------------------------ layout

def head(title: str, line: str, badges: list[str]) -> str:
    return (f'<header class="th"><h1>{esc(title)}</h1><div class="bs">{"".join(badges)}</div><p class="dek">{line}</p></header>')


def section(title: str, body: str, note: str = "", cls: str = "", sid: str = "") -> str:
    """A titled section with its caveats directly under the title, never at the foot of the page."""
    if not title:           # the page's opening panel: the page title is its title
        return f'<section class="sec {cls}"' + (f' id="{sid}"' if sid else "") + f">{body}</section>"
    return (f'<section class="sec {cls}"' + (f' id="{sid}"' if sid else "") + f'><div class="sh"><h2>{esc(title)}</h2>'
            + (f'<div class="nt">{note}</div>' if note else "") + f'</div>{body}</section>')


def more(summary: str, body: str, cls: str = "") -> str:
    return f'<details class="more {cls}"><summary>{summary}</summary><div>{body}</div></details>'


def appendix(body: str) -> str:
    return f'<details class="apx"><summary><h2>Runs and sources</h2></summary><div class="apb">{body}</div></details>'


def empty(text: str) -> str:
    return f'<p class="empty">{text}</p>'


# ------------------------------------------------------------------------------------------------ the line
# Every chart made of rows hangs on one vertical line at the same place on every tab: 40% across the track. The line is always the point where a side
# stops losing and starts winning (the price's break-even, the closing number, zero return). Right of it is better, left is worse, and the scale is the
# same in both directions, so `span` is the value at the right edge and -2/3 of it is the value at the left edge.
LINE = 40.0


def at(v: float, span: float) -> float:
    """Horizontal position, in percent of the track, of a value measured from the line."""
    return max(0.0, min(100.0, LINE + v / span * (100 - LINE)))


def axis(span: float, fmt, left: str = "", right: str = "") -> str:
    """Six evenly spaced ticks: -2/3, -1/3, the line, 1/3, 2/3 and the full span."""
    t = [(k * 20, span * (k - 2) / 3) for k in range(6)]
    return ('<span class="axis" aria-hidden="true">' + "".join(f'<span style="left:{x}%"{" class=ln0" if x == 40 else ""}>{fmt(v) if x != 40 else "0"}</span>' for x, v in t)
            + "</span>" + (f'<span class="axw" aria-hidden="true"><span>{esc(left)}</span><span>{esc(right)}</span></span>' if left else ""))


def pts(v: float) -> str:
    return signed(v * 100, 1)


def interval(v: float | None, lo: float | None, hi: float | None, span: float = 0.6, label: str = "Return", fmt=pct) -> str:
    """A value and its 95% range, measured from the line."""
    if v is None:
        return '<span class="tr"></span>'
    dot = f'<i class="pt" style="left:{at(v, span):.2f}%"></i>'
    if lo is None or hi is None:
        return f'<span class="tr" role="img" aria-label="{esc(label)} {fmt(v)}, too few results for a range">{dot}</span>'
    unsure = lo <= 0 <= hi
    cut = (" cl" if lo < -span * 2 / 3 else "") + (" cr" if hi > span else "")
    x0, x1 = at(lo, span), at(hi, span)
    return (f'<span class="tr{" un" if unsure else " up" if lo > 0 else " dn"}{cut}" role="img" aria-label="{esc(label)} {fmt(v)}, 95% range {fmt(lo)} to {fmt(hi)}">'
            f'<i class="rg" style="left:{x0:.2f}%;width:{x1 - x0:.2f}%;--o:{(at(v, span) - x0) / (x1 - x0) * 100 if x1 > x0 else 50:.0f}%"></i>{dot}</span>')


def evidence(rec: str, rec_note: str, cells: list[tuple[str, str, str]], roi=None, span: float = 0.6, foot: str = "", cls: str = "", word: str = "Return per $1 staked") -> str:
    """The record, its return measured from the line, then the numbers that qualify it. roi = (value, lo, hi, caption)."""
    c = "".join(f'<div class="kc"><dt>{esc(k)}</dt><dd>{v}</dd><dd class="s">{s}</dd></div>' for k, v, s in cells)
    iv = '<div class="t"></div>'
    if roi and roi[0] is not None:
        v, lo, hi, cap = roi
        rng = f"95% range {span_text(lo, hi)}" if lo is not None else "Too few results for a range"
        luck = "The interval still includes break-even, so luck is not ruled out. " if lo is not None and lo <= 0 <= hi else ""
        iv = (f'<div class="t"><p class="ivh"><b>{pct(v)}</b><span>{esc(word)}<br>{rng}</span></p>{interval(v, lo, hi, span)}{axis(span, lambda x: pct(x, 0))}'
              f'<p class="cap">{luck}{cap}</p></div>')
    return (f'<div class="ev {cls}"><div class="g"><div class="l"><p class="rec">{rec}</p><p class="s">{rec_note}</p></div>{iv}</div><dl class="ks">{c}</dl>'
            + (f'<div class="evf">{foot}</div>' if foot else "") + "</div>")


def finding(figures: list[tuple[str, str]], body: str, foot: str = "", attr: str = "") -> str:
    """The page's main finding on the dark ground: one or two large figures, the rows they come from, then what qualifies them."""
    f = "".join(f'<div><p class="rec">{v}</p><p class="s">{n}</p></div>' for v, n in figures)
    return f'<div class="ev fo" {attr}><div class="fh2">{f}</div>{body}' + (f'<div class="evf">{foot}</div>' if foot else "") + "</div>"


def meter(k: str, n: int, of: int) -> str:
    """Progress toward a season test's minimum size, in ten segments."""
    on = min(10, int(n / of * 10)) if of else 0
    seg_ = '<i class="on"></i>' * on + "<i></i>" * (10 - on)
    return (f'<div class="mt" role="progressbar" aria-valuemin="0" aria-valuemax="{of}" aria-valuenow="{min(n, of)}" aria-label="{esc(k)}">'
            f'<span>{esc(k)}</span><span class="sg">{seg_}</span><b>{n:,}</b><small>needs {of:,}</small></div>')


def span_text(lo: float, hi: float, fmt=pct) -> str:
    """A 95% range. A bound that would round to 0 keeps a decimal, so it is clear which side of the line it is on."""
    return " to ".join(fmt(x, 1 if abs(x) < 0.005 else 0) for x in (lo, hi))


def forest(rows: list[dict], span: float, unit: str = "bets", fmt=pct, axf=None, left: str = "Losing", right: str = "Winning", label: str = "Return") -> str:
    """One line per record, all measured from the line: name, size, 95% range, value. rows: name, sub, v, lo, hi, thin, cls, tag."""
    out = ""
    for r in rows:
        has = r.get("lo") is not None
        out += (f'<li class="g fr{" dim" if r.get("thin") else ""} {r.get("cls", "")}"><span class="l">{r["name"]}{r.get("tag", "")}<small>{r["sub"]}</small></span>'
                f'<span class="t">{interval(r["v"], r.get("lo"), r.get("hi"), span, label, fmt)}</span>'
                f'<span class="r"><b>{r["txt"][0] if r.get("txt") else fmt(r["v"]) if r["v"] is not None else "–"}</b><small>{(r["txt"][1] if r.get("txt") else span_text(r["lo"], r["hi"], fmt)) if has else "too few " + unit if r["v"] is not None else ""}</small></span></li>')
    return (f'<ul class="rows forest">{out}</ul><div class="g axg"><span class="l"></span><span class="t">{axis(span, axf or (lambda v: pct(v, 0)), left, right)}</span></div>')


# ------------------------------------------------------------------------------------------------ rows and details

EDGE = 0.15          # right edge of the edge track: 15 percentage points better than the price needs


def tag(x: float, up: bool, text: str) -> str:
    """The number beside a mark: outside it, or back at the line when there is no room left on that side."""
    if not up and x < 17:
        return f'<em style="left:{LINE}%">{text}</em>'
    return f'<em style="{f"left:{x:.2f}%" if up else f"right:{100 - x:.2f}%"}">{text}</em>'


def edge(be: float, mk: float, md: float) -> str:
    """The model's and the market's chance of a side, measured from what its price needs. Percentage points."""
    m, k = md - be, mk - be
    x = at(m, EDGE)
    lo, hi = min(LINE, x), max(LINE, x)
    side = "up" if m > 0 else "dn"
    return (f'<span class="tr {side}" role="img" aria-label="Price needs {share(be, 1)}. Model {share(md, 1)}, {pts(m)} points. Market {share(mk, 1)}, {pts(k)} points.">'
            f'<i class="bar" style="left:{lo:.2f}%;width:{hi - lo:.2f}%"></i><i class="mk" style="left:{at(k, EDGE):.2f}%"></i>'
            + tag(max(x, at(k, EDGE)) if m > 0 else min(x, at(k, EDGE)), m > 0, pts(m)) + "</span>")


def edge_axis() -> str:
    return axis(EDGE, lambda v: signed(v * 100, 0), "Below what the price needs", "Above what the price needs")


def legend_probs(be: float, mk: float, md: float) -> str:
    return (f'<dl class="tri"><div><dt><i class="k0"></i>Price needs</dt><dd>{share(be, 1)}</dd></div><div><dt><i class="k1"></i>Market</dt><dd>{share(mk, 1)}</dd></div>'
            f'<div><dt><i class="k2"></i>Model</dt><dd>{share(md, 1)}</dd></div></dl>')


def key(model: str = "Model") -> str:
    return (f'<p class="key"><span><i class="k0"></i>The line: what the price needs to win</span><span><i class="k2"></i>{esc(model)}, points above it</span>'
            f'<span><i class="k1"></i>Market, without the bookmaker&rsquo;s cut</span></p>')


def result(res: str | None, started: bool, final: bool = False) -> str:
    if res in GLYPH:
        return f'<span class="rs {res}"><i aria-hidden="true">{GLYPH[res]}</i>{WORD[res]}</span>'
    return f'<span class="rs wait">{"Awaiting stats" if final else "Kicked off" if started else "Open"}</span>'


def row(rid: str, name: str, team: str, bet: str, price: str, ven: str, track: str, right: str, flags: str = "", data: str = "") -> str:
    """One recorded side. The whole row is a button that opens its details."""
    return (f'<li><button type="button" class="g row" data-open="{esc(rid)}" {data}><span class="l"><span class="nm"><b>{esc(name)}</b><small>{esc(team)}</small></span><span class="bt">{bet}</span>'
            + (f'<span class="fl">{flags}</span>' if flags else "") + f'</span><span class="p"><b>{price}</b>{ven}</span><span class="t">{track}</span><span class="r">{right}</span></button></li>')


def ladder(q: list[tuple[str, float, float | None, bool]], best: str, fair: float | None = None, md: float | None = None) -> str:
    """One line per venue at the exact line: cost per $1 of payout after fees, cheapest first. (venue, cost, dollars, counts)."""
    if not q:
        return ""
    pts = [c for _, c, _, _ in q] + [v for v in (fair, md) if v is not None]
    lo, hi = min(pts) - 0.01, max(pts) + 0.01
    x = lambda v: (v - lo) / (hi - lo) * 100
    marks = ((f'<i class="lf mk" style="left:{x(fair):.2f}%"></i>' if fair is not None else "") + (f'<i class="lf md" style="left:{x(md):.2f}%"></i>' if md is not None else ""))
    out = ""
    for n, c, sz, ok in q:
        cls = "best" if n == best else "" if ok else "thin"
        out += (f'<li class="{cls}"><span class="ln">{esc(n)}</span><span class="lt">{marks}<i class="ld" style="left:{x(c):.2f}%"></i></span><b>{american(c)}</b>'
                f'<span class="lc">needs {share(c, 1)}</span><span class="ls">{"$" + format(float(sz), ",.0f") if num(sz) is not None else ""}</span></li>')
    foot = "Cost after fees, cheapest first. The dollar figure is what is available at that price."
    if any(not ok for *_, ok in q):
        foot += " Hollow venues are listed but do not count: under $10 behind the price, or an empty side."
    return f'<ul class="ladder">{out}</ul><p class="cap">{foot}</p>'


def details(rid: str, meta: str, title: str, bet: str, body: str, img: str = "") -> str:
    head = f'<p class="dm">{meta}</p><h2 tabindex="-1">{esc(title)}</h2><p class="db">{bet}</p>'
    return f'<template id="d-{esc(rid)}">{f"<div class={chr(34)}who1{chr(34)}>{img}<div>{head}</div></div>" if img else head}{body}</template>'


def dl(items: list[tuple[str, str]]) -> str:
    return '<dl class="facts">' + "".join(f"<div><dt>{esc(k)}</dt><dd>{v}</dd></div>" for k, v in items) + "</dl>"


def table(headers: list[str], rows: list[list[str]], left: int = 1, cls: str = "", row_cls: list[str] | None = None, tight: bool = False, cap: int = 0) -> str:
    """A ledger table: the first `left` columns are text, the rest right-aligned figures. On a phone each row stacks into labelled figures, unless it is
    `tight`: a few short columns that are read down, which stay a table and fit the screen. `cap` shows that many rows first, behind a button for the rest."""
    kind = "ft" if tight else "st" if (len(rows) <= 6 and not cap) or cls else "st ln"
    th = "".join(f'<th scope="col" role="columnheader"{" class=l" if i < left else ""}>{h}</th>' for i, h in enumerate(headers))
    tr = "".join(f'<tr role="row" class="{(row_cls or [""] * len(rows))[k]}">' + "".join(f'<td role="cell"{" class=l" if i < left else ""} data-l="{esc(headers[i])}">{c}</td>' for i, c in enumerate(r)) + "</tr>"
                 for k, r in enumerate(rows))
    cut = f' data-cap="{cap}"' if cap and len(rows) > cap + 3 else ""
    return f'<div class="tw {kind}"{cut}><table role="table" class="{cls}"><thead role="rowgroup"><tr role="row">{th}</tr></thead><tbody role="rowgroup">{tr}</tbody></table></div>'


def winbar(win: float | None, be: float | None) -> str:
    if win is None:
        return "–"
    return (f'<span class="wb"><span class="wt"><i style="width:{win * 100:.1f}%"></i>' + (f'<b style="left:{be * 100:.1f}%"></b>' if be is not None else "")
            + f'</span>{share(win)}</span>')


def chart(kind: str, payload, label: str, cls: str = "") -> str:
    """A chart the script draws at the real pixel width. The label is a full text summary for screen readers and for a page without scripts."""
    return f'<figure class="fg {cls}" data-chart="{kind}" data-d="{data_attr(payload)}" role="img" aria-label="{esc(label)}"><noscript>{esc(label)}</noscript></figure>'


def seg(name: str, opts: list[tuple[str, str]], label: str) -> str:
    return (f'<div class="seg" role="group" aria-label="{esc(label)}">'
            + "".join(f'<button type="button" data-f="{esc(name)}" data-v="{esc(v)}" aria-pressed="{"true" if i == 0 else "false"}">{t}</button>' for i, (v, t) in enumerate(opts))
            + "</div>")

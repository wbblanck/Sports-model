"""The pieces of the eleven pages listed under More, in the same look as This week, Player props and Spreads. Everything is plain HTML, so a page reads
without a script; assets/site.js adds the drawn charts, sorting and filters. The rules are in DESIGN.md."""
from __future__ import annotations

import math
import re

from nflbet.site import field as F
from nflbet.site import parts as P

esc, num, pct, signed = P.esc, P.num, P.pct, P.signed
MORE = [("mix", "Props mix"), ("outliers", "Outliers"), ("weather", "Weather totals"), ("engine", "Engine"), ("tabpfn", "TabPFN"), ("allmodels", "All models"), ("simulator", "Simulator"), ("proptypes", "Prop types"), ("agreement", "Agreement"), ("backtests", "Backtests"), ("trends", "Trends")]
GLASS = '<svg width="19" height="19" viewBox="0 0 20 20" aria-hidden="true"><path d="M8.5 1.5a7 7 0 100 14 7 7 0 000-14zM13.7 13.7l5 5" fill="none" stroke="currentColor" stroke-width="2"/></svg>'
RIGHT = '<svg class="cv" width="9" height="16" viewBox="0 0 9 16" aria-hidden="true"><path d="M1 1l7 7-7 7" fill="none" stroke="var(--soft)" stroke-width="2"/></svg>'


def tone(v: float | None) -> str:
    return "s" if not v else "u" if v > 0 else "d"


def val(v: float | None, text: str) -> str:
    """A signed figure in green or red."""
    return f'<b class="{tone(v)}">{text}</b>'


def info(html: str, label: str = "") -> str:
    """A note behind an i. Without a script the note is simply shown."""
    if not html:
        return ""
    name = "" if label else ' aria-label="About this"'
    return f'<div class="un"><button type="button" data-tip aria-expanded="false"{name}>{label}<i aria-hidden="true">i</i></button><div class="tip" hidden>{html}</div></div>'


def page(tid: str, note: str, left: str, right: str = "", below: str = "", top: str = "", apart: bool = True, even: bool = False) -> str:
    """One page: its name, a strip that links the eleven pages, then its panels: `top` across, two side by side, and `below` across (kept apart from the rest when `apart`)."""
    name, here = dict(MORE)[tid], ' aria-current="page"'
    nav = "".join(f'<a href="#{t}"{here if t == tid else ""}>{n}</a>' for t, n in MORE)
    wide = lambda h, cls="": f'<div class="cols {cls}">{h if cls == "apart" else f"<div>{h}</div>"}</div>' if h else ""
    seen: set[str] = set()                                       # each key to the marks is said once, on the panel that needs it first
    once = lambda m: "" if m[0] in seen or seen.add(m[0]) else m[0]
    top, left, right, below = (re.sub(re.escape(KEY) + ".*?</p>", once, h) for h in (top, left, right, below))
    return (f'<div class="hd"><h1 tabindex="-1">{name}</h1><div class="hr"><button type="button" class="fi" data-search aria-label="Search">{GLASS}</button>{info(note, "Unvalidated")}</div></div><nav class="gs mn" aria-label="Pages under More">{nav}</nav>'
            + wide(top, "one1") + f'<div class="cols{" even" if even else "" if right else " one1"}"><div>{left}</div>{f"<div>{right}</div>" if right else ""}</div>' + wide(below, "apart" if apart else "one1"))


def sec(title: str, body: str, note: str = "", side: str = "", sid: str = "") -> str:
    """A titled part of a panel. Its caveats sit behind the i beside the title."""
    return f'<section class="sec"{f" id={chr(34)}{sid}{chr(34)}" if sid else ""}><div class="sh"><div class="h2i"><h2>{esc(title)}</h2>{info(note)}</div>{side}</div>{body}</section>'


def note(text: str, cls: str = "") -> str:
    return f'<p class="nt {cls}">{text}</p>'


def more(summary: str, body: str) -> str:
    return f'<details class="dd"><summary><span>{summary}</span>{RIGHT}</summary><div>{body}</div></details>'


def acc(big: str, line: str, tip: str = "") -> str:
    return f'<div class="acc"><p class="big">{big}</p><div class="rt"><span class="sy">{line}</span>{info(tip)}</div></div>'


def info_row(items: list[tuple[str, str]], tip: str = "") -> str:
    """Two or three headline figures side by side."""
    return '<div class="acc duo">' + "".join(f'<div><p class="big">{v}</p><p class="rt">{k}</p></div>' for v, k in items) + info(tip) + "</div>"


def facts(items: list[tuple[str, str]]) -> str:
    """Up to four figures in one row."""
    return f'<div class="st n{len(items)}">' + "".join(f"<div><span>{esc(k)}</span><b>{v}</b></div>" for k, v in items) + "</div>"


def line(payload: dict, label: str, cls: str = "", name: str = "") -> str:
    """A running total the script draws (TRADE.plot). `name`: what the solid line is (green above zero, red below), when a second line is drawn. p: points, v: bars [from, to, value], e: a second dashed line and en: its name, t: ticks, l: what each point is."""
    key = f'<p class="nt lgd"><span><i class="ud"></i>{esc(name)}</span><span><i class="ds"></i>{esc(payload["en"])}</span></p>' if payload.get("e") else ""
    if payload.get("e"):
        payload["nm"] = name.removeprefix("At ")
    return key + f'<div class="pc {cls}" data-line="{P.data_attr(payload)}" role="img" aria-label="{esc(label)}"><noscript>{esc(label)}</noscript></div>'


def running(games: list[tuple[int, str, float]], unit: str = "u", second: list[float] | None = None, name: str = "") -> dict:
    """Running totals over games in kickoff order, with one bar per week. games: (week, what, profit)."""
    p, cum, wk, l = [[0, 0]], 0.0, [], []
    for i, (w, t, v) in enumerate(games):
        cum += v
        p.append([i + 1, round(cum, 2)])
        l.append([w, t, round(v, 2)])
        if not wk or wk[-1][3] != w:
            wk.append([i, i + 1, v, w])
        else:
            wk[-1][1], wk[-1][2] = i + 1, wk[-1][2] + v
    out = {"p": p, "v": [[a, b, round(v, 2)] for a, b, v, _ in wk], "t": [[0, f"Week {wk[0][3]}"], [len(games), f"Week {wk[-1][3]}"]] if wk else [], "u": unit, "l": l}
    if second:
        s, e = 0.0, [[0, 0]]
        for i, v in enumerate(second):
            s += v
            e.append([i + 1, round(s, 2)])
        out["e"], out["en"] = e, name
    return out


def ticks(lo: float, hi: float, n: int = 5) -> list[float]:
    raw = (hi - lo) / n
    mag = 10 ** math.floor(math.log10(raw))
    step = next(k * mag for k in (1, 2, 5, 10) if raw <= k * mag * 1.0001)
    return [round(i * step, 10) for i in range(math.ceil(lo / step - 1e-9), math.floor(hi / step + 1e-9) + 1)]


KEY = '<p class="nt ky3">'


def key(*items: tuple[str, str]) -> str:
    """What the marks on a chart mean. page() keeps the first of each on a page."""
    return KEY + "".join(f'<span><i class="{c}"></i>{esc(t)}</span>' for c, t in items) + "</p>"


def forest(rows: list[dict], cap: float, unit: str = "bets", fmt=pct, axf=None, zero: str = "") -> str:
    """Is it making money? One row per record. The band is its 95% range, red where that loses and green where it wins, and the square is its return. A pointed end means the range runs on past the scale. rows: name, sub, v, lo, hi, thin, href, cls, txt."""
    vs = [x for r in rows for x in (r["v"], r.get("lo"), r.get("hi")) if x is not None] + [0]
    lo, hi = max(-cap, min(vs)), min(cap, max(vs))
    lo, hi = (lo if lo < 0 else -hi * .12), (hi if hi > 0 else -lo * .12)
    if lo == hi:
        lo, hi = -cap, cap
    x = lambda v: (max(lo, min(hi, v)) - lo) / (hi - lo) * 100
    z, out = x(0), ""
    axf = axf or (lambda v: pct(v, 0))
    for r in rows:
        v, has = r["v"], r.get("lo") is not None
        name = f'<a href="{r["href"]}">{r["name"]}</a>' if r.get("href") else f'<b>{r["name"]}</b>'
        q = x(v) if v is not None else z
        rng = (r["txt"][1] if r.get("txt") else P.span_text(r["lo"], r["hi"], fmt)) if has else f"too few {unit}" if v is not None else ""
        bar = f'<i class="z" style="left:{z:.1f}%"></i>'
        if has:
            l, w = x(r["lo"]), max(.6, x(r["hi"]) - x(r["lo"]))
            within = lambda p: f"{max(0.0, min(100.0, (p - l) / w * 100)):.0f}%"
            bar += f'<i class="rb{" ol" if r["lo"] < lo - 1e-9 else ""}{" or" if r["hi"] > hi + 1e-9 else ""}" style="left:{l:.1f}%;width:{w:.1f}%;--c:{within(z)};--m:{within(q)}"></i>'
        if v is not None:
            bar += f'<i class="sq" style="left:{q:.1f}%"></i>'
        out += (f'<li class="fo {"dim" if r.get("thin") else ""} {r.get("cls", "")}"><span class="n">{name}<span>{r["sub"]}</span></span><span class="bx" aria-hidden="true">{bar}</span>'
                f'<span class="q">{val(None if r.get("thin") else v, r["txt"][0] if r.get("txt") else fmt(v) if v is not None else "–")}<span>{rng}</span></span></li>')
    tk = "".join(f'<span style="left:{x(t):.1f}%">{"0" if abs(t) < 1e-9 else axf(t)}</span>' for t in ticks(lo, hi, 4) if 4 < x(t) < 96)
    ends = (f'<span class="l">{"Worse" if zero else "Loses money"}</span>' if z > 26 else "") + (f'<span class="w">{"Better" if zero else "Makes money"}</span>' if z < 74 else "")
    return (f'<div class="fo foh" style="--z:{z:.1f}%" aria-hidden="true"><span></span><span class="bx">{ends}</span></div><ul class="fos">{out}</ul><div class="fo fox" aria-hidden="true"><span></span><span class="bx">{tk}</span></div>'
            + key(("sq", "Result" if zero else "Return"), ("rb", "Where the true figure likely is (95%)"), ("yl", zero or "Break-even")))


def hist(vals: list[float], step: float, span: float, mean: float, label: str, ends: tuple = ()) -> str:
    """How many values fall in each bin. Red below zero, green above, with the average marked. ends: what the left and right sides mean."""
    n = round(span / step)
    bins = [0] * (2 * n)
    for v in vals:
        bins[max(0, min(2 * n - 1, math.floor(v / step + 1e-9) + n))] += 1
    top = max(bins) or 1
    em = lambda b: "" if not b else f"<em class=mx>{b}</em>" if b == top else f"<em>{b}</em>"
    bars = "".join(f'<i class="{"dn" if i < n else ""}" style="--k:{i};height:{b / top * 100:.1f}%" title="{b} from {pct((i - n) * step)} to {pct((i - n + 1) * step)}">{em(b)}</i>' for i, b in enumerate(bins))
    at = lambda v: (v + span) / (2 * span) * 100
    tk = "".join(f'<span style="left:{at(t):.1f}%">{pct(t, 0) if t else "0"}</span>' for t in ticks(-span * .9, span * .9, 5))
    return (f'<div class="hi" role="img" aria-label="{esc(label)}"><div class="bs">{bars}<s style="left:{at(mean):.1f}%"><b class="{"lf" if at(mean) > 50 or bins.index(top) >= n else ""}">Average {pct(mean)}</b></s></div><div class="ax" aria-hidden="true">{tk}</div><div class="ends" aria-hidden="true">{"".join(f"<span>{e}</span>" for e in ends)}</div></div>')


def bars(rows: list[tuple[str, str, float, str]], label: str = "") -> str:
    """Name, bar from zero, figure, second figure. rows: (name, figure, value, second)."""
    vs = [r[2] for r in rows] + [0]
    lo, hi = min(vs), max(vs)
    x = lambda v: (v - lo) / ((hi - lo) or 1) * 100
    return "".join(f'<div class="kd"><span>{n}</span><i style="--z:{x(0):.1f}%"><i class="{"d" if v < 0 else ""}" style="left:{x(min(0, v)):.1f}%;width:{abs(x(v) - x(0)):.1f}%"></i></i><b>{a}</b><b>{b}</b></div>' for n, a, v, b in rows)


def table(cols: list[str], rows: list[list], left: int = 1, cap: int = 0, cls: str = "", sort: bool = True) -> str:
    """Figures in columns. A heading sorts its column. A cell is text, or (text, number to sort by)."""
    td = lambda i, x: f'<td{" class=l" if i < left else ""}{f" data-v={chr(34)}{x[1]}{chr(34)}" if isinstance(x, tuple) and x[1] is not None else ""}>{x[0] if isinstance(x, tuple) else x}</td>'
    return (f'<div class="tbl {cls}"{f" data-cap={chr(34)}{cap}{chr(34)}" if cap and len(rows) > cap + 3 else ""}><table{" data-sortable" if sort and len(rows) > 2 else ""}><thead><tr>'
            + "".join(f'<th scope="col"{" class=l" if i < left else ""}>{h}</th>' for i, h in enumerate(cols)) + "</tr></thead><tbody>" + "".join("<tr>" + "".join(td(i, x) for i, x in enumerate(r)) + "</tr>" for r in rows) + "</tbody></table></div>")


MARKS = {"pos": '<i aria-hidden="true"> ▲</i>', "neg": '<i aria-hidden="true"> ▼</i>'}


def heat_key(thin: str, ringed: bool = True) -> str:
    """The line under a return chart: its color scale and what its marks mean. One is enough under several charts of a kind."""
    return ('<p class="nt"><span class="hs">Scroll sideways for the rest. </span><span class="key">−30%<i></i>+30%</span> Return on money staked, with the bet count under it. '
            + ("Ringed with an arrow: the whole 95% range is on one side of break-even. " if ringed else "") + f"Dashed: {thin}, too few to read.</p>")


def heat(rows: list[tuple[str, str, list[dict | None]]], cols: list[str], first: str, gcol: int, verdict, thin: str = "", label: str = "", rank: bool = False, tap=None) -> str:
    """Return by row and column. Green is a gain, red a loss, strength follows size up to 30%. An outline means the whole range is on one side of zero.
    gcol: the column with a line before it, or -1. thin: what makes a square too few to read; left out, the caller puts heat_key under its last chart.
    rank: a column's heading orders the rows by it (more.js). Rows of class "roll" are totals and stay on top.
    tap(row, column, square): the attributes of a button that fills the square, or "" where nothing opens."""
    body = top = ""
    for r, (name, cls, cells) in enumerate(rows):
        td = ""
        for i, x in enumerate(cells):
            g = " gc" if i == gcol else ""
            if x is None or not x["n"]:
                td += f'<td class="hx{g}">–</td>'
                continue
            v = verdict(x)
            tip = f'{P.record(x["W"], x["L"])} over {x["games"]} games' + (f', 95% range {pct(x["lo"], 0)} to {pct(x["hi"], 0)}' if x["lo"] is not None else "")
            key = f' data-v="{x["roi"]:.6f}"' if rank else ""
            td += (f'<td class="hc {v}{g}{"" if x["roi"] >= 0 else " neg0"}" style="--h:{min(abs(x["roi"]) / .3, 1) * (0.2 if v == "thin" else 1):.2f}" title="{esc(tip)}"{key}>')
            face_ = f'<b>{pct(x["roi"], 0)}</b>{MARKS.get(v, "")}<span>{x["n"]:,}</span>'
            opens = tap(r, i, x) if tap else ""
            td += (f'<button type="button" {opens}>{face_}</button>' if opens else face_) + "</td>"
        tr = f'<tr class="{cls}"><th scope="row">{name}</th>{td}</tr>'
        if rank and cls == "roll":
            top += tr
        else:
            body += tr
    return (f'<div class="hm tiles{" rank" if rank else ""}" tabindex="0" role="region" aria-label="{esc(label or first + " by prop")}, scrolls sideways"><table><thead><tr><th scope="col">{first}</th>' + "".join(f'<th scope="col"{" class=gc" if i == gcol else ""}>{esc(h)}</th>' for i, h in enumerate(cols))
            + "</tr></thead>" + (f"<tbody>{top}</tbody>" if top else "") + f"<tbody>{body}</tbody></table></div>" + (heat_key(thin) if thin else ""))


def book(name: str | None) -> str:
    """A sportsbook's mark, or its name where there is no mark."""
    n = str(name or "").replace(" (ParlayAPI)", "").replace("Draft Kings", "DraftKings")
    if n in ("DraftKings", "FanDuel", "Novig", "Kalshi", "Polymarket US"):
        return f'<i class="bl {n.replace(" ", "")}" role="img" aria-label="{n}" title="{n}"></i>'
    return f'<span class="s" title="{esc(n)}">{esc(P.VENUE.get(n, n))}</span>' if n else ""


def face(c, pid: str | None, team: str | None, ask: bool = True) -> str:
    """A player's photo on his team's color. page.html puts the photo in once it knows which ones exist; until then, and without one, the team mark stands.
    ask=False: use the photo only if another part of the page has it."""
    t = F.FIX.get(team or "", team or "")
    t = t if t in F.TEAMS else ""
    if not pid:
        return F.tile(t)
    if ask:
        c.pids.add(pid)
    return f'<i class="tl k {t}" aria-hidden="true"><i data-ph="{esc(pid)}"></i></i>'


def pair(a: str, h: str) -> str:
    return f'<span class="two2">{F.tile(a)}{F.tile(h)}</span>'


def stretch(d: float, text: str, label: str, under: str = "") -> str:
    """A bar from the line to beat (yellow, in the middle) to where something stands: green past it, red short of it. d: -1 to 1."""
    d = max(-1.0, min(1.0, d)) * 49
    return f'<span class="gt" role="img" aria-label="{esc(label)}"><em aria-hidden="true">{text}</em><span class="tr"><i class="{"u" if d >= 0 else "d"}" style="left:{min(50, 50 + d):.1f}%;width:{abs(d):.1f}%"></i><i class="z" style="left:50%"></i></span>{f"<em aria-hidden=true>{under}</em>" if under else ""}</span>'


def gap(be: float, p: float, mk: float | None = None, span: float = 0.15) -> str:
    """Does the model beat the price? From the chance the price needs to the chance the model gives."""
    return stretch((p - be) / span, f"<b>{P.share(p, 1)}</b>", f"Model {P.share(p, 1)}, price needs {P.share(be, 1)}" + (f", market {P.share(mk, 1)}" if mk is not None else ""), f"needs {P.share(be, 1)}")


def chip(v: float, text: str, full: float = 0.14) -> str:
    return f'<span class="eg{" d" if v < 0 else ""}" style="--a:{min(.42, .14 + max(0, v) / full * .28):.2f}">{text}</span>'


def pick(img: str, name: str, sub: str, cells: list[str], price: str = "", ven: str = "", chip_: str = "", rid: str = "", flags: str = "", data: str = "") -> str:
    """One recorded side: picture, name, what it is, then its figures in the order of the list's headings. With `rid` the whole row opens its details."""
    a = f'button type="button" data-open="{esc(rid)}"' if rid else "div"
    return (f'<{a} class="pk" {data}>{img}<span class="n"><b>{esc(name)}</b><span class="sb">{sub}{f"<span class={chr(34)}w{chr(34)}>{flags}</span>" if flags else ""}</span></span>'
            + "".join(f'<span class="c">{x}</span>' for x in cells) + (f'<span class="p"><b>{price}</b>{ven}</span>' if price else "") + (f'<span class="e">{chip_}</span>' if chip_ else "") + f'</{"button" if rid else "div"}>')


def listing(rows: str, heads: list[str], cols: str, cap: int = 0, sid: str = "", cls: str = "") -> str:
    """Rows under their headings. cols: the laptop's column widths after the picture and the name."""
    th = f'<div class="pk pkh" aria-hidden="true"><span class="n">{heads[0]}</span>' + "".join(f"<span>{h}</span>" for h in heads[1:]) + "</div>"
    return f'<div class="pks {cls}" style="--c:{cols}"{f" id={chr(34)}{sid}{chr(34)}" if sid else ""}{f" data-cap={chr(34)}{cap}{chr(34)}" if cap else ""}>{th}{rows}</div>'


def outcome(res: str | None, started: bool, final: bool = False) -> str:
    if res in P.WORD:
        return f'<b class="{ {"W": "u", "L": "d"}.get(res, "s")}">{P.WORD[res]}</b>'
    return f'<span class="s">{"Awaiting stats" if final else "Kicked off" if started else "Open"}</span>'


def tabs(name: str, opts: list[tuple[str, str]], label: str) -> str:
    """A row of choices; the first is the default. The choice goes into the address."""
    return f'<div role="group" aria-label="{esc(label)}">' + "".join(f'<button type="button" data-f="{esc(name)}" data-v="{esc(v)}" aria-pressed="{"true" if i == 0 else "false"}">{t}</button>' for i, (v, t) in enumerate(opts)) + "</div>"


def only(name: str, lid: str, opts: list[tuple[str, str]], label: str) -> str:
    """Tabs that keep the rows of list `lid` whose data-k is the tab's value; "all" keeps every row."""
    return f'<div class="vw" data-only="{lid}">{tabs(name, opts, label)}</div>'


def pickone(name: str, label: str, opts: list[tuple[str, str]], attr: str = "", chosen: str = "") -> str:
    return f'<label>{label}<select data-sel="{name}" {attr}>' + "".join(f'<option value="{esc(v)}"{" selected" if v == chosen else ""}>{t}</option>' for v, t in opts) + "</select></label>"


def meter(k: str, n: int, of: int) -> str:
    """Progress toward a test's minimum size."""
    w = min(100, n / of * 100) if of else 0
    return (f'<div class="mt2" role="progressbar" aria-valuemin="0" aria-valuemax="{of}" aria-valuenow="{min(n, of)}" aria-label="{esc(k)}"><span>{esc(k)}</span><i><i style="width:{w:.0f}%"></i></i><b>{n:,} of {of:,}</b></div>')


def why(items: list[str]) -> str:
    return '<ul class="why">' + "".join(f"<li>{x}</li>" for x in items if x) + "</ul>"

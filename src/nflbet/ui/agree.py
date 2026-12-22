"""Agreement tab visuals (docs/agreement_rules.md): cards for open sides flagged by several trackers, an overlap grid,
a label board with CLV bars, and the "does agreement help?" cards. Presentation only: every number comes from the ledger
and summary the Agreement job wrote; nothing here ranks a bet or changes a record.
"""
from __future__ import annotations

from typing import Callable

import polars as pl

from nflbet.ui.cards import _f, am, esc, pct

FLAGS = ("M", "A", "B", "T", "O")
NAME = {"M": "Props mix", "A": "Engine A-1.0", "B": "Engine B-1.1", "T": "TabPFN rule", "O": "Outliers"}
STAT = {"rec": "receptions", "rec_yds": "receiving yards", "rush_yds": "rushing yards", "rush_att": "rush attempts",
        "pass_att": "pass attempts", "pass_yds": "passing yards", "pass_cmp": "completions", "td": "touchdowns",
        "int": "interceptions", "pass_td": "TD passes", "pass_rush_yds": "pass + rush yards",
        "rush_rec_yds": "rush + rec yards", "long_rec": "longest reception", "long_rush": "longest rush", "long_cmp": "longest completion"}
CLV_SCALE = 0.06          # a CLV bar is full at +/-6 points
CAP = 200                 # cards on the page


def one_per_prop(rows: list[dict]) -> list[dict]:
    """One card per game, player, stat and side: the first row in the given order (outliers, then most flags), with the other lines
    listed on it as `alts`. The engines take several lines of one prop, and those copies used to fill most of the cards."""
    out: dict[tuple, dict] = {}
    for r in rows:
        k = (r["game"], r["kickoff"], r["player"], r["market"], r["side"])
        if k in out:
            out[k]["alts"].append(r)
        else:
            out[k] = dict(r, alts=[])
    return list(out.values())


def alt_lines(r: dict) -> str:
    alts = sorted(r.get("alts") or [], key=lambda a: float(a["line"]))
    if not alts:
        return ""
    txt = ", ".join(f'{float(a["line"]):g} ({"+".join(f for f in FLAGS if _f(a.get(f"cost_{f}")) is not None)}'
                    + (f' {RES[a["result"]][1]}' if a.get("result") in RES else "") + ')' for a in alts)
    return f'<details class="altl"><summary>{len(alts)} more line{"s" if len(alts) != 1 else ""} of this prop</summary><p>{esc(txt)}</p></details>'


def chip(f: str, text: str = "") -> str:
    return f'<span class="fl fl-{f}{"" if text else " bare"}" title="{esc(NAME[f])}"><b>{f}</b>{esc(text)}</span>'


def label_chips(label: str) -> str:
    return "".join(chip(f) for f in label.split("+"))


def pips(n: int) -> str:
    return ('<span class="pips" role="img" aria-label="%d of 5 trackers">' % n
            + "".join(f'<i class="{"on" if i < n else ""}"></i>' for i in range(5)) + "</span>")


def price_tiles(r: dict) -> str:
    entries = [(f, _f(r.get(f"cost_{f}")), r.get(f"venue_{f}")) for f in FLAGS]
    entries = [e for e in entries if e[1] is not None]
    low = min((c for _, c, _ in entries), default=None)
    out = ""
    for f, c, v in entries:
        out += (f'<div class="pt fl-{f}{" best" if c == low and len(entries) > 1 else ""}"><span class="ptk">{chip(f)}</span>'
                f'<span class="ptv">{esc(am(c))}</span><span class="pts">{esc(v or "")}</span></div>')
    return f'<div class="ptiles">{out}</div>'


RES = {"win": ("win", "✓ win", "Correct: the side won"), "loss": ("loss", "✗ loss", "Incorrect: the side lost"),
       "push": ("idle", "– push", "The stat landed on the line"), "void": ("idle", "∅ void", "The player did not play")}


def status_chip(r: dict, upcoming: bool) -> str:
    """Upcoming (not kicked off), the graded result (check mark for a winning side, X for a losing one), or Awaiting stats."""
    if upcoming:
        return '<span class="chip idle" title="The game has not kicked off">Upcoming</span>'
    k = r.get("result")
    if k in RES:
        cls, text, tip = RES[k]
        return f'<span class="chip {cls}" title="{esc(tip)}">{text}</span>'
    return '<span class="chip idle" title="Kicked off; graded once nflverse posts the player stats">Awaiting stats</span>'


def agree_card(r: dict, fmt_dt: Callable[[str], str], upcoming: bool = True) -> str:
    n = int(r["n_src"])
    flags = [f for f in FLAGS if _f(r.get(f"cost_{f}")) is not None]
    stat = STAT.get(r["market"], r["market"])
    opp = (r.get("opp") or "").split("+") if r.get("opp") else []
    warn = (f'<p class="aopp"><span class="chip warn">Other side</span> {" ".join(chip(f) for f in opp)} took the opposite side</p>') if opp else ""
    costs = [c for c in (_f(r.get(f"cost_{f}")) for f in flags) if c is not None]
    spread = (max(costs) - min(costs)) * 100 if costs else 0.0
    ko = str(r["kickoff"])
    return (
        f'<article class="ocard acard{" has-o" if "O" in flags else ""}" data-o="{1 if "O" in flags else 0}" data-n="{n}" '
        f'data-opp="{1 if opp else 0}" data-mm="{1 if "O" not in flags else 0}" data-f="{" ".join(flags)}" data-start="{esc(ko)}" '
        f'data-up="{1 if upcoming else 0}">'
        f'<header><span class="kind">{esc(stat)}</span>{status_chip(r, upcoming)}{pips(n)}</header>'
        f'<h4>{esc(r["player"])}</h4>'
        f'<p class="ogame"><b class="aside {"ov" if r["side"] == "Over" else "un"}">{esc(r["side"])} {_f(r["line"]):g}</b> · {esc(str(r["game"]).replace("|", " v "))}</p>'
        f'<div class="aflags">{"".join(chip(f, " " + NAME[f]) for f in flags)}</div>'
        + price_tiles(r) + warn + alt_lines(r) +
        f'<footer><span>Kickoff {esc(fmt_dt(ko))} ET</span>'
        + (f'<span>actual {_f(r.get("y")):g}</span>' if not upcoming and _f(r.get("y")) is not None else f'<span>entry spread {spread:.1f}c</span>')
        + '</footer></article>')


def overlap(rows: list[dict]) -> str:
    """5x5 grid: how many open sides each pair of trackers flagged together (diagonal: all sides that tracker flagged)."""
    cnt = {(a, b): 0 for a in FLAGS for b in FLAGS}
    for r in rows:
        fl = [f for f in FLAGS if _f(r.get(f"cost_{f}")) is not None]
        for a in fl:
            for b in fl:
                cnt[(a, b)] += 1
    mx = max([v for (a, b), v in cnt.items() if a != b] + [1])
    head = "<span></span>" + "".join(f'<span class="oh">{chip(f)}</span>' for f in FLAGS)
    body = ""
    for a in FLAGS:
        body += f'<span class="oh">{chip(a)}</span>'
        for b in FLAGS:
            v = cnt[(a, b)]
            if a == b:
                body += f'<span class="oc diag" title="{esc(NAME[a])}: {v} sides">{v:,}</span>'
            else:
                body += (f'<span class="oc" style="--a:{v / mx:.3f}" title="{esc(NAME[a])} and {esc(NAME[b])}: {v} sides">{v:,}</span>')
    return (f'<div class="card ovl"><h3>Who agrees with whom</h3><div class="ogridm" role="img" '
            f'aria-label="Open sides flagged together by each pair of trackers">{head}{body}</div>'
            '<p class="note">Diagonal: sides that tracker flagged. Darker cell: more open sides flagged by both.</p></div>')


def overview(cur: pl.DataFrame, fmt_dt: Callable[[str], str], fin: pl.DataFrame | None = None) -> str:
    """Cards for the upcoming sides (`cur`, kickoff still ahead) and the finished ones (`fin`, graded or awaiting stats), with the
    tiles and overlap grid for the upcoming sides."""
    def typed(d):
        return d.with_columns(pl.col("n_src").cast(pl.Int64), pl.col("line").cast(pl.Float64)).to_dicts() if d is not None and d.height else []
    rows, frows = typed(cur), typed(fin)
    if not rows and not frows:
        return ""
    rows.sort(key=lambda r: (0 if _f(r.get("cost_O")) is not None else 1, -r["n_src"], r["kickoff"]))
    # finished sides: newest game first (the page keeps only CAP cards, and oldest-first dropped the current week's engine sides),
    # then outliers first and most flags within a game. Two stable passes: flags first, then kickoff newest first.
    frows.sort(key=lambda r: (0 if _f(r.get("cost_O")) is not None else 1, -r["n_src"]))
    frows.sort(key=lambda r: r["kickoff"], reverse=True)
    tiles = ""
    if rows:
        n_o = sum(1 for r in rows if _f(r.get("cost_O")) is not None)
        n3 = sum(1 for r in rows if r["n_src"] >= 3)
        n_opp = sum(1 for r in rows if r.get("opp"))
        tiles = ('<div class="otiles">'
                 f'<div class="otile"><span class="k">Upcoming sides, 2+ flags</span><span class="v">{len(rows):,}</span></div>'
                 f'<div class="otile glow"><span class="k">Also outliers</span><span class="v">{n_o:,}</span></div>'
                 f'<div class="otile"><span class="k">3+ flags</span><span class="v">{n3:,}</span></div>'
                 f'<div class="otile"><span class="k">Other side taken too</span><span class="v">{n_opp:,}</span></div></div>') + overlap(rows)
    flt = [("all", "All"), ("o", "Also outlier"), ("mm", "Models only"), ("n3", "3+ flags"), ("opp", "Other side taken")]
    chips = ('<div class="filters" role="group" aria-label="Agreement filter">'
             + "".join(f'<button type="button" data-ag="{k}" aria-pressed="{"true" if k == "all" else "false"}">{t}</button>' for k, t in flt) + "</div>")
    games = ('<div class="filters" role="group" aria-label="Game status"><span class="aflt-l">Games</span>'
             + "".join(f'<button type="button" data-agup="{k}" aria-pressed="{"true" if k == "all" else "false"}">{t}</button>'
                       for k, t in (("all", "All"), ("up", "Upcoming only"), ("fin", "Finished only"))) + "</div>")
    tog = ('<div class="filters aflt" role="group" aria-label="Show sides flagged by every selected tracker">'
           '<span class="aflt-l">Trackers</span>'
           + "".join(f'<button type="button" class="fl fl-{f}" data-fl="{f}" aria-pressed="false" title="{esc(NAME[f])}"><b>{f}</b>{esc(NAME[f])}</button>' for f in FLAGS)
           + '<button type="button" id="aclear" class="aclear" hidden>Clear</button></div>')
    sorter = ('<label class="osort">Sort <select id="asort"><option value="rank">Outliers first</option><option value="n">Most flags</option>'
              '<option value="start">Kickoff</option></select></label>')
    n_up, n_fin = len(rows), len(frows)
    rows, frows = one_per_prop(rows), one_per_prop(frows)
    shown, fshown = rows[:CAP], frows[:CAP]
    cards = "".join(agree_card(r, fmt_dt) for r in shown) + "".join(agree_card(r, fmt_dt, upcoming=False) for r in fshown)
    bits = ([f"{len(shown):,} of {len(rows):,} upcoming props"] if len(rows) > CAP else []) \
        + ([f"{len(fshown):,} of {len(frows):,} finished props (newest games first)"] if len(frows) > CAP else [])
    note = f'<p class="note">Showing {"; ".join(bits)}.</p>' if bits else ""
    if n_up + n_fin > len(rows) + len(frows):
        note = (f'<p class="note">One card per prop: {n_up + n_fin:,} sides are on {len(rows) + len(frows):,} cards. The filters and the check marks use the '
                'line shown; the other lines of the same prop are listed inside its card.</p>') + note
    return (tiles + f'<div class="octl">{chips}{sorter}<span class="tcount" id="acount" aria-live="polite"></span></div>{games}{tog}'
            f'<div class="ogrid" id="agrid">{cards}</div>{note}')


def clv_bar(v: float | None, n: int) -> str:
    if v is None or not n:
        return '<span class="muted">no close</span>'
    w = min(abs(v) / CLV_SCALE, 1.0) * 50
    cls, left = ("pos", 50) if v >= 0 else ("neg", 50 - w)
    return (f'<span class="cb" role="img" aria-label="{esc(pct(v, 1, True))} on {n} sides"><span class="cbt"><i class="{cls}" '
            f'style="left:{left:.1f}%;width:{w:.1f}%"></i><b></b></span><span class="cbv">{esc(pct(v, 1, True))}</span>'
            f'<span class="cbn">n={n}</span></span>')


def label_board(labels: list[dict], with_close: int, rows: int) -> str:
    if not labels:
        return ""
    mx = max(r["n"] for r in labels)
    cover = with_close / rows if rows else 0.0
    head = (f'<div class="otiles"><div class="otile"><span class="k">Sides</span><span class="v">{rows:,}</span></div>'
            f'<div class="otile"><span class="k">With a Pinnacle close</span><span class="v">{with_close:,}</span>'
            f'<span class="s">{pct(cover, 0)} of sides</span></div></div>')
    body = ""
    for r in labels[:30]:
        if any(v["clv_n"] for v in r["legs"].values()):
            legs = "".join(f'<div class="lleg">{chip(f)}{clv_bar(v["clv_mean"], v["clv_n"])}</div>' for f, v in r["legs"].items())
        else:
            legs = '<span class="muted nocl">no close yet</span>'
        graded = r["win"] + r["loss"] + r["push"]
        wl = f'{r["win"]}-{r["loss"]}' + (f'-{r["push"]}' if r["push"] else "") if graded else "–"
        body += (f'<div class="lrow"><div class="llab">{label_chips(r["label"])}</div>'
                 f'<div class="lcnt"><span class="lbar"><i style="width:{r["n"] / mx * 100:.1f}%"></i></span><b>{r["n"]:,}</b></div>'
                 f'<div class="lwl"><b>{esc(wl)}</b><span>{r["void"]} void · {r["pending"]} open</span></div>'
                 f'<div class="llegs">{legs}</div></div>')
    return (head + '<div class="lboard"><div class="lhead"><span>Flagged by</span><span>Sides</span><span>W-L</span>'
            '<span>Mean CLV per flag, rows with a close</span></div>' + body + '</div>')


def prog(n: int, need: int, label: str) -> str:
    w = min(n / need, 1.0) * 100
    return (f'<div class="pg"><span class="pgl">{esc(label)}</span><span class="pgt"><i class="{"ok" if n >= need else ""}" '
            f'style="width:{w:.0f}%"></i></span><span class="pgv">{n:,} / {need}</span></div>')


def compare_cards(comp: dict, min_arm: int, min_weeks: int) -> str:
    out = ""
    for name, r in comp.items():
        ref, kind = r["ref"], r["kind"]
        who = chip(ref) + (' <span class="with">with another model</span>' if kind == "model" and ref != "O" else
                           ' <span class="with">with outliers</span>' if kind == "O" else ' <span class="with">with a model</span>')
        ok = r["eligible"]
        out += (f'<article class="ccard{" ready" if ok else ""}"><header><span class="cwho">{who}</span>'
                f'<span class="chip {"win" if ok else "idle"}">{"enough rows" if ok else "too few rows"}</span></header>'
                f'<div class="cbars"><div><span class="cbk">Agree</span>{clv_bar(r["agree_clv"], r["agree_n"])}</div>'
                f'<div><span class="cbk">Alone</span>{clv_bar(r["alone_clv"], r["alone_n"])}</div></div>'
                + prog(r["agree_n"], min_arm, "Agree rows") + prog(r["alone_n"], min_arm, "Alone rows")
                + prog(r["agree_weeks"], min_weeks, "Weeks") + '</article>')
    return f'<div class="cgrid">{out}</div>'


CSS = """
.altl{margin:6px 0 0;font-size:13px}.altl summary{cursor:pointer;color:var(--ink2);font-size:13px}.altl p{margin:4px 0 0;font:12.5px var(--mono);color:var(--ink2)}
/* ---- agreement tab */
.fl{display:inline-flex;align-items:center;gap:5px;font:600 12px var(--display);letter-spacing:.05em;text-transform:uppercase;padding:1px 8px 1px 1px;border-radius:999px;
  border:1px solid color-mix(in srgb,var(--fc) 60%,var(--line));background:color-mix(in srgb,var(--fc) 13%,transparent);color:var(--ink);white-space:nowrap}
.fl b{display:inline-grid;place-items:center;width:20px;height:20px;border-radius:50%;background:var(--fc);color:#0b1117;font:700 12px var(--mono)}
.fl.bare{padding-right:1px}
.fl-M{--fc:var(--c4)}.fl-A{--fc:var(--c1)}.fl-B{--fc:var(--c3)}.fl-T{--fc:var(--c5)}.fl-O{--fc:var(--c2)}
.acard.has-o{border-color:color-mix(in srgb,var(--c2) 55%,var(--line));box-shadow:0 0 24px -12px var(--c2)}
.acard.has-o::before{background:linear-gradient(90deg,var(--c2),var(--accent))}
.pips{display:inline-flex;gap:3px}.pips i{width:9px;height:9px;border-radius:50%;background:var(--idle-bg)}.pips i.on{background:var(--c3);box-shadow:0 0 6px var(--c3)}
.aside{font:600 13px var(--mono);padding:1px 7px;border-radius:4px}
.aside.ov{background:color-mix(in srgb,var(--good) 18%,transparent);color:var(--good)}.aside.un{background:color-mix(in srgb,var(--c2) 18%,transparent);color:var(--c2)}
.aflags{display:flex;flex-wrap:wrap;gap:5px}
.aflt{align-items:center;margin-top:8px}.aflt-l{font:600 12px var(--display);letter-spacing:.08em;text-transform:uppercase;color:var(--muted)}
.aflt button.fl{cursor:pointer;font:600 13px var(--display);letter-spacing:.05em;text-transform:uppercase;padding:2px 10px 2px 2px;min-height:30px;
  border:1px solid color-mix(in srgb,var(--fc) 60%,var(--line));background:color-mix(in srgb,var(--fc) 8%,transparent);color:var(--ink)}
.aflt button.fl[aria-pressed="true"]{background:var(--fc);color:#0b1117;border-color:var(--fc);box-shadow:0 0 14px -4px var(--fc)}
.aflt button.fl[aria-pressed="true"] b{background:#0b1117;color:var(--fc)}
.aflt button.fl:hover{border-color:var(--fc)}
.aclear{font:600 12px var(--display);letter-spacing:.06em;text-transform:uppercase;background:none;border:0;color:var(--accent);cursor:pointer;text-decoration:underline;min-height:30px}
.ptiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(88px,1fr));gap:6px}
.pt{display:flex;flex-direction:column;gap:2px;padding:6px 8px;border-radius:8px;background:color-mix(in srgb,var(--fc) 9%,transparent);border:1px solid color-mix(in srgb,var(--fc) 30%,var(--line))}
.pt.best{border-color:var(--fc);box-shadow:0 0 14px -6px var(--fc)}
.ptv{font:600 20px/1.1 var(--mono);font-variant-numeric:tabular-nums}.pts{font:11px var(--mono);color:var(--muted)}
.ptk .fl{padding-right:1px;border:0;background:none}
.aopp{margin:0;font-size:12.5px;color:var(--ink2);display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.acard footer{display:flex;justify-content:space-between;gap:8px}
.ovl h3{margin:0 0 8px}
.subh{margin:18px 0 10px}
.ogridm{display:grid;grid-template-columns:auto repeat(5,minmax(46px,1fr));gap:4px;align-items:center;max-width:520px}
.oh{display:flex;justify-content:center}.oh .fl{padding-right:1px;border:0;background:none}
.oc{display:grid;place-items:center;height:36px;border-radius:6px;font:600 14px var(--mono);font-variant-numeric:tabular-nums;
  background:color-mix(in srgb,var(--c3) calc(var(--a,0) * 70%),var(--idle-bg))}
.oc.diag{background:transparent;border:1px dashed var(--line);color:var(--ink2)}
.lboard{background:var(--surface);border:1px solid var(--line);border-radius:12px;overflow:hidden}
.lhead,.lrow{display:grid;grid-template-columns:minmax(120px,1fr) minmax(120px,1fr) 96px minmax(220px,2fr);gap:12px;align-items:center;padding:10px 16px}
.lhead{font:600 11px var(--display);letter-spacing:.1em;text-transform:uppercase;color:var(--muted);border-bottom:1px solid var(--line);background:var(--raised)}
.lrow{border-bottom:1px solid var(--line)}.lrow:last-child{border-bottom:0}
@media (hover:hover){.lrow:hover{background:color-mix(in srgb,var(--accent) 7%,transparent)}}
.llab{display:flex;flex-wrap:wrap;gap:4px}
.lcnt{display:flex;align-items:center;gap:8px}.lcnt b{font:600 15px var(--mono);min-width:44px;text-align:right}
.lbar{flex:1;height:8px;border-radius:4px;background:var(--idle-bg);overflow:hidden}.lbar i{display:block;height:100%;border-radius:4px;background:linear-gradient(90deg,var(--accent),var(--c3))}
.lwl{display:flex;flex-direction:column}.lwl b{font:600 15px var(--mono)}.lwl span{font:11px var(--mono);color:var(--muted)}
.llegs{display:flex;flex-direction:column;gap:4px}.lleg{display:flex;align-items:center;gap:8px}
.lleg .fl{padding-right:1px;border:0;background:none;flex:none}
.cb{display:inline-flex;align-items:center;gap:8px;flex:1}
.cbt{position:relative;flex:1;min-width:90px;height:9px;border-radius:5px;background:var(--idle-bg)}
.cbt b{position:absolute;left:50%;top:-3px;bottom:-3px;width:2px;background:var(--ink);opacity:.7}
.cbt i{position:absolute;top:0;bottom:0}.cbt i.pos{background:linear-gradient(90deg,var(--c3),var(--good));border-radius:0 5px 5px 0}
.cbt i.neg{background:linear-gradient(90deg,var(--bad),var(--neg));border-radius:5px 0 0 5px}
.cbv{font:600 13px var(--mono);min-width:52px;text-align:right}.cbn{font:11px var(--mono);color:var(--muted);min-width:42px}
.cgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,300px),1fr));gap:14px}
.ccard{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:14px 16px;display:flex;flex-direction:column;gap:10px}
.ccard.ready{border-color:color-mix(in srgb,var(--c3) 60%,var(--line));box-shadow:0 0 22px -10px var(--c3)}
.ccard header{display:flex;justify-content:space-between;align-items:center;gap:8px}
.with{font:600 13px var(--display);letter-spacing:.04em;text-transform:uppercase;color:var(--ink2)}
.cbars{display:flex;flex-direction:column;gap:6px}.cbars>div{display:flex;align-items:center;gap:10px}
.cbk{font:600 11px var(--display);letter-spacing:.1em;text-transform:uppercase;color:var(--muted);width:44px;flex:none}
.pg{display:grid;grid-template-columns:78px 1fr 64px;gap:8px;align-items:center}.pgl{font:12px var(--body);color:var(--ink2)}
.pgt{height:7px;border-radius:4px;background:var(--idle-bg);overflow:hidden}.pgt i{display:block;height:100%;background:var(--muted);border-radius:4px}.pgt i.ok{background:var(--c3)}
.pgv{font:12px var(--mono);color:var(--muted);text-align:right}
@media (max-width:760px){
  .lhead{display:none}.lrow{grid-template-columns:1fr 1fr;gap:8px}.llegs{grid-column:1 / -1}
}
@media (prefers-reduced-motion:no-preference){
  .acard,.ccard{transition:transform .18s ease,box-shadow .18s ease,border-color .18s ease}
  .ccard:hover{transform:translateY(-2px)}
  .oc,.pt{transition:transform .15s ease}.oc:hover,.pt:hover{transform:scale(1.04)}
  .cbt i,.lbar i,.pgt i{animation:fxfill .9s cubic-bezier(.2,.8,.2,1)}
}
"""

JS = r"""
(function(){
  var grid=document.getElementById('agrid');if(!grid)return;
  var cards=[].slice.call(grid.children),btns=document.querySelectorAll('button[data-ag]'),sel=document.getElementById('asort'),cnt=document.getElementById('acount');
  var mode='all',up='all',upb=document.querySelectorAll('button[data-agup]'),rank=cards.slice(),picked=[],tb=document.querySelectorAll('button[data-fl]'),clr=document.getElementById('aclear');
  function has(c){var f=(c.getAttribute('data-f')||'').split(' ');return picked.every(function(x){return f.indexOf(x)>-1})}
  function keep(c){
    if(!has(c))return false;
    if(up==='up'&&c.getAttribute('data-up')!=='1')return false;
    if(up==='fin'&&c.getAttribute('data-up')!=='0')return false;
    if(mode==='o')return c.getAttribute('data-o')==='1';
    if(mode==='mm')return c.getAttribute('data-mm')==='1';
    if(mode==='n3')return parseInt(c.getAttribute('data-n'),10)>=3;
    if(mode==='opp')return c.getAttribute('data-opp')==='1';
    return true}
  function apply(){
    var done=window.fxFlip?fxFlip(grid,'.acard'):null;
    var n=0;cards.forEach(function(c){var ok=keep(c);c.hidden=!ok;if(ok)n++});
    var key=sel.value,list=rank.slice();
    if(key==='n')list.sort(function(a,b){return parseInt(b.getAttribute('data-n'),10)-parseInt(a.getAttribute('data-n'),10)});
    if(key==='start')list.sort(function(a,b){return(a.getAttribute('data-start')||'').localeCompare(b.getAttribute('data-start')||'')});
    list.forEach(function(c){grid.appendChild(c)});
    btns.forEach(function(b){b.setAttribute('aria-pressed',b.getAttribute('data-ag')===mode?'true':'false')});
    upb.forEach(function(b){b.setAttribute('aria-pressed',b.getAttribute('data-agup')===up?'true':'false')});
    tb.forEach(function(b){b.setAttribute('aria-pressed',picked.indexOf(b.getAttribute('data-fl'))>-1?'true':'false')});
    if(clr)clr.hidden=!picked.length;
    cnt.textContent=n+' of '+cards.length+' sides'+(picked.length?' flagged by '+picked.join(' + '):'');
    if(done)done();
  }
  btns.forEach(function(b){b.addEventListener('click',function(){mode=b.getAttribute('data-ag');apply()})});
  upb.forEach(function(b){b.addEventListener('click',function(){up=b.getAttribute('data-agup');apply()})});
  tb.forEach(function(b){b.addEventListener('click',function(){var f=b.getAttribute('data-fl'),i=picked.indexOf(f);if(i>-1)picked.splice(i,1);else picked.push(f);apply()})});
  if(clr)clr.addEventListener('click',function(){picked=[];apply()});
  sel.addEventListener('change',apply);apply();
})();
"""

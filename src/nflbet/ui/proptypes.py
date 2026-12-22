"""Prop types tab: how each tracker did on each kind of prop (presentation only).

Nothing here changes a pick, a rule, a price or a saved record. Every number is recomputed at build time from the files a
tracker already saved, and every cut is descriptive: a per-prop table is a window onto the trackers, not a test (their own
pre-registered tests are judged once, after week 18). A row with few bets says so instead of hiding it.

Per tracker and per prop (and per group: receiving, rushing, passing):
  * bets, wins-losses, profit and ROI at the price that tracker recorded (pushes, voids and open bets take nothing);
  * a 95% range for ROI from a game-clustered bootstrap: games are resampled with replacement, because props in one game
    are correlated and a plain per-bet range would look too sure. Fixed seed, so the page does not shift between builds;
  * closing-line value against Pinnacle's close where one was saved (far less noisy than win or lose), with its bet count.
"""
from __future__ import annotations

import html
from pathlib import Path

import numpy as np
import polars as pl

MIN_BETS = 30                  # same "too few to read" bar the S1 breakdown uses (dashboard.PASS_N)
MIN_GAMES = 5                  # no range from fewer games than this
REPS, SEED = 4000, 11
ROI_AXIS = 0.80                # the range strip shows ROI from -80% to +80%; wider ranges run off the end, with an arrow

MARKETS = ["rec", "rec_yds", "rush_att", "rush_yds", "pass_att", "pass_cmp", "pass_yds", "rush_rec_yds", "pass_rush_yds",
           "td", "pass_td", "int", "long_rec", "long_rush", "long_cmp"]
ENGINE_ALIAS = {"tds": "td", "pass_int": "int"}          # engine registry keys -> the names the Agreement ledger and Outliers use
LABEL = {"rec": "Receptions", "rec_yds": "Receiving yds", "rush_att": "Rush attempts", "rush_yds": "Rush yds",
         "pass_att": "Pass attempts", "pass_cmp": "Completions", "pass_yds": "Passing yds",
         "rush_rec_yds": "Rush + rec yds", "pass_rush_yds": "Pass + rush yds", "td": "Anytime TD",
         "pass_td": "Passing TDs", "int": "Interceptions",
         "long_rec": "Longest reception", "long_rush": "Longest rush", "long_cmp": "Longest completion"}
GROUPS = {"Receiving": ("rec", "rec_yds"), "Rushing": ("rush_att", "rush_yds"), "Passing": ("pass_att", "pass_cmp", "pass_yds")}

# tracker key -> (label, what a "unit" is, one line on where its numbers come from)
TRACKERS = {
    "M": ("Props mix", "units", "1 unit per pick at the DraftKings price recorded with the pick (data/live/mix_record_2026.csv). "
                                "Closing-line value is the pick's expected return at that price if Pinnacle's close is the truth."),
    "S1PA": ("S1 on ParlayAPI lines", "units", "1 unit per pick at the DraftKings price recorded with the pick (s1pa_record_2026.csv), "
                                               "from week 5. From week 9 official S1 uses the same lines, so its picks from then on are the same picks as in the Official S1 row: "
                                               "do not add the two rows together."),
    "S1": ("Official S1", "units", "1 unit per pick (s1_record_2026.csv): week 4 on Action Network lines, weeks 9 on from ParlayAPI's DraftKings and FanDuel lines. "
                                     "Weeks 5 to 8 have no official pick because Action Network stopped serving props after week 4."),
    "A": ("Engine A-1.0 paper fills at Novig", "$", "Profit in dollars per fill on a $10 payout, ROI on the cost (engine_paper/*/fills.csv, weeks 11+). "
                                                "Closing-line value at the fill's own cost, from the Agreement ledger."),
    "A_main": ("Engine A-1.0, main lines only", "$", "The same fills, kept only where the fill is the player's main line for that stat: the Novig line "
                                                 "closest to 50/50 (the Engine tab's definition). Closing-line value as above."),
    "B": ("Engine B live paper fills at Novig", "$", "Same rules and sources as Engine A-1.0. B-1.1, except that pass attempts and passing yards come from "
                                                      "B-1.2 from week 16 on."),
    "B_main": ("Engine B live, main lines only", "$", "The same fills, main lines only (see Engine A-1.0, main lines only)."),
    "B12": ("Engine B-1.2 paper fills at Novig", "$", "Separate paper record for Engine B-1.2 (engine_paper_b12t2/*/fills.csv, from MIN at NE on 2026-12-10), "
                                                      "rules in docs/engine/paper_rules_b12_t2.md. Same $10 fills and 0.03 edge bar as Engine B live above, but not the same weeks: compare them only on weeks both rows cover (listed under each title). Closing-line value against Pinnacle's close, as on the Agreement tab, where a close exists."),
    "B12_main": ("Engine B-1.2, main lines only", "$", "The same B-1.2 fills, main lines only."),
    "T2": ("T-props-2 paper fills at Novig", "$", "Separate paper record for T-props-2 (TabPFN on B-1.2 inputs), all six markets, same rules and games as B-1.2 above "
                                                                            "(docs/engine/paper_rules_b12_t2.md). Closing-line value against Pinnacle's close, as on the Agreement tab, where a close exists."),
    "T2_main": ("T-props-2, main lines only", "$", "The same T-props-2 fills, main lines only."),
    "T": ("TabPFN rule (T-props-1)", "units", "Prop sides the TabPFN rule flagged (pass and rush attempts only), 1 unit at the recorded cost, from the "
                                  "Agreement ledger. TabPFN's forecasts themselves are not bets: see the note below."),
    "O": ("Outliers (props only)", "units", "Prop sides the outliers tracker recorded, 1 unit at the recorded cost, from the Agreement ledger "
                                            "(game lines are not in it). Includes weeks 11-12, which the Agreement tab treats as descriptive."),
}
LEDGER_KEY = {"A": "A", "B": "B", "T": "T", "O": "O"}


def esc(x) -> str:
    return html.escape(str(x), quote=True)


# ---------------------------------------------------------------------------------------------- numbers

def bootstrap(games: np.ndarray, profit: np.ndarray, stake: np.ndarray, reps: int = REPS, seed: int = SEED) -> tuple[float, float] | None:
    """95% range for sum(profit)/sum(stake), resampling whole games. None when under MIN_GAMES games."""
    ids, inv = np.unique(games, return_inverse=True)
    if len(ids) < MIN_GAMES:
        return None
    p = np.bincount(inv, weights=profit, minlength=len(ids))
    s = np.bincount(inv, weights=stake, minlength=len(ids))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(ids), size=(reps, len(ids)))
    den = s[idx].sum(axis=1)
    ok = den > 0
    if not ok.any():
        return None
    r = p[idx].sum(axis=1)[ok] / den[ok]
    return float(np.quantile(r, 0.025)), float(np.quantile(r, 0.975))


def cell(rows: list[dict]) -> dict:
    """Stats for one group of bets. Each row: game, result (W/L/P/void/pending), profit, stake; optional clv (float or None)."""
    graded = [r for r in rows if r["result"] == "W" or r["result"] == "L"]
    out = {"n": len(graded), "W": sum(r["result"] == "W" for r in graded), "L": sum(r["result"] == "L" for r in graded),
           "P": sum(r["result"] == "P" for r in rows), "void": sum(r["result"] == "void" for r in rows),
           "open": sum(r["result"] == "pending" for r in rows), "profit": 0.0, "roi": None, "lo": None, "hi": None,
           "games": len({r["game"] for r in graded}), "clv": None, "clv_n": 0, "clv_lo": None, "clv_hi": None}
    if graded:
        profit = np.array([r["profit"] for r in graded], float)
        stake = np.array([r["stake"] for r in graded], float)
        out["profit"] = float(profit.sum())
        out["roi"] = float(profit.sum() / stake.sum()) if stake.sum() > 0 else None
        rng = bootstrap(np.array([r["game"] for r in graded]), profit, stake)
        if rng and out["roi"] is not None:
            out["lo"], out["hi"] = rng
    c = [r for r in rows if r.get("clv") is not None]
    if c:
        v = np.array([r["clv"] for r in c], float)
        out["clv"], out["clv_n"] = float(v.mean()), len(c)
        rng = bootstrap(np.array([r["game"] for r in c]), v, np.ones(len(c)))
        if rng:
            out["clv_lo"], out["clv_hi"] = rng
    return out


def verdict(c: dict) -> str:
    """'pos' / 'neg' when the whole range sits on one side of zero, 'flat' when it straddles zero, 'thin' when too few bets or
    games to read, 'none' with no bets."""
    if not c["n"]:
        return "none"
    if c["n"] < MIN_BETS or c["lo"] is None:
        return "thin"
    return "pos" if c["lo"] > 0 else "neg" if c["hi"] < 0 else "flat"


# ---------------------------------------------------------------------------------------------- reading the records

def _num(x):
    try:
        return None if x is None else float(x)
    except (TypeError, ValueError):
        return None


def _std_result(r) -> str:
    return {"win": "W", "loss": "L", "push": "P"}.get(r, r)


def mix_rows(rec: pl.DataFrame, clv: pl.DataFrame | None) -> list[dict]:
    if rec is None or not rec.height:
        return []
    cv: dict[tuple, float] = {}
    if clv is not None and clv.height and "source" in clv.columns:         # Pinnacle's close only, first value per pick
        for r in clv.filter(pl.col("source") == "pinnacle").iter_rows(named=True):
            v = _num(r.get("clv_ev"))
            if v is not None:
                cv.setdefault((r["an_game_id"], r["player_id"], r["market"], r["side"]), v)
    out = []
    for r in rec.iter_rows(named=True):
        out.append({"game": r["an_game_id"], "market": r["market"], "result": r["result"], "profit": _num(r.get("units")) or 0.0,
                    "stake": 1.0, "clv": cv.get((r["an_game_id"], r["player_id"], r["market"], r["side"])), "week": r.get("week")})
    return out


def s1_rows(rec: pl.DataFrame) -> list[dict]:
    if rec is None or not rec.height:
        return []
    return [{"game": r["an_game_id"], "market": r["market"], "result": r["result"], "profit": _num(r.get("units")) or 0.0,
             "stake": 1.0, "clv": None, "week": r.get("week")} for r in rec.iter_rows(named=True)]


def fill_rows(fills: pl.DataFrame | None, led: pl.DataFrame | None, engines: tuple = ("A", "B"),
              own_clv: pl.DataFrame | None = None) -> dict[str, list[dict]]:
    """Engine paper fills, per engine. ROI is profit over cost; CLV comes from the Agreement ledger's own leg (engines it has none for show no CLV)."""
    out = {e: [] for e in engines}
    if fills is None or not fills.height:
        return out
    clv: dict[str, dict[tuple, float]] = {e: {} for e in engines}
    if led is not None and led.height:
        for e in engines:
            col = f"clv_{e}"
            if col in led.columns:
                for r in led.filter(pl.col(col).is_not_null()).iter_rows(named=True):
                    clv[e][(int(r["week"]), r["player_id"], r["market"], str(float(r["line"])), str(r["side"]).lower())] = float(r[col])
    if own_clv is not None and own_clv.height:       # engine_paper_b12t2_clv.py: the same Pinnacle close rules, kept outside the ledger
        for r in own_clv.filter(pl.col("clv").is_not_null()).iter_rows(named=True):
            if r["engine"] in clv:
                clv[r["engine"]][(int(float(r["week"])), r["player_id"], r["market"], str(float(r["line"])), str(r["side"]).lower())] = float(r["clv"])
    for r in fills.iter_rows(named=True):
        e = r["engine"]
        if e not in out:
            continue
        res = {"win": "W", "loss": "L"}.get(r["result"], "void" if r["result"] == "void" else "pending")
        key = (int(float(r["week"])), r["player_id"], r["market"], str(float(r["line"])), str(r["side"]).lower())
        out[e].append({"game": r["game_id"], "market": ENGINE_ALIAS.get(r["market"], r["market"]), "result": res, "profit": _num(r.get("profit")) or 0.0,
                       "stake": _num(r.get("cost")) or 0.0, "clv": clv[e].get(key), "week": r["week"]})
    return out


def ledger_rows(led: pl.DataFrame | None, src: str) -> list[dict]:
    """One source's legs from the Agreement ledger: result and profit at that source's own cost, and its CLV."""
    if led is None or not led.height or f"cost_{src}" not in led.columns:
        return []
    out = []
    for r in led.filter(pl.col(f"cost_{src}").is_not_null()).iter_rows(named=True):
        out.append({"game": r["game"], "market": r["market"], "result": _std_result(r["result"]),
                    "profit": _num(r.get(f"profit_{src}")) or 0.0, "stake": 1.0, "clv": _num(r.get(f"clv_{src}")), "week": r["week"]})
    return out


def tracker_rows(data: dict) -> dict[str, list[dict]]:
    led = data.get("agree_led")
    fills = fill_rows(data.get("engine_fills"), led)
    ef = data.get("engine_fills")
    if ef is not None and ef.height and "main" in ef.columns:                 # main-line rows sit next to their engine's all-lines row
        fm = fill_rows(ef.filter(pl.col("main")), led)
    else:
        fm = {"A": [], "B": []}
    new = ("B12", "T2")                                                       # separate paper record (docs/engine/paper_rules_b12_t2.md)
    nf = data.get("engine_fills_b12t2")
    oc = data.get("engine_clv_b12t2")
    nfill = fill_rows(nf, led, new, oc)
    nmain = fill_rows(nf.filter(pl.col("main")), led, new, oc) if nf is not None and nf.height and "main" in nf.columns else {e: [] for e in new}
    return {"M": mix_rows(data.get("mix_rec"), data.get("mix_clv")), "S1PA": s1_rows(data.get("pa_rec")), "S1": s1_rows(data.get("rec")),
            "A": fills["A"], "A_main": fm["A"], "B": fills["B"], "B_main": fm["B"],
            "B12": nfill["B12"], "B12_main": nmain["B12"], "T2": nfill["T2"], "T2_main": nmain["T2"], "T": ledger_rows(led, "T"), "O": ledger_rows(led, "O")}


def breakdown(rows: list[dict]) -> dict:
    """{'all': cell, 'by_market': {market: cell}, 'by_group': {group: cell}} for one tracker."""
    by_m = {m: cell([r for r in rows if r["market"] == m]) for m in MARKETS if any(r["market"] == m for r in rows)}
    for m in sorted({r["market"] for r in rows} - set(MARKETS)):               # a market we have no label for is still shown
        by_m[m] = cell([r for r in rows if r["market"] == m])
    by_g = {g: cell([r for r in rows if r["market"] in ms]) for g, ms in GROUPS.items() if any(r["market"] in ms for r in rows)}
    weeks = sorted({int(float(r["week"])) for r in rows if r.get("week") not in (None, "")})
    return {"all": cell(rows), "by_market": by_m, "by_group": by_g, "weeks": weeks}


# ---------------------------------------------------------------------------------------------- drawing

def pct(x: float | None, d: int = 1, sign: bool = True) -> str:
    if x is None:
        return "–"
    if round(x * 100, d) == 0:                                   # never show "-0%"
        return f"{0:.{d}f}%"
    return f"{x * 100:{'+' if sign else ''}.{d}f}%"


def money(x: float, unit: str) -> str:
    return f"{x:+.2f}" if unit == "units" else f"{'+' if x >= 0 else '−'}${abs(x):,.2f}"


def strip(c: dict) -> str:
    """A range strip: the ROI dot and its 95% range on one shared -80%..+80% axis, zero marked."""
    w, h, pad = 170, 22, 6
    x = lambda v: pad + (max(-ROI_AXIS, min(ROI_AXIS, v)) + ROI_AXIS) / (2 * ROI_AXIS) * (w - 2 * pad)       # noqa: E731
    if c["roi"] is None:
        return '<span class="muted">–</span>'
    v = verdict(c)
    label = f'ROI {pct(c["roi"])}' + (f', 95% range {pct(c["lo"])} to {pct(c["hi"])}' if c["lo"] is not None else ", range not available")
    bar = ""
    if c["lo"] is not None:
        clip_l, clip_r = c["lo"] < -ROI_AXIS, c["hi"] > ROI_AXIS
        bar = (f'<line class="rg" x1="{x(c["lo"]):.1f}" x2="{x(c["hi"]):.1f}" y1="{h / 2}" y2="{h / 2}"/>'
               + ('<path class="rg" d="M%.1f %.1f l4 -4 m-4 4 l4 4"/>' % (pad + 1, h / 2) if clip_l else "")
               + ('<path class="rg" d="M%.1f %.1f l-4 -4 m4 4 l-4 4"/>' % (w - pad - 1, h / 2) if clip_r else ""))
    return (f'<svg class="pt-strip {v}" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{esc(label)}">'
            f'<title>{esc(label)}</title><line class="ax" x1="{x(-ROI_AXIS):.1f}" x2="{x(ROI_AXIS):.1f}" y1="{h / 2}" y2="{h / 2}"/>'
            f'<line class="zero" x1="{x(0):.1f}" x2="{x(0):.1f}" y1="2" y2="{h - 2}"/>{bar}'
            f'<circle class="dot" cx="{x(c["roi"]):.1f}" cy="{h / 2}" r="4.5"/></svg>')


MARK = {"pos": "▲", "neg": "▼", "flat": "", "thin": "", "none": ""}
VWORD = {"pos": "whole range above zero", "neg": "whole range below zero", "flat": "range includes zero",
         "thin": "too few bets to read", "none": "no bets"}


HEAT_AT = 0.30                 # a cell's colour is at full strength at +/-30% ROI


def heat_style(c: dict) -> str:
    """Inline style for one heat-map cell: colour strength follows |ROI| (full at HEAT_AT), and is dimmed when the cell is too
    thin to read, so a big number from a few bets does not glow like a well-measured one."""
    h = min(abs(c["roi"]) / HEAT_AT, 1.0) * (0.35 if verdict(c) == "thin" else 1.0)
    return f'--h:{h:.3f}'


def heat_td(c: dict | None, cls: str = "", unit_word: str = "bets", extra: str = "") -> str:
    """One heat-map cell: ROI big, bet count small, ring + arrow only when the whole 95% range sits on one side of zero."""
    if c is None or not c["n"]:
        return f'<td class="{cls}"><span class="muted">–</span></td>'
    v = verdict(c)
    sign = "up" if c["roi"] >= 0 else "dn"
    txt = (f'{VWORD[v]}; {c["W"]}-{c["L"]}, {c["n"]} {unit_word}, {c["games"]} games, ROI {pct(c["roi"])}'
           + (f', range {pct(c["lo"])} to {pct(c["hi"])}' if c["lo"] is not None else "") + extra)
    return (f'<td class="{cls}"><div class="pt-c heat {sign} {v}" style="{heat_style(c)}" title="{esc(txt)}"><b>{pct(c["roi"], 0)}</b> '
            f'<i>{MARK[v]}</i><small>{c["n"]}</small></div></td>')


def heat_legend(extra: str = "") -> str:
    return ('<div class="pt-scale" aria-hidden="true"><span>−30%</span><i class="bar"></i><span>+30%</span><em>ROI colour strength</em></div>'
            '<p class="note pt-legend"><span class="pt-c heat up ring"><b>+x%</b> <i>▲</i></span> ringed with an arrow: the whole 95% range is on one side of zero · '
            '<span class="pt-c heat dn"><b>−x%</b></span> plain: the range includes zero, so it could be luck · '
            f'<span class="pt-c heat up thin"><b>x%</b></span> faded, dashed: under {MIN_BETS} bets (or under {MIN_GAMES} games), too few to read. '
            'The small number under each ROI is the bet count. Hover a cell for the record and range.' + extra + '</p>')


def matrix(per: dict[str, dict]) -> str:
    cols = [m for m in MARKETS if any(m in b["by_market"] for b in per.values())]
    cols += sorted({m for b in per.values() for m in b["by_market"]} - set(MARKETS))
    gcols = [g for g in GROUPS if any(g in b["by_group"] for b in per.values())]
    head = ("<th scope=\"col\">Tracker</th>" + "".join(f'<th scope="col">{esc(LABEL.get(m, m))}</th>' for m in cols)
            + "".join(f'<th scope="col" class="grp">{esc(g)}</th>' for g in gcols) + '<th scope="col" class="grp">All props</th>')
    rows = []
    for k, b in per.items():
        label = TRACKERS[k][0]
        rows.append(f'<tr><th scope="row">{esc(label)}</th>' + "".join(heat_td(b["by_market"].get(m)) for m in cols)
                    + "".join(heat_td(b["by_group"].get(g), "grp") for g in gcols) + heat_td(b["all"], "grp") + "</tr>")
    return ('<div class="tablewrap"><table class="pt-matrix pt-heat"><thead><tr>' + head + '</tr></thead><tbody>' + "".join(rows) + '</tbody></table></div>'
            + heat_legend(' ROI is profit over money staked, at the price each tracker recorded.'))


def detail(k: str, b: dict, logloss: dict | None = None) -> str:
    label, unit, source = TRACKERS[k]
    ll_head = "<th scope=\"col\">Log loss vs DraftKings</th>" if logloss else ""
    head = ('<th scope="col">Prop</th><th scope="col">Bets</th><th scope="col">Games</th><th scope="col">W-L</th>'
            f'<th scope="col">Profit ({"units" if unit == "units" else "$"})</th><th scope="col">ROI</th>'
            '<th scope="col">95% range for ROI (−80% to +80%)</th><th scope="col">Closing-line value</th>' + ll_head)

    def row(name: str, c: dict, cls: str = "", ll: str = "") -> str:
        v = verdict(c)
        extra = (f' <span class="muted">· {c["open"]} open</span>' if c["open"] else "")
        clv = ("–" if c["clv"] is None else f'{pct(c["clv"])} <span class="muted">({c["clv_n"]})</span>')
        return (f'<tr class="pt-r {v} {cls}"><th scope="row">{esc(name)}</th><td>{c["n"]}</td><td>{c["games"]}</td>'
                f'<td>{c["W"]}-{c["L"]}' + (f'-{c["P"]}' if c["P"] else "") + f'{extra}</td>'
                f'<td>{money(c["profit"], unit) if c["n"] else "–"}</td><td>{pct(c["roi"])}</td><td>{strip(c)}'
                f' <span class="pt-v">{esc(VWORD[v])}</span></td><td>{clv}</td>' + (f'<td>{ll}</td>' if logloss else "") + '</tr>')

    def ll(m: str) -> str:
        x = (logloss or {}).get(m)
        return "–" if x is None else f'{x["d"]:+.3f} <span class="muted">({x["n"]} props)</span>'
    rows = [row(LABEL.get(m, m), c, ll=ll(m)) for m, c in b["by_market"].items()]
    rows += [row(g + " (all)", c, "grp") for g, c in b["by_group"].items()]
    rows.append(row("All props", b["all"], "grp"))
    return (f'<div class="card"><h3>{esc(label)}</h3><p class="note" style="margin-top:2px">'
            + (f'Week{"s" if len(b["weeks"]) > 1 else ""} {", ".join(map(str, b["weeks"]))}. ' if b.get("weeks") else "") + f'{esc(source)}</p>'
            '<div class="tablewrap"><table class="pt-table"><thead><tr>' + head + '</tr></thead><tbody>' + "".join(rows)
            + '</tbody></table></div></div>')


def engine_logloss(interim: dict | None) -> dict[str, dict]:
    """Test M interim: per engine and market, engine log loss minus DraftKings (lower is better, so negative = better than DK)."""
    out = {"A": {}, "B": {}}
    for m, r in ((interim or {}).get("by_market") or {}).items():
        for e in out:
            if r.get(e) is not None and r.get("dk") is not None:
                out[e][m] = {"d": float(r[e]) - float(r["dk"]), "n": int(r["n"])}
    return out


def section(data: dict) -> str:
    try:
        rows = tracker_rows(data)
        per = {k: breakdown(v) for k, v in rows.items() if v}
        ll = engine_logloss(data.get("engine_interim"))
    except Exception as e:  # noqa: BLE001 - the rest of the dashboard must still build
        print(f"prop types skipped: {type(e).__name__}: {e}")
        return ('<section class="block"><div class="sechead"><div><p class="eyebrow">Descriptive · unvalidated</p><h2>Prop types</h2></div></div>'
                '<p class="empty">The per-prop tables could not be built from the tracker files this time.</p></section>')
    if not per:
        return ('<section class="block"><div class="sechead"><div><p class="eyebrow">Descriptive · unvalidated</p><h2>Prop types</h2></div></div>'
                '<p class="empty">No graded bets yet.</p></section>')
    out = ('<section class="block" id="proptypes"><div class="sechead"><div><p class="eyebrow">Descriptive · unvalidated · not advice</p>'
           '<h2>How each tracker did on each kind of prop</h2></div></div>'
           '<p class="lede">One row per tracker, one column per prop. Each cell is the ROI at the tracker\'s own recorded price, with a 95% '
           'range that resamples whole games. <b>Most cells are noise this early</b>: a coin-flip bet moves ROI by about one over the square root '
           'of the bet count (about 14 points at 50 bets), and with this many cells a few will look good by luck. '
           'Read the range, not the dot: a prop is only worth a second look when its whole range sits on one side of zero. '
           'This tab changes no rule and no record; dropping or adding a prop for any tracker would be a new rule with its own pre-registration. '
           'Trackers are not independent: the same prop side can sit in several of them. Each engine also has a main-lines-only row: most of its fills are '
           'alternate lines of the same player and stat, which are close to the same bet repeated.</p>'
           + matrix(per) + '</section><section class="block"><div class="sechead"><div><p class="eyebrow">Detail</p><h2>Per tracker, per prop</h2></div></div>'
           '<div class="stack">')
    for k, b in per.items():
        out += detail(k, b, ll.get(k) if k in ("A", "B") else None)
    out += ('<div class="card"><h3>TabPFN and the per-prop forecasts</h3><p class="note" style="margin-top:2px">These record forecasts, not bets, so there '
            'is no W-L or ROI to show. Their accuracy per prop is judged once, after week 18, against a frozen baseline '
            '(docs/props_tracking_rules.md). The TabPFN <i>rule</i> above is the one place a price is attached, and it covers pass and rush attempts only.</p></div>'
            '<div class="card"><h3>Reading the log-loss column</h3><p class="note" style="margin-top:2px">Engine rows show the engine\'s log loss minus '
            'DraftKings\' on the same props (Test M so far, from engine_forecasts/interim.json). Lower is better, so a negative number beats DraftKings and a positive '
            'number does not. It is the Engine tab\'s table, laid next to the ROI. Prop sides with a price are weeks 11+; the log loss covers whichever weeks Test M has graded.</p></div>'
            '</div></section>')
    return out


# ---------------------------------------------------------------------------------------------- agreement heat map

AG_FLAGS = ("M", "A", "B", "T", "O")
AG_NAME = {"M": "Props mix", "A": "Engine A-1.0", "B": "Engine B-1.1", "T": "TabPFN rule", "O": "Outliers"}
AG_COLS = ["rec", "rec_yds", "rush_att", "rush_yds", "pass_att", "pass_yds"]       # the rest (completions, TDs, ints) are a handful of picks


def agree_pick_rows(led: pl.DataFrame | None, basis: str) -> list[dict]:
    """One row per graded Agreement-ledger side. basis 'cheap' prices it at the cheapest entry cost among the trackers that flagged it,
    'dear' at the dearest. Profit per 1 unit: win (1-c)/c, loss -1 (the ledger's own formula)."""
    if led is None or not led.height or "srcs" not in led.columns:
        return []
    pick = min if basis == "cheap" else max
    out = []
    for r in led.iter_rows(named=True):
        res = _std_result(r["result"])
        flags = r["srcs"].split("+")
        costs = [c for c in (_num(r.get(f"cost_{f}")) for f in flags) if c is not None and 0 < c < 1]
        if not costs:
            continue
        c = pick(costs)
        out.append({"game": r["game"], "market": r["market"], "result": res, "stake": 1.0, "clv": None, "week": r["week"],
                    "profit": (1 - c) / c if res == "W" else -1.0 if res == "L" else 0.0, "srcs": r["srcs"], "n_src": len(flags)})
    return out


def agree_groups(rows: list[dict]) -> list[tuple[str, str, list[dict]]]:
    """(key, kind, rows) for the heat map's rows: three roll-ups, then each exact combination that has graded picks.
    kind 'roll' or 'combo'. Exact = exactly those trackers and no others."""
    graded = [r for r in rows if r["result"] in ("W", "L")]
    groups = [("2+", "roll", [r for r in rows if r["n_src"] >= 2]), ("3+", "roll", [r for r in rows if r["n_src"] >= 3]),
              ("1", "roll", [r for r in rows if r["n_src"] == 1])]
    keys = sorted({r["srcs"] for r in graded}, key=lambda k: (-k.count("+"), -sum(1 for r in graded if r["srcs"] == k)))
    keys = [k for k in keys if "+" in k] + [k for k in keys if "+" not in k]       # agreed combos first, then each tracker alone
    groups += [(k, "combo", [r for r in rows if r["srcs"] == k]) for k in keys]
    return groups


def _ag_label(key: str, kind: str, chip) -> str:
    if kind == "roll":
        return {"2+": "Any 2 or more agree", "3+": "Any 3 or more agree", "1": "One tracker alone (any)"}[key]
    return "".join(chip(f) for f in key.split("+")) + (' <span class="muted">alone</span>' if "+" not in key else "")


def agreement_heat(led: pl.DataFrame | None, chip) -> str:
    """Heat map: rows = which trackers agreed on a prop side, columns = kind of prop, cell = ROI over the graded sides.
    Two price bases (cheapest / dearest entry cost among the trackers that flagged the side), switched by a pair of radio buttons."""
    if led is None or not led.height:
        return ""
    tables = {}
    for basis in ("cheap", "dear"):
        rows = agree_pick_rows(led, basis)
        if not rows:
            return ""
        body = []
        for key, kind, g in agree_groups(rows):
            if not any(r["result"] in ("W", "L") for r in g):
                continue
            cells = [heat_td(cell([r for r in g if r["market"] == m]), "", "sides") for m in AG_COLS]
            oth = cell([r for r in g if r["market"] not in AG_COLS])
            cells.append(heat_td(oth, "", "sides"))
            cells.append(heat_td(cell(g), "grp", "sides"))
            body.append(f'<tr class="{kind}"><th scope="row">{_ag_label(key, kind, chip)}</th>' + "".join(cells) + "</tr>")
        head = ('<th scope="col">Trackers that flagged the side</th>' + "".join(f'<th scope="col">{esc(LABEL[m])}</th>' for m in AG_COLS)
                + '<th scope="col">Other props</th><th scope="col" class="grp">All props</th>')
        tables[basis] = ('<div class="tablewrap"><table class="pt-matrix pt-heat pt-ag"><thead><tr>' + head + '</tr></thead><tbody>'
                         + "".join(body) + '</tbody></table></div>')
    return ('<section class="block" id="agreeheat"><div class="sechead"><div><p class="eyebrow">Descriptive · in-sample · unvalidated · not advice</p>'
            '<h2>Does agreement pay? ROI by who agreed, and on which prop</h2></div></div>'
            '<p class="lede">Each row is a group of prop sides by which trackers flagged the exact same player, stat, line and side. '
            'Each column is a kind of prop. Each cell is the ROI of the graded sides in that group (1 unit a side), with the same 95% range that resamples '
            'whole games as the Prop types tab. The idea being looked at: when several models agree on a prop, is it more likely to pay? '
            '<b>Look first at whether the agreed rows beat the "one tracker alone" rows, then at single cells.</b> '
            'Every ledger week counts here (weeks 11 on, including the descriptive weeks), so this is a look at what happened, not the Agreement tab\'s '
            'one-time verdict after week 18, and with this many cells a few will look good by luck. '
            'Many sides are the same player at several lines, so the bet counts overstate how much independent evidence there is: the range, which counts games, does not.</p>'
            '<div class="pt-toggle" role="radiogroup" aria-label="Price each side at">'
            '<input type="radio" name="ag-basis" id="ag-cheap" checked><label for="ag-cheap">Cheapest price among the trackers that flagged it</label>'
            '<input type="radio" name="ag-basis" id="ag-dear"><label for="ag-dear">Dearest price among them</label>'
            '<p class="note">The cheapest-price view flatters rows with more trackers, because a side flagged by four trackers gets the best of four prices '
            'while a side flagged by one gets its own. The dearest-price view does the opposite. If a row only beats the others on one view, the price is doing the work, not the agreement. '
            'Prices are each tracker\'s own recorded all-in cost (Novig including the fee for the engines, best recorded price for the mix and outliers, DraftKings or FanDuel for TabPFN).</p>'
            f'<div class="pt-t pt-cheap">{tables["cheap"]}</div><div class="pt-t pt-dear">{tables["dear"]}</div></div>'
            + heat_legend() + '</section>')


CSS = """
/* Prop types tab */
.pt-matrix{border-collapse:separate;border-spacing:3px;width:100%}
.pt-matrix th,.pt-matrix td{padding:6px 8px;text-align:center;font-size:13px}
.pt-matrix thead th{font:600 12px var(--display);letter-spacing:.06em;text-transform:uppercase;color:var(--muted)}
.pt-matrix thead th.grp,.pt-matrix td.grp{border-left:1px solid var(--line)}
.pt-matrix tbody th{text-align:left;font:600 14px var(--display);letter-spacing:.02em;color:var(--ink);white-space:nowrap}
.pt-c{border-radius:5px;line-height:1.15}
.pt-c b{font:600 14px var(--mono)}.pt-c i{font-style:normal;font-size:11px}
.pt-c small{display:block;font:11px var(--mono);color:var(--muted)}
.pt-heat td{padding:3px}.pt-heat td .pt-c{padding:7px 4px;min-width:62px}
.pt-c.heat{--tone:var(--good);background:color-mix(in srgb,var(--tone) calc(var(--h,0) * 60%),var(--surface));color:var(--ink);
  box-shadow:inset 0 0 0 1px color-mix(in srgb,var(--tone) 22%,var(--line));transition:transform .12s ease}
.pt-c.heat.dn{--tone:var(--bad)}
.pt-c.heat:hover{transform:scale(1.06);position:relative;z-index:1}
.pt-c.heat small{color:var(--ink2)}
.pt-c.heat.pos,.pt-c.heat.neg{box-shadow:inset 0 0 0 2px var(--tone)}
.pt-c.heat.ring{box-shadow:inset 0 0 0 2px var(--tone)}
.pt-c.heat.thin{box-shadow:none;outline:1px dashed var(--line);outline-offset:-1px;color:var(--muted)}
.pt-c.heat.thin b{font-weight:500}
.pt-legend .pt-c{display:inline-block;padding:1px 7px;margin-inline:2px}
.pt-legend .pt-c.heat{--h:.7}.pt-legend .pt-c.heat.thin{--h:.25}
.pt-scale{display:flex;align-items:center;gap:8px;margin:10px 0 4px;font:12px var(--mono);color:var(--muted)}
.pt-scale .bar{display:block;width:180px;height:10px;border-radius:5px;font-style:normal;
  background:linear-gradient(90deg,color-mix(in srgb,var(--bad) 50%,var(--surface)),var(--surface),color-mix(in srgb,var(--good) 50%,var(--surface)));
  box-shadow:inset 0 0 0 1px var(--line)}
.pt-scale em{font:12px var(--body);margin-left:6px}
.pt-heat tbody th{position:sticky;left:0;background:var(--surface);z-index:2}
.pt-heat .fl{margin-right:2px}
.pt-ag tr.roll th{font-weight:700}.pt-ag tr.combo:first-of-type th{border-top:0}
.pt-ag tbody th .fl{vertical-align:middle}
.pt-toggle input{position:absolute;opacity:0;pointer-events:none}
.pt-toggle label{display:inline-block;padding:6px 12px;margin:0 6px 8px 0;border-radius:16px;font:600 13px var(--display);cursor:pointer;
  background:var(--idle-bg);color:var(--ink2);box-shadow:inset 0 0 0 1px var(--line)}
.pt-toggle input:checked+label{background:var(--accent-soft);color:var(--ink);box-shadow:inset 0 0 0 2px var(--accent)}
.pt-toggle input:focus-visible+label{outline:2px solid var(--accent);outline-offset:2px}
.pt-toggle .pt-dear,#ag-dear:checked~.pt-cheap{display:none}
#ag-dear:checked~.pt-dear{display:block}
.pt-table td,.pt-table th{font-size:13px}.pt-table thead th{white-space:normal}
.pt-table tr.grp th,.pt-table tr.grp td{border-top:1px solid var(--line)}.pt-table tr.grp th{font-weight:700}
.pt-table tr.thin td,.pt-table tr.thin th{color:var(--muted)}
.pt-strip{vertical-align:middle;overflow:visible}
.pt-strip .ax{stroke:var(--grid);stroke-width:2}.pt-strip .zero{stroke:var(--muted);stroke-width:1;stroke-dasharray:2 2}
.pt-strip .rg{stroke:var(--ink2);stroke-width:2.5;fill:none;stroke-linecap:round}
.pt-strip .dot{fill:var(--accent);stroke:var(--surface);stroke-width:1.5}
.pt-strip.pos .dot,.pt-strip.pos .rg{fill:var(--good);stroke:var(--good)}.pt-strip.pos .dot{stroke:var(--surface)}
.pt-strip.neg .dot{fill:var(--neg)}.pt-strip.neg .rg{stroke:var(--neg)}
.pt-strip.thin{opacity:.55}
.pt-v{font:11.5px var(--body);color:var(--muted);margin-left:4px}
@media (max-width:640px){.pt-v{display:none}}
"""

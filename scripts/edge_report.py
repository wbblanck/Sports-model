"""Tables of the edge audit's report, worked out from the committed result files only.

    python scripts/edge_report.py v3 [v3bp2]     -> docs/edge_audit/report_tables.md and data/backtests/edge_audit/<version>_{strategies,models}.csv

An entry's label comes from its own headline row (chosen before any result): the label of the judged seasons if that row has enough bets there, else CAN'T TELL.
The label over every season stands beside it. Nothing here chooses a row by its result."""
from __future__ import annotations

import json
import sys

import polars as pl

import edge_run as ER
from nflbet.audit import core as C

UNABLE = ("S02", "S48", "S50", "S52", "S54", "S55", "G15", "G28", "C01", "C02", "C03", "C04", "P02")
PARTIAL = {"S10": "2024-25 has one book and the yes side only; 2026 alternate lines are covered", "S26": "size on offer at Kalshi is not kept, so $5 stands in for $20", "S37": "touchdowns and longest plays have one venue only",
           "S42": "Pinnacle prop prices exist for few weeks", "S43": "retested through the rules it records, not as a crowd", "S47": "Novig order books exist for weeks 10-15 only", "S53": "Pinnacle prop prices exist for few weeks",
           "S58": "only as inputs already inside the models", "G02": "no second book's opening price; tested at the last saved price", "G04": "no second book's opening price; tested at the last saved price",
           "G08": "the opener half cannot be retested", "G13": "the opener half cannot be retested", "G14": "no saved teaser prices", "G17": "rain is known only from the game report", "G20": "2021-23, at the last saved price",
           "G21": "the 2026 prices of its five books are held outside the repo", "G22": "the main situations only", "G23": "only the versions with saved forecasts", "G24": "only the versions that can be rerun",
           "G25": "only the versions with saved forecasts", "G27": "the opener blend needs an opener"}
WAITS = {k: "names slow models that have no results yet" for k in ("S36", "S61")}  # full once part 2 is in
SAME_AS = {"S49": "S29", "S56": "S57", "P01": "S57", "S53": "S42", "S58": "S57", "S10": None, "S47": None, "G07": "G06", "G12": "G18", "G23": "G18", "G25": "G26"}      # entries with no row of their own


def psv(name: str) -> list[dict]:
    a, *r = [x.split("|") for x in (ER.DOC / name).read_text().splitlines()]
    return [dict(zip(a, x, strict=True)) for x in r]


def pct(x) -> str:
    return "" if x is None else f"{100 * x:+.1f}%"


def row(r: dict, kind: str = "") -> str:
    few = r[kind + "bets"] < 20
    return f"{r[kind + 'bets']:,} | {pct(r[kind + 'roi'])} | " + ("under 20 bets" if few else f"{pct(r[kind + 'lo'])} to {pct(r[kind + 'hi'])}")


def main() -> None:
    v = sys.argv[-1]
    read = lambda u, x, w=v: pl.read_csv(ER.OUT / f"{w}_{u}_{x}.csv", infer_schema_length=None)  # noqa: E731
    v1 = sys.argv[1]
    if v == v1:
        PARTIAL.update(WAITS)
    head = {}
    for r in pl.read_csv(ER.OUT / f"{v}_headline.csv", infer_schema_length=None).sort("id", "rank").iter_rows(named=True):
        head.setdefault(r["id"], []).append(r)
    own_stats = ER.OUT / f"{v}_own_stats.csv"                            # T1 and TO on the two stats their old rules covered (scripts/edge_own_stats.py)
    if own_stats.exists():
        for r in pl.read_csv(own_stats, infer_schema_length=None).filter(pl.col("stats") == "own", pl.col("universe") == "old").iter_rows(named=True):
            head[r["id"]] = [{**{k: r.get(k) for k in head[r["id"]][0]}, "strategy": r["strategy"] + ", pass and rush attempts"}]
    inv, out = psv("strategy_inventory.psv"), []
    for s in inv:
        i = s["id"]
        own = head.get(i) or head.get(SAME_AS.get(i) or "")
        status = "Unable" if i in UNABLE else "Partial" if i in PARTIAL else "Full"
        if status == "Full" and not own:
            status = "Not run yet"
        r = own[0] if own else None
        both = "Yes" if s["class"] == "BOTH" else "No"
        out.append({"id": i, "area": s["area"], "strategy": s["name and purpose"], "class": s["class"], "both_enforced_originally": both, "retest": status, "why_not_full": PARTIAL.get(i, s["retest"] if i in UNABLE else ""),
                    "row_read": f"{r['strategy']} / {r['model']} ({r['universe']})" if r and status != "Unable" else "", "note": f"read from {SAME_AS[i]}'s row" if i not in head and SAME_AS.get(i) and own else "",
                    **({k: r[k] for k in ("bets", "wins", "losses", "pushes", "win_pct", "avg_odds", "price_edge", "model_edge", "units", "roi", "lo", "hi", "p", "weeks")} if r and status != "Unable" else {}),
                    "p_holm_headline": r.get("p_holm_headline") if r and status != "Unable" else None, "label": "Unusable" if status == "Unable" else r["label"] if r else C.CANT,
                    **({k: r[k] for k in ("all_bets", "all_roi", "all_lo", "all_hi", "all_label")} if r and status != "Unable" else {})})
    d = pl.DataFrame(out, infer_schema_length=None)
    d.write_csv(ER.OUT / f"{v}_strategies.csv", float_precision=6)
    n = lambda c, val: d.filter(pl.col(c) == val).height  # noqa: E731
    t = [f"# Edge audit: tables for the report ({v})", "", "## Counts", "", "| What | Count |", "|---|---|", f"| Strategies identified | {d.height} |", f"| Fully retested | {n('retest', 'Full')} |", f"| Partly retested | {n('retest', 'Partial')} |",
         f"| Could not be retested | {n('retest', 'Unable')} |", f"| Waiting for the slow models | {n('retest', 'Not run yet')} |", *[f"| Originally {c} | {n('class', c)} |" for c in C.GROUPS],
         *[f"| Label: {x} | {n('label', x)} |" for x in ("Promising", "Inconclusive", "Negative evidence", C.CANT, "Validated candidate", "Unusable")],
         f"| CAN'T TELL on the judged seasons, but Promising when every season is counted | {d.filter(pl.col('label') == C.CANT, pl.col('all_label') == 'Promising').height} |", ""]
    t += ["## The four groups", "", "| Prices | Group | Model | Bets | Return | 95% range | Label |", "|---|---|---|---|---|---|---|"]
    for u, s, k in (("old", "All props", ""), ("old", "Unders only (2024 exploration)", ""), ("old", "Overs only", ""), ("2026", "All props", ""), ("2026", "Unders only (2024 exploration)", ""), ("2026_early", "All props", ""), ("games", "All spreads", ""), ("games", "All totals", ""), ("games", "All spreads", "all_"), ("games", "All totals", "all_")):
        x = read(u, "results", v1).filter(pl.col("strategy") == s)
        avg = "average of all models" if u == "games" else "average of every model"
        for g in C.GROUPS:
            for r in x.filter(pl.col("group") == g, pl.col("model") == ("-" if g in ("PRICE ONLY", "NEITHER") else avg)).iter_rows(named=True):
                t.append(f"| {u}{' every season' if k else ''}: {s} | {g} | {r['model']} | {row(r, k)} | {r[k + 'label']} |")
    t += ["", "## Every model on every prop, both conditions", "", "| Model | 2024-25 bets | Return | 95% range | Label | 2026 bets | Return | 95% range | Label |", "|---|---|---|---|---|---|---|---|---|"]
    a, b = ({r["model"]: r for w in dict.fromkeys((v1, v)) for r in read(u, "results", w).filter(pl.col("strategy") == "All props", pl.col("group") == "BOTH", ~pl.col("model").str.contains("market, weighted")).iter_rows(named=True)} for u in ("old", "2026"))
    for m in sorted(set(a) | set(b)):
        t.append(f"| {m} | " + " | ".join(f"{row(x[m])} | {x[m]['label']}" if m in x else " | | | " for x in (a, b)) + " |")
    t += ["", "## Every model on every spread and total, both conditions, every season 2014-2026", "", "| Model | Spread bets | Return | 95% range | Label | Total bets | Return | 95% range | Label |", "|---|---|---|---|---|---|---|---|---|"]
    a, b = ({r["model"]: r for w in dict.fromkeys((v1, v)) for r in read("games", "results", w).filter(pl.col("strategy") == s, pl.col("group") == "BOTH", ~pl.col("model").str.contains("market, weighted")).iter_rows(named=True)} for s in ("All spreads", "All totals"))
    for m in sorted(set(a) | set(b)):
        t.append(f"| {m} | " + " | ".join(f"{row(x[m], 'all_')} | {x[m]['all_label']}" if m in x else " | | | " for x in (a, b)) + " |")
    t += ["", "## Rows labelled Promising, beside what luck gives", "", "| Prices | Rows with enough bets | Promising | By luck, average | By luck, 95 of 100 runs stay below | Share of lucky runs with as many |", "|---|---|---|---|---|---|"]
    for u in ("old", "old+x", "2026", "2026+x", "2026_early", "games", "games+x"):
        s = json.loads((ER.OUT / f"{v}_{u}_summary.json").read_text())
        for k, w in (("", ""), *((("all_seasons_", " every season"),) if u in ("old", "old+x", "games", "games+x") else ())):
            t.append(f"| {u}{w} | {s[k + 'tested_both_rows']} | {s[k + 'promising']} | {s[k + 'promising_by_luck_mean']:.1f} | {s[k + 'promising_by_luck_95']:.0f} | {s[k + 'share_of_lucky_runs_with_as_many']:.2f} |")
    t += ["", "## Every strategy", "", "| Id | Strategy | Class | Retest | Bets | Return | 95% range | Label | Every season | Label |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in d.iter_rows(named=True):
        have = r["bets"] is not None
        t.append(f"| {r['id']} | {r['strategy']} | {r['class']} | {r['retest']} | " + (row(r) if have else " | | ") + f" | {r['label']} | " + (f"{r['all_bets']:,}, {pct(r['all_roi'])}" if have else "") + f" | {r['all_label'] or ''} |")
    (ER.DOC / "report_tables.md").write_text("\n".join(t) + "\n")
    print("\n".join(t[:75]))


if __name__ == "__main__":
    main()

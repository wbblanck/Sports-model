"""What the dashboard shows of the edge audit: the 2026 backtests beside 2024-25, and the four paper rules' records. Reads committed result files only; computes no bet,
no chance and no verdict of its own.

    from nflbet.audit import board
    board.backtests()   {"props": {...}, "games": {...}, "tds": {...}}
    board.records()     one entry per paper rule, also before its first bet
"""
from __future__ import annotations

import json
from pathlib import Path

import polars as pl

from nflbet.audit import forward as FW
from nflbet.audit import td_forward as TF
from nflbet.config import ROOT

AUDIT = "data/backtests/edge_audit"
RUNS = ("v3", "v3bp2")                              # the quick models, then the slow ones (docs/edge_audit/amendments.md)
AVERAGE = {"props": "average of every model", "games": "average of all models"}
NEEDS = {"BOTH": "Good price and a model likes it", "PRICE ONLY": "Good price only", "MODEL ONLY": "Model only", "NEITHER": "Every prop, no selection"}
CANT = "Can't tell"                                 # one spelling of the audit's "CAN'T TELL — INSUFFICIENT EVIDENCE" and the touchdown test's "CAN'T TELL"
RULES = {                                           # docs/edge_forward_rules.md, docs/td_forward_rules.md
    "F1": ("Overs and unders", "The price beats the fair price of two or more other books, and the average of the quick models likes the side."),
    "F2": ("Unders", "The price beats the fair price of one or more other books, and the average of the quick models likes the under."),
    "F4": ("Outlier price and TabPFN", "The price pays 5%+ more than the next best and is 3%+ above fair, and TabPFN sees 3%+."),
    "TD": ("Anytime touchdown, yes", "The price pays more than the other books' average, and the average of the quick models likes the player."),
}
FROM = "HOU at PHI, Thursday December 24, 2026"


def cell(r: dict) -> dict:
    """bets, return and its 95% range; no range under 20 bets, as in the report."""
    few = r["bets"] < 20
    label = r.get("label") or r.get("verdict") or ""
    return {"bets": r["bets"], "roi": r["roi"], "lo": None if few else r["lo"], "hi": None if few else r["hi"], "label": CANT if label.startswith("CAN'T TELL") else label.capitalize()}


def results(root: Path, universe: str) -> list[dict]:
    """Every row of both runs, the first run's where both have it, without the versions mixed with the market."""
    out = {}
    for v in RUNS:
        for r in pl.read_csv(root / AUDIT / f"{v}_{universe}_results.csv", infer_schema_length=None).iter_rows(named=True):
            if "market, weighted" not in r["model"]:
                out.setdefault((r["strategy"], r["group"], r["model"]), r)
    return list(out.values())


def props(root: Path) -> dict:
    now, before = ({(r["strategy"], r["group"], r["model"]): cell(r) for r in results(root, u)} for u in ("2026", "old"))
    pair = lambda k: {"y2026": now.get(k), "y2024_25": before.get(k)}  # noqa: E731
    avg = AVERAGE["props"]
    return {"needs": [{"name": NEEDS[g], **pair(("All props", g, "-" if g in ("PRICE ONLY", "NEITHER") else avg))} for g in NEEDS],
            "rules": [{"name": s, **pair((s, "BOTH", avg))} for s in sorted({s for s, g, m in now if g == "BOTH" and m == avg})],
            "models": [{"name": m, **pair(("All props", "BOTH", m))} for m in sorted({m for s, g, m in now if (s, g) == ("All props", "BOTH")})]}


def games(root: Path) -> dict:
    """Spreads and totals with both conditions, 2026 only: the audit judged them on earlier seasons, so 2026 is one season of the breakdown."""
    out: dict = {"All spreads": {}, "All totals": {}}
    for v in RUNS:
        b = pl.read_csv(root / AUDIT / f"{v}_games_breakdown.csv.gz", infer_schema_length=None).filter(
            pl.col("split") == "season", pl.col("value") == "2026", pl.col("group") == "BOTH", pl.col("strategy").is_in(list(out)), ~pl.col("model").str.contains("market, weighted"))
        for r in b.iter_rows(named=True):
            out[r["strategy"]].setdefault(r["model"], cell(r))
    return {"spreads": [{"name": m, "y2026": x} for m, x in sorted(out["All spreads"].items())], "totals": [{"name": m, "y2026": x} for m, x in sorted(out["All totals"].items())]}


def tds(root: Path) -> dict:
    """The anytime touchdown test: did each model's ten likeliest scorers a week score more than the books' ten, and the bets of rule All."""
    d = json.loads((root / AUDIT / "anytime_td.json").read_text())["models"]
    years = {"y2026": "2026", "y2024_25": "2024-2025"}
    top = lambda m, p: {"weeks": d[f"{m}|{p}"]["top"]["10"]["weeks"], "model": d[f"{m}|{p}"]["top"]["10"]["model"], "books": d[f"{m}|{p}"]["top"]["10"]["books"]}  # noqa: E731
    bets = lambda m, p: {**cell(d[f"{m}|{p}"]["All"]), "scored": d[f"{m}|{p}"]["All"]["yes"].get("scored"), "needed": d[f"{m}|{p}"]["All"]["yes"].get("price_needed")}  # noqa: E731
    return {"models": [{"name": m, "top10": {k: top(m, p) for k, p in years.items()}, "bets": {k: bets(m, p) for k, p in years.items()}} for m in sorted({k.split("|")[0] for k in d})]}


def backtests(root: Path = ROOT) -> dict:
    return {"props": props(root), "games": games(root), "tds": tds(root)}


def ledger(home: Path) -> pl.DataFrame | None:
    f = sorted(home.glob("bets_*.csv"))
    if not f:
        return None
    b = pl.concat([pl.read_csv(x, infer_schema_length=None) for x in f], how="diagonal_relaxed")
    num = [c for c in b.columns if c in ("y", "profit") or c.startswith("clv") or c in ("close_value",)]             # empty, so read as text, before the first graded game
    return b.with_columns(pl.col(num).cast(pl.Float64), pl.col("result").cast(pl.Utf8))


def records(root: Path = ROOT) -> list[dict]:
    props_, td = ledger(root / "data/live/edge_forward"), ledger(root / "data/live/td_forward")
    out = []
    for k, (name, needs) in RULES.items():
        b = td if k == "TD" else None if props_ is None else props_.filter(pl.col("rule") == k)
        home = root / "data/live" / ("td_forward" if k == "TD" else "edge_forward")
        weeks = sorted({p.parent.name.replace("_w", " week ") for p in home.glob("*_w*/manifest_*.json")})
        t = {"bets": 0, "open": 0, "voids": 0, "net_usd": 0.0} if b is None else (TF if k == "TD" else FW).tally(b)
        out.append({"id": k, "name": name, "needs": needs, "from": FROM, "forecasts": weeks, "tally": t, "rows": [] if b is None else b.to_dicts(), "judged": (home / "judgement.json").exists()})
    return out

"""What the dashboard shows of the edge audit: the 2026 backtests beside 2024-25, and the four paper rules' records. Reads committed result files only; computes no bet,
no chance and no verdict of its own.

    from nflbet.audit import board
    board.backtests()   {"props": {...}, "types": [...], "games": {...}, "moneylines": {...}, "tds": {...}}
    board.records()     one entry per paper rule, also before its first bet
    board.crowd()       the paper record of how many models agree; board.agreeing() counts them for sides already recorded
"""
from __future__ import annotations

import json
from pathlib import Path

import polars as pl

from nflbet.audit import crowd as K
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


TYPES = {"pass_yds": "Passing yards", "pass_att": "Pass attempts", "pass_cmp": "Completions", "pass_td": "Passing touchdowns", "pass_int": "Interceptions", "rush_yds": "Rushing yards",
         "rush_att": "Rush attempts", "rec": "Receptions", "rec_yds": "Receiving yards", "rush_rec_yds": "Rushing + receiving yards", "pass_rush_yds": "Passing + rushing yards"}


def types(root: Path) -> list[dict]:
    """Props one type at a time, good price and model, every model in both periods. `average` is the average of every model; no verdict was ever given by type."""
    got: dict = {}
    for k, u in (("y2026", "2026"), ("y2024_25", "old")):
        for v in RUNS:
            b = pl.read_csv(root / AUDIT / f"{v}_{u}_breakdown.csv.gz", infer_schema_length=None).filter(
                pl.col("split") == "market", pl.col("group") == "BOTH", pl.col("strategy") == "All props", ~pl.col("model").str.contains("market, weighted"))
            for r in b.iter_rows(named=True):
                got.setdefault(r["value"], {}).setdefault(r["model"], {"y2026": None, "y2024_25": None})
                got[r["value"]][r["model"]][k] = got[r["value"]][r["model"]][k] or cell(r)
    assert set(got) <= set(TYPES), set(got) - set(TYPES)
    none = {"y2026": None, "y2024_25": None}
    return [{"id": m, "name": n, "average": got[m].get(AVERAGE["props"], none), "models": [{"name": x, **c} for x, c in sorted(got[m].items())]} for m, n in TYPES.items() if m in got]


def games(root: Path) -> dict:
    """Spreads and totals with both conditions: 2026 beside 2014-2024, without the exchange prices saved more than 6 hours before kickoff (scripts/edge_games_fresh.py)."""
    d = pl.read_csv(root / AUDIT / "games_fresh_prices.csv.gz", infer_schema_length=None).filter(pl.col("prices") == "fresh", pl.col("bets") > 0)
    out: dict = {"All spreads": {}, "All totals": {}}
    for r in d.filter(pl.col("strategy").is_in(list(out))).iter_rows(named=True):
        k = {"2026": "y2026", "2014-2024": "y2014_24"}.get(r["seasons"])
        if k:
            out[r["strategy"]].setdefault(r["model"], {"y2026": None, "y2014_24": None})[k] = cell(r)
    return {n: [{"name": m, **x} for m, x in sorted(out[s].items())] for n, s in (("spreads", "All spreads"), ("totals", "All totals"))}


def moneylines(root: Path) -> dict:
    """The moneyline test, seasons 2014-2026 (docs/edge_audit/moneyline_results.md): bets with both conditions, 2026 alone, favorites and underdogs, and how often each model picked the winner."""
    d, out = json.loads((root / AUDIT / "moneyline.json").read_text())["models"], []
    one = lambda r: cell(r) if r and r.get("bets") else None  # noqa: E731
    for m in sorted({k.rsplit("|", 1)[0] for k in d}):
        r = d[f"{m}|all"]
        a, b = r["accuracy"], r["All"]
        out.append({"name": m, "all": one({**b, "label": b.get("verdict") or CANT.upper()}), "y2026": one({**(b.get("seasons") or {}).get("2026", {}), "label": CANT.upper()}),
                    "favorites": one((b.get("split") or {}).get("favorites")), "underdogs": one((b.get("split") or {}).get("underdogs")),
                    "winners": None if not a.get("games") else {"games": a["games"], "model": a["winner_right"], "market": a["winner_right_market"], "log_loss": a["log_loss"], "log_loss_market": a["log_loss_market"]}})
    return {"models": out}


def tds(root: Path) -> dict:
    """The anytime touchdown test: did each model's ten likeliest scorers a week score more than the books' ten, and the bets of rule All."""
    d = json.loads((root / AUDIT / "anytime_td.json").read_text())["models"]
    years = {"y2026": "2026", "y2024_25": "2024-2025"}
    top = lambda m, p: {"weeks": d[f"{m}|{p}"]["top"]["10"]["weeks"], "model": d[f"{m}|{p}"]["top"]["10"]["model"], "books": d[f"{m}|{p}"]["top"]["10"]["books"]}  # noqa: E731
    bets = lambda m, p: {**cell(d[f"{m}|{p}"]["All"]), "scored": d[f"{m}|{p}"]["All"]["yes"].get("scored"), "needed": d[f"{m}|{p}"]["All"]["yes"].get("price_needed")}  # noqa: E731
    return {"models": [{"name": m, "top10": {k: top(m, p) for k, p in years.items()}, "bets": {k: bets(m, p) for k, p in years.items()}} for m in sorted({k.split("|")[0] for k in d})]}


def backtests(root: Path = ROOT) -> dict:
    return {"props": props(root), "types": types(root), "games": games(root), "moneylines": moneylines(root), "tds": tds(root)}


def model_pairs(root: Path = ROOT) -> dict:
    """The best pairs of models in each prop type in past games (scripts/model_pairs.py)."""
    return json.loads((root / "data/backtests/model_pairs.json").read_text())


def pairs_now(root: Path = ROOT) -> dict | None:
    """The active week's props that match a charted pair (scripts/pairs_week.py), or None before its first run."""
    f = root / "data/live/model_pairs/now_2026.json"
    return json.loads(f.read_text()) if f.exists() else None


def pair_picks_before(root: Path = ROOT) -> list[dict]:
    """The charted pairs' 2024 and 2025 picks (scripts/pairs_graded.py), or none if the file was made for other pairs than the chart now has."""
    f = root / "data/backtests/model_pairs_picks_2024_25.json"
    return [x] if f.exists() and (x := _pair_file(f))["chart"] == _charted(root) else []


def _charted(root: Path) -> dict:
    return {m: [p["models"] for p in x["pairs"]] for m, x in model_pairs(root)["props"].items() if x["pairs"]}


def _pair_file(f: Path) -> dict:
    d = json.loads(f.read_text())
    return {**d, "picks": [dict(zip(d["cols"], r)) for r in d["picks"]]}


def pair_picks(root: Path = ROOT) -> list[dict]:
    """Every pick of the charted pairs with its result (scripts/pairs_graded.py): the chart's own weeks first, then a file for each finished week since. A file made
    for other pairs than the chart now has is left out."""
    files = [_pair_file(f) for f in [root / "data/backtests/model_pairs_picks.json", *sorted((root / "data/live/model_pairs").glob("graded_2026_w*.json"))] if f.exists()]
    out = [f for f in files if f["chart"] == _charted(root)]
    return out if out and out[0]["weeks"][0] != out[0]["weeks"][1] else []


def ledger(home: Path) -> pl.DataFrame | None:
    f = sorted(home.glob("bets_*.csv"))
    if not f:
        return None
    b = pl.concat([pl.read_csv(x, infer_schema_length=None) for x in f], how="diagonal_relaxed")
    num = [c for c in b.columns if c in ("y", "profit") or c.startswith("clv") or c in ("close_value",)]             # empty, so read as text, before the first graded game
    return b.with_columns(pl.col(num).cast(pl.Float64), pl.col("result").cast(pl.Utf8))


def crowd(root: Path = ROOT) -> dict:
    """The paper record of how many models agree (docs/crowd_forward_rules.md): its good-price list by group, and the newest saved chances of each week."""
    home = root / "data/live/crowd_forward"
    b = ledger(home)
    good = None if b is None else b.filter(pl.col("rule") == "good")
    return {"from": FROM, "models": max((len(json.loads(f.read_text())["models"]) for f in home.glob("*_w*/manifest_*.json")), default=0),
            "bands": {k: FW.tally(good.filter(pl.col("band") == k)) for k in K.BANDS} if good is not None else {},
            "chances": {f.parent.name: f for f in sorted(home.glob("*_w*/chances_*.parquet"))}}


def teams_sorted(game_id: str) -> str:
    """The game's id with its two teams in alphabetical order, as the Agreement ledger names a game: 2026_16_SF_KC -> 2026_16_KC_SF."""
    s, w, *t = game_id.split("_")
    return "_".join([s, w, *sorted(t)])


def agreeing(files: dict, sides: list[dict]) -> dict[tuple, tuple[int, int]]:
    """(game, player, stat, line, side) -> (models that agree at that price, models with a chance), for sides the trackers already hold.
    A game is named with its teams in alphabetical order (`teams_sorted`). A price outside the stored range has no count."""
    d = pl.DataFrame([s for s in sides if K.FAR[0] <= s["be"] <= K.FAR[1]], schema={"game_id": pl.Utf8, "player_id": pl.Utf8, "market": pl.Utf8, "line": pl.Float64, "side": pl.Utf8, "be": pl.Float64})
    out = {}
    for wk, f in files.items():
        x = d.filter(pl.col("game_id").str.starts_with(wk.replace("_w", "_") + "_"))
        if x.height:
            ch = pl.read_parquet(f)
            ch = ch.with_columns(pl.col("game_id").replace_strict({g: teams_sorted(g) for g in ch["game_id"].unique()}))
            out |= {(r["game_id"], r["player_id"], r["market"], r["line"], r["side"]): (r["likes"], r["models"]) for r in K.likes(x, ch).filter(pl.col("models").is_not_null()).to_dicts()}
    return out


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

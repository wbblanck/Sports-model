"""The three flags shown beside the Agreement tracker's five (docs/agreement_rules.md, amendment 2026-12-24): rule S1, D1 and D2. Pure functions.
The locked ledger, its labels and its one look are never touched: these sides have their own file, and `combined` joins the two for display only."""
from __future__ import annotations

import datetime as dt
from pathlib import Path

import polars as pl

from nflbet.props import agreement as AG
from nflbet.quant.odds import implied
from nflbet.sources.ids import game_key

ADDED = ("S1", "D1", "D2")
FLAGS = (*AG.SOURCES, *ADDED)
COLS = {**AG.STD, "close_utc": pl.Utf8, "clv": pl.Float64, "y": pl.Float64, "result": pl.Utf8, "profit": pl.Float64}
BOOKS = {"dk": "DraftKings", "fd": "FanDuel"}


def load(live: Path) -> pl.DataFrame | None:
    f = live / "agreement" / "extra_2026.csv"
    return pl.read_csv(f, schema_overrides=COLS) if f.exists() and f.stat().st_size else None


def s1_sides(rec: pl.DataFrame) -> pl.DataFrame:
    """Rule S1's official picks (data/live/s1_record_2026.csv) from the ledger's first week on, at their recorded DraftKings price."""
    rows = []
    for r in rec.iter_rows(named=True):
        ko = AG.iso(AG.utc(r["start_time"]))
        if AG.week_of(ko) >= AG.FIRST_WEEK and r.get("player_id"):
            rows.append({"src": "S1", "week": AG.week_of(ko), "game": game_key(AG.fix(r["home"]), AG.fix(r["away"])), "kickoff": ko, "player_id": r["player_id"], "player": r["player"], "market": r["market"],
                         "line": float(r["line"]), "side": r["side"].capitalize(), "cost": implied(float(r["odds"])), "venue": "DraftKings", "entry_utc": r["run_utc"]})
    return AG.frame(rows)


def dkfd_sides(src: str, bets: pl.DataFrame, kickoffs: dict[tuple[int, str], str], pool_of) -> tuple[pl.DataFrame, list[dict]]:
    """Sides of D1 or D2 as scripts/dkfd_rules.py returns them (week, game, nkey, market, line, side, odds, run). A player is matched among the game's two teams or left out and listed."""
    rows, miss = [], []
    for r in bets.iter_rows(named=True):
        ko = kickoffs.get((r["week"], r["game"]))
        pid, how = AG.resolve_player(r["nkey"], tuple(r["game"].split("|")), pool_of(r["week"]))
        if ko is None or pid is None:
            miss.append({"side_id": f'{src} {r["week"]} {r["game"]} {r["nkey"]} {r["market"]}', "why": how if ko else "no kickoff"})
            continue
        name = next(p["name"] for p in pool_of(r["week"]) if p["player_id"] == pid)
        book = "dk" if src == "D1" or r["dk_line"] > r["fd_line"] else "fd"
        rows.append({"src": src, "week": r["week"], "game": r["game"], "kickoff": ko, "player_id": pid, "player": name, "market": r["market"], "line": float(r["line"]), "side": r["side"].capitalize(),
                     "cost": implied(float(r["odds"])), "venue": BOOKS[book], "entry_utc": AG.iso(r["run"])})
    return AG.frame(rows), miss


def graded(sides: pl.DataFrame, pin: pl.DataFrame, pw: pl.DataFrame | None, now: dt.datetime) -> pl.DataFrame:
    """The ledger's own close, closing-line value, result and profit for each side."""
    done, stat = AG.played_index(pw)
    rows = []
    for r in sides.iter_rows(named=True):
        c = AG.find_close(pin, r["game"], r["kickoff"], r["player"], r["market"], r["line"]) if pin.height else None
        y, res = AG.result_of(r, done, stat, now)
        rows.append({**r, "close_utc": c["close_utc"] if c else None, "clv": AG.clv(r["side"], r["cost"], c), "y": y, "result": res, "profit": AG.profit_unit(res, r["cost"])})
    return pl.DataFrame(rows, schema=COLS).sort(["week", "kickoff", "game", "player", "market", "line", "side", "src"])


def regrade(extra: pl.DataFrame, pw: pl.DataFrame, now: dt.datetime) -> pl.DataFrame:
    """The open sides graded at page build, as the ledger's are; a graded side is kept as saved."""
    done, stat = AG.played_index(pw)
    rows = []
    for r in extra.iter_rows(named=True):
        if r["result"] == "pending":
            r["y"], r["result"] = AG.result_of(r, done, stat, now)
            r["profit"] = AG.profit_unit(r["result"], r["cost"])
        rows.append(r)
    return pl.DataFrame(rows, schema=extra.schema)


def combined(led: pl.DataFrame, extra: pl.DataFrame | None) -> pl.DataFrame:
    """For display: one row per exact side flagged by any of the eight. A side only the added flags hold gets phase "added". Labels keep the order of FLAGS."""
    if extra is None or not extra.height or not led.height:
        return led
    by = {tuple(r[k] for k in AG.KEY): {**r, "_f": r["srcs"].split("+")} for r in led.with_columns(pl.col("week").cast(pl.Int64), pl.col("line").cast(pl.Float64)).iter_rows(named=True)}
    for e in extra.iter_rows(named=True):
        k = tuple(e[c] for c in AG.KEY)
        r = by.setdefault(k, {**dict.fromkeys(led.columns), **{c: e[c] for c in (*AG.KEY, "player", "kickoff", "y", "result", "close_utc")}, "phase": "added", "_f": []})
        r["_f"].append(e["src"])
        r |= {f'cost_{e["src"]}': e["cost"], f'venue_{e["src"]}': e["venue"], f'utc_{e["src"]}': e["entry_utc"], f'clv_{e["src"]}': e["clv"], f'profit_{e["src"]}': e["profit"]}
    new = {f"{c}_{s}": pl.Utf8 if c in ("venue", "utc") else pl.Float64 for s in ADDED for c in ("cost", "venue", "utc", "clv", "profit")}
    out = []
    for k, r in by.items():
        opp = by.get((*k[:5], "Under" if k[5] == "Over" else "Over"), {}).get("_f", [])
        fl = r["_f"]
        out.append({**dict.fromkeys(new), **{c: v for c, v in r.items() if c != "_f"}, "srcs": "+".join(s for s in FLAGS if s in fl), "n_src": len(set(fl)), "opp": "+".join(s for s in FLAGS if s in opp)})
    num = {c: pl.Float64 for c in led.columns if c in ("y", "line") or c.startswith(("cost_", "clv_", "profit_", "close_over", "close_under"))}          # a column with no value yet has no type of its own
    return pl.DataFrame(out, schema={**led.schema, **num, "week": pl.Int64, "n_src": pl.Int64, "opp": pl.Utf8, "close_utc": pl.Utf8, "result": pl.Utf8, **new}).sort(["week", "kickoff", "game", "player", "market", "line", "side"])

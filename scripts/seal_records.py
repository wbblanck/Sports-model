"""Seal the live tracker CSVs in the hash-chained ledger, and check that nothing sealed has changed since.

Run by hand: no schedule, no workflow, no network.
    python scripts/seal_records.py status               what is sealed, what has grown or broken
    python scripts/seal_records.py seal                 seal every file that is new or has grown (refuses if a seal is broken)
    python scripts/seal_records.py seal --reseal FILE --reason "why"    accept a legitimate rewrite, on the record
    python scripts/seal_records.py verify               exit 1 if any sealed row was edited, removed or reordered

What a seal proves: from the moment it is written, the sealed rows have not changed. It does not prove a row was
written before kickoff for anything that existed before the first seal; that rests on the row's own run_utc.
Keep the chain's last hash somewhere outside GitHub (it is printed by every command): without an outside copy,
someone could rebuild the whole chain.

Two kinds of file (patterns below):
  append-only  runs, picks, props, best-price files: sealed as a hash of the first N rows in order. Appending is fine;
               editing, deleting or reordering a sealed row breaks the seal.
  graded       *_record_* files: rows are rewritten when results are graded, so they are sealed on the pick-time columns
               only (PICK_COLS: who, what side, what line and price, which run), as one hash per row. Grading,
               enrichment columns and re-sorting are fine; editing or removing a sealed pick breaks the seal.
Rows are compared by column name over the columns present at seal time, so later added columns do not break a seal,
but a sealed column that disappears does. Not sealed: mix_clv, the compare files, recap_ledger, and the wind/, outliers/
and engine_paper/ folders (engine paper fills have their own ledger).
`verify --expect-hash H --expect-n N` also catches the ledger's tail being cut off, which the chain alone cannot see:
pass the hash you saved outside GitHub.
Ledger records contain strings and integers only (the ledger refuses floats).
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from nflbet.engine import ledger  # noqa: E402

LIVE = ROOT / "data" / "live"
LEDGER = ROOT / "data" / "seals" / "seals.jsonl"
APPEND_ONLY = ("*_runs_*.csv", "*_picks_*.csv", "mix_props_*.csv", "*_bestprice_*.csv", "s1_yv_2026.csv")
GRADED = ("*_record_*.csv",)
# A graded file is sealed on these columns only (those present in it): the pick as it was recorded. Everything else
# (grades, enrichment such as injury notes or other books' prices, recast number formats) may change after the pick.
PICK_COLS = ("run_utc", "season", "week", "an_game_id", "game_id", "start_time", "home", "away", "game", "player",
             "player_id", "market", "side", "side_is_home", "line", "odds")


def kind_of(name: str) -> str | None:
    p = Path(name)
    if any(p.match(g) for g in GRADED):
        return "graded"
    if any(p.match(g) for g in APPEND_ONLY):
        return "append"
    return None


def read_rows(path: Path) -> tuple[list[str], list[dict]]:
    with path.open(newline="") as f:
        r = csv.DictReader(f)
        return list(r.fieldnames or []), list(r)


def row_hash(row: dict, cols: list[str]) -> str:
    return hashlib.sha256("\x1f".join(row.get(c) or "" for c in cols).encode()).hexdigest()


def prefix_hash(rows: list[dict], cols: list[str], n: int) -> str:
    h = hashlib.sha256()
    for r in rows[:n]:
        h.update(row_hash(r, cols).encode())
    return h.hexdigest()


def snapshot(path: Path) -> dict:
    """The ledger fields describing the file's current state (strings and integers only)."""
    kind = kind_of(path.name)
    cols, rows = read_rows(path)
    if kind == "graded":
        cols = [c for c in PICK_COLS if c in cols]
        return {"kind": kind, "cols": cols, "rows": len(rows), "row_hashes": sorted(row_hash(r, cols) for r in rows)}
    return {"kind": kind, "cols": cols, "rows": len(rows), "prefix": prefix_hash(rows, cols, len(rows))}


def check(path: Path, seal: dict) -> str | None:
    """None if the sealed rows are intact in the file now, else the reason they are not."""
    if seal.get("kind") == "retired":
        return None
    if not path.exists():
        return "file is missing"
    header, rows = read_rows(path)
    cols = seal["cols"]
    gone = [c for c in cols if c not in header]
    if gone:
        return f"sealed column(s) removed: {', '.join(gone)}"
    if seal["kind"] == "graded":
        have = Counter(row_hash(r, cols) for r in rows)
        lost = Counter(seal["row_hashes"]) - have
        return f"{sum(lost.values())} sealed row(s) edited or removed" if lost else None
    if len(rows) < seal["rows"]:
        return f"{seal['rows'] - len(rows)} sealed row(s) removed"
    if prefix_hash(rows, cols, seal["rows"]) != seal["prefix"]:
        return "a sealed row was edited or reordered"
    return None


def seals() -> dict[str, dict]:
    """Latest seal per file, after checking the chain itself."""
    ledger.verify(LEDGER)
    out: dict[str, dict] = {}
    if LEDGER.exists():
        import json
        for line in LEDGER.read_text().splitlines():
            rec = json.loads(line)["record"]
            out[rec["file"]] = rec
    return out


def files() -> list[Path]:
    return sorted(p for p in LIVE.glob("*.csv") if kind_of(p.name))


def commit() -> str:
    """HEAD, with '+dirty' when the working tree differs from it (the sealed files may not be in that commit)."""
    try:
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "data/live"], cwd=ROOT, capture_output=True,
                               text=True).stdout.strip()
        return head + ("+dirty" if head and dirty else "")
    except OSError:
        return ""


def report(live: list[Path], sealed: dict[str, dict]) -> tuple[list[str], list[str]]:
    broken, lines = [], []
    for p in live:
        s = sealed.get(p.name)
        if s is None:
            lines.append(f"  NEW     {p.name}")
            continue
        why = check(p, s)
        if why:
            broken.append(p.name)
            lines.append(f"  BROKEN  {p.name}: {why}")
        else:
            now = len(read_rows(p)[1])
            lines.append(f"  ok      {p.name}: {s['rows']} sealed" + (f", {now - s['rows']} new since" if now > s["rows"] and s["kind"] == "append" else ""))
    for name in sorted(set(sealed) - {p.name for p in live}):
        if sealed[name].get("kind") == "retired":
            lines.append(f"  retired {name}: {sealed[name].get('reseal_reason', '')}")
            continue
        broken.append(name)
        lines.append(f"  BROKEN  {name}: sealed file is missing (retire it with --reseal {name} --reason ...)")
    return broken, lines


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["status", "seal", "verify"])
    ap.add_argument("--reseal", metavar="FILE", help="accept a legitimate rewrite of this file (needs --reason)")
    ap.add_argument("--reason", default="")
    ap.add_argument("--expect-hash", default="", help="verify: the ledger's last hash as saved outside GitHub")
    ap.add_argument("--expect-n", type=int, default=-1, help="verify: the ledger's record count as saved outside GitHub")
    a = ap.parse_args(argv)
    sealed = seals()
    live = files()
    broken, lines = report(live, sealed)
    print("\n".join(lines) or "  no tracker files found")
    if a.cmd in ("status", "verify"):
        n, last = ledger.verify(LEDGER)
        print(f"ledger: {n} records, last hash {last}")
        if a.cmd == "verify" and ((a.expect_hash and a.expect_hash != last) or (a.expect_n >= 0 and a.expect_n != n)):
            print("FAILED: the ledger does not match the saved hash or count (records cut off or replaced)")
            return 1
        if a.cmd == "verify" and broken:
            print(f"FAILED: {len(broken)} file(s) no longer match their seal")
            return 1
        return 0
    if a.reseal and not a.reason.strip():
        sys.exit("refused: --reseal needs --reason")
    unresolved = [b for b in broken if b != a.reseal]
    if unresolved:
        sys.exit(f"refused: fix or explain broken seals first ({', '.join(unresolved)}); use --reseal FILE --reason ...")
    now = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    wrote = 0
    if a.reseal and a.reseal in sealed and a.reseal not in {p.name for p in live}:
        ledger.append(LEDGER, {"file": a.reseal, "kind": "retired", "sealed_utc": now, "commit": commit(),
                               "rows": 0, "reseal_reason": a.reason.strip()})
        wrote += 1
    for p in live:
        s = sealed.get(p.name)
        grown = s is None or s.get("kind") == "retired" or len(read_rows(p)[1]) != s["rows"] or p.name == a.reseal
        if not grown:
            continue
        rec = {"file": p.name, "sealed_utc": now, "commit": commit(), **snapshot(p)}
        if p.name == a.reseal:
            rec["reseal_reason"] = a.reason.strip()
        ledger.append(LEDGER, rec)
        wrote += 1
    n, last = ledger.verify(LEDGER)
    print(f"sealed {wrote} file(s); ledger: {n} records, last hash {last}")
    print("Copy that hash somewhere outside GitHub.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

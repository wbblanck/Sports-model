"""Simulator against a second closing line (docs/second_close_preregistration.md).
  check <lines.csv> <schedules.parquet> <scratch dir>   preconditions 1-5; writes <scratch>/preconditions.json
  run   <lines.csv> <schedules.parquet> <scratch dir>   refuses unless the preconditions passed for this exact file; writes
                                                         data/backtests/second_close.json and docs/second_close_results.md
Usage: PYTHONPATH=src python -I scripts/second_close_run.py check ...   (aggregates only are written to the repo; no per-game closes)"""
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from nflbet import config  # noqa: E402
from nflbet.gamesim import closing as CL, second_close as SC  # noqa: E402

BT = config.ROOT / "data" / "backtests"
ROWS = {1: "G2", 2: "G2 + Part A", 3: "G3", 4: "G3 + Part A", 5: "Step C engine", 6: "Step C engine + Part A",
        7: "Step C engine, factors centered on 2025", 8: "Step C engine + Part A, factors centered on 2025"}
PRIMARY_ROW = 3


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def frames():
    out = {}
    for k in ROWS:
        f = BT / f"gamesim_close_row{k}.parquet"
        out[k] = (pl.read_parquet(f).filter(pl.col("total_line").is_not_null()), sha(f))
    return out


def close_enough(a, b, path, tol, bad):
    if isinstance(a, dict):
        for k in a:
            close_enough(a[k], b[str(k)] if str(k) in b else b[k], f"{path}/{k}", tol, bad)
    elif a is None or b is None:
        if a != b:
            bad.append(path)
    elif isinstance(a, int) and "/n" in path[-3:] + "":
        if a != b:
            bad.append(path)
    elif abs(float(a) - float(b)) > tol:
        bad.append(path)


def check(lines_path, sched_path, scratch):
    scratch = Path(scratch)
    lines = SC.load_lines(lines_path)
    fr = frames()
    x3 = fr[PRIMARY_ROW][0]
    j = SC.join_close(x3, lines)                                    # precondition 1 (raises on any miss)
    res = {"lines_sha256": sha(lines_path), "games": j.height, "frame_sha256": {ROWS[k]: v[1] for k, v in fr.items()}}
    alt = SC.with_alt_close(j, quoted=False)
    d_sp = (alt["spread_line"] - x3["spread_line"]).to_numpy()
    d_tot = (alt["total_line"] - x3["total_line"]).to_numpy()
    res["spread_identical"], res["spread_different"] = int((d_sp == 0).sum()), int((d_sp != 0).sum())
    res["total_identical"], res["total_different"] = int((d_tot == 0).sum()), int((d_tot != 0).sum())
    res["max_abs_spread_gap"], res["max_abs_total_gap"] = float(np.abs(d_sp).max()), float(np.abs(d_tot).max())
    res["lines_spread_mae"] = float(np.abs(alt["spread_line"].to_numpy() - x3["result"].to_numpy()).mean())
    res["nflverse_spread_mae"] = float(np.abs(x3["spread_line"].to_numpy() - x3["result"].to_numpy()).mean())
    res["pre3_pass"] = (res["spread_identical"] == 734 and res["spread_different"] == 289 and res["max_abs_spread_gap"] == 5.5
                        and abs(res["lines_spread_mae"] - 9.5391) <= 0.0005)
    # precondition 4: identity against the committed registered record, quoted prices
    reg = json.loads((BT / "gamesim_close_compare.json").read_text())
    bad, worst = [], 0.0
    for k, name in ROWS.items():
        x = fr[k][0]
        for kind, fn in (("spread", CL.spread_metrics), ("total", CL.total_metrics)):
            new = fn(x)
            try:
                close_enough(json.loads(json.dumps(new, default=str)), reg[name][kind], f"{name}/{kind}", 0.0005, bad)
            except KeyError as e:
                bad.append(f"{name}/{kind}/{e}")
    res["pre4_mismatches"], res["pre4_pass"] = bad, not bad
    # precondition 5: listing (ids and buckets only)
    big = np.where((np.abs(d_sp) >= 3.0) | (np.abs(d_tot) >= 3.0))[0]
    res["pre5_count_gap_ge_3"] = int(len(big))
    (scratch / "pre5_game_ids.txt").write_text("\n".join(x3["game_id"].to_numpy()[big]))
    res["timestamp_examples_dtype"] = str(lines["home_spread_last_timestamp"].dtype)
    res["all_pass"] = bool(res["pre3_pass"] and res["pre4_pass"])
    (scratch / "preconditions.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({k: v for k, v in res.items() if k not in ("frame_sha256",)}, indent=1))


if __name__ == "__main__":
    cmd, lp, sp, sd = sys.argv[1:5]
    {"check": check}[cmd](lp, sp, sd)

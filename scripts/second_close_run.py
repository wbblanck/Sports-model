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


def kickoff(sched_path):
    s = pl.read_parquet(sched_path, columns=["game_id", "gameday", "gametime"]).drop_nulls()
    ko = s.with_columns((pl.col("gameday") + " " + pl.col("gametime")).str.to_datetime("%Y-%m-%d %H:%M").dt.replace_time_zone("America/New_York")
                        .dt.convert_time_zone("UTC").alias("kickoff"))
    return ko.select("game_id", "kickoff")


def hours_before(ts_col, df):
    t = df[ts_col].str.to_datetime(time_zone="UTC", strict=False)
    return ((df["kickoff"] - t).dt.total_seconds() / 3600.0)


def bucket(h):
    if h is None or (isinstance(h, float) and np.isnan(h)):
        return "no timestamp"
    return "after kickoff" if h < 0 else "0-1h" if h < 1 else "1-6h" if h < 6 else "6-24h" if h < 24 else "over 24h"


def sub(x, kind, t=1.5):
    """Compact summary at flat -110: games, MAEs, T3 at t."""
    if x.height == 0:
        return {"n": 0}
    f, c, m = (x[k].to_numpy().astype(float) for k in (("fair", "spread_line", "result") if kind == "spread" else ("sim_total", "total_line", "total")))
    cl = (x["season"].to_numpy() * 100 + x["week"].to_numpy()).astype(int)
    sel, pnl, won, push = CL.side_bets(f, c, m, np.full(len(f), -110.0), np.full(len(f), -110.0), t)
    return {"games": x.height, "mae_sim": float(np.abs(f - m).mean()), "mae_close": float(np.abs(c - m).mean()), "t3": SC._row(sel, pnl, won, push, cl)}


def run(lines_path, sched_path, scratch):
    pre = json.loads((Path(scratch) / "preconditions.json").read_text())
    assert pre["all_pass"] and pre["lines_sha256"] == sha(lines_path), "preconditions not passed for this file"
    lines = SC.load_lines(lines_path)
    fr = frames()
    ko = kickoff(sched_path)
    out = {"lines_sha256": pre["lines_sha256"], "nfelomarket_data_commit": "6affd4f07f90670d1347eeaf1fb73444b80d9928", "frame_sha256": pre["frame_sha256"],
           "preconditions": {k: v for k, v in pre.items() if k not in ("frame_sha256",)}, "rows": {}}
    js = {k: SC.join_close(fr[k][0], lines) for k in ROWS}
    out["fallbacks"] = SC.quoted_fallbacks(js[PRIMARY_ROW])
    x3 = fr[PRIMARY_ROW][0]
    j3 = js[PRIMARY_ROW].join(ko, on="game_id", how="left")
    first, alt = SC.flat_prices(x3), SC.with_alt_close(js[PRIMARY_ROW], quoted=False)
    sh = SC.Shared(x3)
    out["primary"] = SC.primary(first, alt, sh)
    # sensitivity: staleness (a) and legacy (b)
    h_sp, h_tot = hours_before("home_spread_last_timestamp", j3), hours_before("total_line_last_timestamp", j3)
    stale = ((h_sp > 6) | (h_tot > 6)).fill_null(False).to_numpy()
    legacy = ((j3["home_spread_last_source"] == "legacy") | (j3["total_line_last_source"] == "legacy")).fill_null(False).to_numpy()
    out["sensitivity"] = {}
    for name, keep in (("a_exclude_timestamp_over_6h_before_kickoff", ~stale), ("b_exclude_legacy", ~legacy)):
        xf, xa = first.filter(pl.Series(keep)), alt.filter(pl.Series(keep))
        r = SC.primary(xf, xa, SC.Shared(xf))
        out["sensitivity"][name] = {"games": int(keep.sum()), **{k: {kk: v[kk] for kk in ("first", "alt", "diff", "lo", "hi", "n_first", "n_alt") if kk in v} for k, v in r.items()}}
    # descriptive 1: all rows, both closes, quoted and flat
    for k, name in ROWS.items():
        x = fr[k][0]
        ax_q, ax_f = SC.with_alt_close(js[k], True), SC.with_alt_close(js[k], False)
        out["rows"][name] = {"first_quoted": {"spread": CL.spread_metrics(x), "total": CL.total_metrics(x)},
                             "first_flat": {"spread": CL.spread_metrics(SC.flat_prices(x)), "total": CL.total_metrics(SC.flat_prices(x))},
                             "alt_quoted": {"spread": CL.spread_metrics(ax_q), "total": CL.total_metrics(ax_q)},
                             "alt_flat": {"spread": CL.spread_metrics(ax_f), "total": CL.total_metrics(ax_f)}}
        print("row", name, flush=True)
    # descriptive 2: fixed bet sets, G3
    cl3 = (x3["season"].to_numpy() * 100 + x3["week"].to_numpy()).astype(int)
    c1s, c2s = x3["spread_line"].to_numpy().astype(float), alt["spread_line"].to_numpy().astype(float)
    c1t, c2t = x3["total_line"].to_numpy().astype(float), alt["total_line"].to_numpy().astype(float)
    fx = {}
    for kind, (c1, c2, ts) in (("spread", (c1s, c2s, CL.SPREAD_T)), ("total", (c1t, c2t, CL.TOTAL_T))):
        f = x3["fair" if kind == "spread" else "sim_total"].to_numpy().astype(float)
        for t in ts:
            s1, s2 = np.abs(f - c1) >= t, np.abs(f - c2) >= t
            same = s1 & s2 & ((f > c1) == (f > c2))
            fx[f"{kind}_t{t}"] = {"bets_first": int(s1.sum()), "bets_alt": int(s2.sum()), "same_side_both": int(same.sum()),
                                  "chosen_first_graded_alt": SC.fixed_bet_set(x3, c1, c2, kind, t, cl3), "chosen_first_graded_first": SC.fixed_bet_set(x3, c1, c1, kind, t, cl3),
                                  "chosen_alt_graded_first": SC.fixed_bet_set(x3, c2, c1, kind, t, cl3), "chosen_alt_graded_alt": SC.fixed_bet_set(x3, c2, c2, kind, t, cl3)}
    out["fixed_bet_sets_G3"] = fx
    # descriptive 3: result on close1 and (close2 - close1)
    reg = {}
    for kind, (c1, c2, y) in (("spread", (c1s, c2s, x3["result"].to_numpy().astype(float))), ("total", (c1t, c2t, x3["total"].to_numpy().astype(float)))):
        for label, m in (("pooled", np.ones(len(c1), bool)), ("closes_differ", c1 != c2)):
            X = np.c_[np.ones(m.sum()), c1[m], (c2 - c1)[m]]
            b, lo, hi = SC.ols_boot(y[m], X, cl3[m])
            reg[f"{kind}_{label}"] = {"games": int(m.sum()), "coef_names": ["intercept", "close1", "close2_minus_close1"], "coef": b.tolist(), "lo": lo.tolist(), "hi": hi.tolist()}
    out["regression_G3"] = reg
    # descriptive 4: splits for G3, flat
    splits = {}
    def add(name, keep_sp, keep_tot=None):
        keep_tot = keep_sp if keep_tot is None else keep_tot
        splits[name] = {"spread": {"first": sub(first.filter(pl.Series(keep_sp)), "spread"), "alt": sub(alt.filter(pl.Series(keep_sp)), "spread")},
                        "total": {"first": sub(first.filter(pl.Series(keep_tot)), "total"), "alt": sub(alt.filter(pl.Series(keep_tot)), "total")}}
    add("spread/total closes identical", c1s == c2s, c1t == c2t)
    add("spread/total closes differ", c1s != c2s, c1t != c2t)
    for s in SC.SEASONS:
        add(f"season {s}", (x3["season"] == s).to_numpy())
    for lab in sorted({str(v) for v in j3["home_spread_last_source"].to_list()}):
        add(f"spread source {lab}", (j3["home_spread_last_source"].cast(pl.String).fill_null("None") == lab).to_numpy() if lab != "None" else j3["home_spread_last_source"].is_null().to_numpy(),
            (j3["total_line_last_source"].cast(pl.String).fill_null("None") == lab).to_numpy() if lab != "None" else j3["total_line_last_source"].is_null().to_numpy())
    out["splits_G3"] = splits
    # descriptive 5-6: staleness and gap distribution
    out["staleness_hours_before_kickoff"] = {"spread": dict(zip(*np.unique([bucket(v) for v in h_sp.to_list()], return_counts=True))),
                                             "total": dict(zip(*np.unique([bucket(v) for v in h_tot.to_list()], return_counts=True)))}
    out["staleness_hours_before_kickoff"] = {k: {a: int(b) for a, b in v.items()} for k, v in out["staleness_hours_before_kickoff"].items()}
    gap = lambda d: {str(a): int(b) for a, b in zip(*np.unique(np.round(d * 2) / 2, return_counts=True))}
    out["gap_distribution"] = {"spread_alt_minus_first": gap(c2s - c1s), "total_alt_minus_first": gap(c2t - c1t)}
    (BT / "second_close.json").write_text(json.dumps(out, indent=1, default=str))
    print("wrote", BT / "second_close.json")


if __name__ == "__main__":
    cmd, lp, sp, sd = sys.argv[1:5]
    {"check": check, "run": run}[cmd](lp, sp, sd)

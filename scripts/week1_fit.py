"""Week-1 term fit and scoring (docs/week1_term_preregistration.md).
  explore   fits (a, b) on 2017-2021 week 1 (full, a alone, b alone, 2020 excluded, market target), power, expanding window 2019-2021 (descriptive);
            writes data/backtests/week1_explore.json
  confirm   2022-2025 week 1, run once with the frozen explore coefficients; refuses to run if its output exists; writes data/backtests/week1_confirm.json
  desc2026  2026 week 1, descriptive, frozen explore coefficients
Needs data/backtests/week1_fair_<mode>.parquet (scripts/week1_fair.py). Usage: PYTHONPATH=src python scripts/week1_fit.py explore|confirm|desc2026"""
import json
import sys

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import week1 as W

BT = config.ROOT / "data" / "backtests"
PIECES = {"bundle": ("a", "b"), "W1a_alone": ("a",), "W1b_alone": ("b",)}


def load(mode):
    return pl.read_parquet(BT / f"week1_fair_{mode}.parquet").sort("game_id")


def arrs(x):
    return x["fair"].to_numpy(), x["neutral"].to_numpy(), x["result"].to_numpy().astype(float)


def expanding(x, first, last, terms=("a", "b")):
    """Fit on all earlier seasons in x, score each season in first..last; returns per-season stats and the pooled row."""
    out, f_all, r_all, a_all = {}, [], [], []
    for s in range(first, last + 1):
        tr, te = x.filter(pl.col("season") < s), x.filter(pl.col("season") == s)
        if te.height == 0 or tr.height == 0:
            continue
        f, n, r = arrs(tr)
        fit = W.fit(f, n, r, terms)
        ft, nt, rt = arrs(te)
        adj = W.adjust(ft, nt, fit["coef"])
        out[str(s)] = {"coef": fit["coef"], **W.paired(rt, ft, adj)}
        f_all.append(ft); r_all.append(rt); a_all.append(adj)
    pooled = W.paired(np.concatenate(r_all), np.concatenate(f_all), np.concatenate(a_all)) if r_all else None
    return {"by_season": out, "pooled": pooled}


def explore():
    out_path = BT / "week1_explore.json"
    if out_path.exists():
        raise SystemExit(f"{out_path} exists; refusing to overwrite")
    x = load("explore")
    f, n, r = arrs(x)
    res = {"n_games": int(x.height), "games_by_season": {str(k): v for k, v in x.group_by("season").len().sort("season").iter_rows()}}
    for name, terms in PIECES.items():
        fit = W.fit(f, n, r, terms)
        res[name] = {**fit, "in_sample": W.paired(r, f, W.adjust(f, n, fit["coef"]))}
    x20 = x.filter(pl.col("season") != 2020)
    f2, n2, r2 = arrs(x20)
    fit20 = W.fit(f2, n2, r2)
    res["bundle_ex2020"] = {**fit20, "n": int(x20.height)}
    res["fair_mean_residual"] = float((r - f).mean())
    res["fair_mae"] = float(np.abs(r - f).mean())
    res["close_mae"] = float(np.abs(r - x["spread_line"].to_numpy()).mean())
    # market target: close minus fair on the same terms (descriptive)
    mt = W.fit(f, n, x["spread_line"].to_numpy().astype(float))
    res["market_target"] = mt
    res["expanding_2019_2021"] = expanding(x, 2019, 2021)
    # power: SD of per-game MAE change (in-sample, explore) -> smallest detectable change at two-sided 0.05, 80% power, 2022-2025 week-1 count
    fit = W.fit(f, n, r)
    d = np.abs(r - W.adjust(f, n, fit["coef"])) - np.abs(r - f)
    n_conf = 65
    res["power"] = {"sd_per_game_mae_change_in_sample": float(d.std(ddof=1)), "n_confirm_games": n_conf,
                    "min_detectable_mae_change": float(2.8 * d.std(ddof=1) / np.sqrt(n_conf)),
                    "note": "in-sample SD on explore games, normal approximation with 2.8 = 1.96 + 0.84"}
    out_path.write_text(json.dumps(res, indent=1))
    print(json.dumps({k: res[k] for k in ("n_games", "games_by_season", "bundle", "W1a_alone", "W1b_alone", "bundle_ex2020", "power")}, indent=1))


def scored(x, coef, terms_label):
    f, n, r = arrs(x)
    adj = W.adjust(f, n, coef)
    return {"coef": coef, **W.paired(r, f, adj)}


def confirm(mode):
    out_path = BT / f"week1_{mode}.json"
    if out_path.exists():
        raise SystemExit(f"{out_path} exists; refusing to overwrite")
    ex = json.loads((BT / "week1_explore.json").read_text())
    x = load(mode)
    f, n, r = arrs(x)
    res = {"n_games": int(x.height), "games_by_season": {str(k): v for k, v in x.group_by("season").len().sort("season").iter_rows()}}
    for name in PIECES:
        res[name] = scored(x, ex[name]["coef"], name)
    res["bundle_ex2020_fit"] = scored(x, ex["bundle_ex2020"]["coef"], "ex2020")
    res["by_season"] = {str(s): scored(x.filter(pl.col("season") == s), ex["bundle"]["coef"], "bundle") for s in sorted(set(x["season"].to_list()))}
    res["fair_mean_residual"] = float((r - f).mean())
    res["fair_mae"] = float(np.abs(r - f).mean())
    res["close_mae"] = float(np.abs(r - x["spread_line"].to_numpy()).mean())
    adj = W.adjust(f, n, ex["bundle"]["coef"])
    res["adjusted_mae_vs_close"] = float(np.abs(adj - x["spread_line"].to_numpy()).mean())
    res["fair_mae_vs_close"] = float(np.abs(f - x["spread_line"].to_numpy()).mean())
    if mode == "confirm":
        allx = pl.concat([load("explore"), x]).sort("game_id")
        res["expanding_2019_2025"] = expanding(allx, 2019, 2025)
    out_path.write_text(json.dumps(res, indent=1))
    print(json.dumps({k: res[k] for k in ("n_games", "bundle")}, indent=1))


if __name__ == "__main__":
    {"explore": explore, "confirm": lambda: confirm("confirm"), "desc2026": lambda: confirm("desc2026")}[sys.argv[1]]()

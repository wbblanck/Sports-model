"""The eight slow Market Hawk models with the fixes of docs/mh_training.md.

    python scripts/mh_training_slow.py tabpfn classes <season ...>     touchdowns, passing touchdowns, interceptions with TabPFN's classifier
    python scripts/mh_training_slow.py tabpfn longest                  longest plays, 2019-2026, first port's regressor
    python scripts/mh_training_slow.py tft                             the transformer on the longest plays, 2019-2026, 5 seeds
    python scripts/mh_training_slow.py choose                          classifier or regressor, on 2019-2021
    python scripts/mh_training_slow.py report                          old against new, 2024, 2025 and 2026 weeks 1-15, once

One file per prop type and season (and seed) in data/cache/mh_training/slow/, so an interrupted run goes on where it stopped. SAVED: the first port's files.
"""
from __future__ import annotations

import json
import os
import sys
import time

os.environ.setdefault("TABPFN_ALLOW_CPU_LARGE_DATASET", "true")

import numpy as np
import polars as pl

import mh_training as T
import mh_training_eval as V

OUT = T.HERE / "slow"
SAVED = T.ROOT / "data" / "cache" / "allmodels"
SMALL, LONGEST = ("pass_td", "pass_int", "tds"), ("long_cmp", "long_rush", "long_rec")
SEASONS, TOP, SEEDS = range(2019, 2027), 6, 5
BLENDS = {"c1": ("ridge_v3", "xgb_v3", "tabpfn_v2"), "c2": ("xgb_v3", "tabpfn_v2"), "c3": ("ridge_v3", "tabpfn_v2"),
          "c6": ("ridge_v3", "xgb_v3", "xgb_v3_huber", "xgb_v3_shallow", "tabpfn_v2"), "r_tft": ("oa_mkt", "tft_v1"), "r_lgbm_tft": ("oa_mkt", "lgbm", "tft_v1")}
MODELS = ("tabpfn_v2", "tft_v1", *BLENDS)


def classifier():
    from allmodels_explore4 import ESTIMATORS, SEED
    from tabpfn import TabPFNClassifier
    from tabpfn.constants import ModelVersion
    return TabPFNClassifier.create_default_for_version(ModelVersion.V2, device="cpu", n_estimators=ESTIMATORS, random_state=SEED, memory_saving_mode=False)


def mean_of_classes(model, X: np.ndarray) -> np.ndarray:
    """Expected count: outcome times its chance, summed."""
    p = np.concatenate([model.predict_proba(X[i:i + 2000]) for i in range(0, len(X), 2000)])
    return p @ np.asarray(model.classes_, float)


def tabpfn(markets: tuple, seasons, small: bool) -> None:
    import allmodels_explore as E1
    from allmodels_explore4 import model as regressor
    from nflbet.propsml import arms as P
    df, g = pl.read_parquet(T.FRAME), pl.read_parquet(T.INPUTS)
    OUT.mkdir(parents=True, exist_ok=True)
    for m in markets:
        d, y = E1.rows_of(df, m)
        X, season = E1.blocks(d, m, g)["v3"].astype("float32"), d["season"].to_numpy()
        for s in seasons:
            f = OUT / f"tabpfn_{m}_{s}.npy"
            if f.exists():
                continue
            t0, tr = time.time(), np.flatnonzero(season < s)
            ctx, new = tr[P.context_rows(len(tr))], X[season == s]
            if small:
                p = mean_of_classes(classifier().fit(X[ctx], np.minimum(y[ctx], TOP).astype(int)), new)
            else:
                r = regressor()
                r.memory_saving_mode = False
                r.fit(X[ctx], y[ctx])
                p = np.concatenate([r.predict(new[i:i + 2000]) for i in range(0, len(new), 2000)])
            np.save(f, p)
            print(f"tabpfn {m} {s}: {len(new)} rows ({time.time() - t0:.0f} s)", flush=True)


def tft() -> None:
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor

    import allmodels_explore as E1
    import allmodels_tft as TF
    OUT.mkdir(parents=True, exist_ok=True)
    df, g, hist, jobs = pl.read_parquet(T.FRAME), pl.read_parquet(T.INPUTS), TF.history(range(2010, 2027)), []
    for m in LONGEST:
        d, y = E1.rows_of(df, m)
        path = OUT / f"tft_{m}.npz"
        seq, mask = TF.sequences(hist.with_columns(stat=TF.stat_column(m)), d)
        np.savez(path, static=E1.blocks(d, m, g)["all"].astype(np.float32), seq=seq, mask=mask, y=y.astype(np.float32), season=d["season"].to_numpy())
        jobs += [(m, s, k, str(path), False) for s in SEASONS for k in range(SEEDS) if not (OUT / f"tft_{m}_{s}_{k}.npy").exists()]
    t0 = time.time()
    with ProcessPoolExecutor(int(os.environ.get("TFT_WORKERS", 4)), mp_context=mp.get_context("spawn"), initializer=TF.init) as ex:
        for (m, s, k, *_), pred, epochs, secs in ex.map(TF.job, jobs):
            np.save(OUT / f"tft_{m}_{s}_{k}.npy", pred)
            print(f"tft {m} {s} seed {k}: {epochs} epochs, {secs:.0f} s (total {time.time() - t0:.0f} s)", flush=True)


def saved(model: str, m: str, s: int, new: bool) -> np.ndarray:
    """Forecasts of one season. new: this file's, where there are any."""
    if model == "tabpfn_v2":
        mine = OUT / f"tabpfn_{m}_{s}.npy"
        return np.load(mine if new else SAVED / "tabpfn" / f"{m}_{s}.npy")
    name = (lambda k: OUT / f"tft_{m}_{s}_{k}.npy") if m in LONGEST else (lambda k: SAVED / "tft" / f"{m}_{s}_{k}.npy")
    return np.mean([np.load(name(k)) for k in range(SEEDS)], axis=0)


def choose() -> None:
    set_ = json.loads(T.SETTINGS.read_text())
    for m in SMALL:
        d = V.new_forecasts(m, max(T.CHOOSE))
        s, y = d["season"].to_numpy(), d["outcome"].to_numpy()
        v = {}
        for lab, new in (("regressor", False), ("classifier", True)):
            f = np.concatenate([saved("tabpfn_v2", m, t, new) for t in T.CHOOSE])
            v[lab] = round(float(((f - y) ** 2).mean()), 6)
        set_[m]["tabpfn_v2"] = {"chosen": min(v, key=v.get), "tried": v}
        print(m, set_[m]["tabpfn_v2"], {t: round(float(saved("tabpfn_v2", m, t, True).mean()), 3) for t in T.CHOOSE}, flush=True)
    T.SETTINGS.write_text(json.dumps(set_, separators=(",", ":")) + "\n")


def forecasts(m: str, d: pl.DataFrame, new: bool) -> dict:
    """The eight models' forecasts for the rows of d (2019 on). On the longest plays there is only the new training."""
    set_ = json.loads(T.SETTINGS.read_text())[m]
    parts = {n: d[n].to_numpy() for n in V.MODELS} if new else V.old_forecasts(m, d)
    use = m in LONGEST or (new and set_.get("tabpfn_v2", {}).get("chosen") == "classifier")
    yrs = sorted(d["season"].unique())
    parts["tabpfn_v2"] = np.concatenate([saved("tabpfn_v2", m, s, use) for s in yrs])
    parts["tft_v1"] = np.concatenate([saved("tft_v1", m, s, new) for s in yrs])
    return {n: np.mean([parts[p] for p in BLENDS.get(n, (n,))], axis=0) for n in MODELS}


def report() -> None:
    seasons, got, extra = (2024, 2025, 2026), {}, {}
    set_ = json.loads(T.SETTINGS.read_text())
    for m in V.ORDER:
        d = V.new_forecasts(m, 2026)
        y, s, k = d["outcome"].to_numpy(), d["season"].to_numpy(), d["season"].to_numpy() * 100 + d["week"].to_numpy()
        level, fresh = set_[m].get("level", {}).get("chosen") == "level", forecasts(m, d, True)
        base = V.scores(m, d["ridge_v3"].to_numpy(), y, s, seasons)
        old = None if m in LONGEST else forecasts(m, d, False)
        for n in MODELS:
            a = base if old is None else V.scores(m, old[n], y, s, seasons)
            r = pl.DataFrame({"week": k, "old": a, "new": V.scores(m, fresh[n], y, s, seasons, level)}).filter(pl.col("old").is_not_nan())
            r = r.group_by("week").agg(pl.len().alias("n"), pl.col("old").sum(), pl.col("new").sum())
            (extra if old is None else got)[n, m] = {w: (c, o, e) for w, c, o, e in r.rows()}
        print(m, flush=True)
    out = {"old_vs_new": V.summarize(got, seasons, MODELS), "longest_vs_ridge_v3": V.summarize(extra, seasons, MODELS)}
    (T.ROOT / "data" / "backtests" / "mh_training_slow.json").write_text(json.dumps(out, separators=(",", ":")) + "\n")
    for lab, r in out.items():
        print(lab, r["all"])
        for g in ("model", "market"):
            for n, v in r[g].items():
                print(f"  {n:14s} {v['change_pct']:+.2f}% [{v['low']:+.2f}, {v['high']:+.2f}] chance better {v['chance_better']:.3f}")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "tabpfn":
        tabpfn(SMALL, [int(x) for x in a[2:]] or SEASONS, True) if a[1] == "classes" else tabpfn(LONGEST, SEASONS, False)
    else:
        {"tft": tft, "choose": choose, "report": report}[a[0]]()

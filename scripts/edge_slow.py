"""The slow models' chances for the edge audit's lines: TabPFN (T-props-1, T-props-2, tabpfn_v2), TabICLv2 and the small transformer (tft_v1).
Same settings and saved contexts as before; only players with a saved line are asked about.

    python scripts/edge_slow.py arms <old|2026> <T-props-1|T-props-2|TabICLv2>     -> data/cache/edge_audit/<era>/scores/slow_<model>__<market>.parquet
    python scripts/edge_slow.py tabpfn                                             -> data/cache/allmodels/tabpfn/<market>_<season>.npy, 2019-2026
    python scripts/edge_slow.py tft                                                -> data/cache/allmodels/tft/<market>_<season>_<seed>.npy, 2019-2026
    python scripts/edge_slow.py blends <old|2026>                                  tabpfn_v2, tft_v1 and the six blends that use them, as chances

The six main stats use the frozen context rows where a model was frozen (T-props-1: four stats, T-props-2: six, TabICLv2: receiving yards). For the other
stats the context is the model's own rule applied to the fit seasons 2018-2021. T-props-1 and TabICLv2 are asked with the usage shares known before the game."""
from __future__ import annotations

import os
import sys
import time

import numpy as np
import polars as pl

import edge_chances as EC
from nflbet.config import ROOT

BT, SAVED = ROOT / "data" / "backtests", ROOT / "data" / "cache" / "allmodels"
CONTEXT = {"T-props-1": "tabpfn_T-props-1", "T-props-2": "tabpfn_T-props-2", "TabICLv2": "tabicl_I-props-1"}


def arms(era: str, model: str) -> None:
    A, L, E1, AM = EC.setup(era)
    import arms_events_explore as AE
    import engine_b_tune as T
    from nflbet.propsml import arms as P, bakeoff as B
    z = np.load(BT / f"props_{CONTEXT[model]}_context.npz")
    six = {"fit": T.load(T.FIT), "tune": T.load(L.TUNE), "test": T.load(L.SEASONS)}
    new = A.engine_frame("B-1.2")
    asked = pl.read_parquet(EC.HERE / "lines.parquet").select("player_id", "game_id", "market").unique()
    for m in (sys.argv[4].split(",") if len(sys.argv) > 4 else [m for m in A.MARKETS if m not in ("tds", "long_rec", "long_rush", "long_cmp")]):
        out = A.OUT / "scores" / f"slow_{model}__{m}.parquet"
        if out.exists():
            continue
        t0 = time.time()
        fit, _, d, X, col, kmax = L.arm_frames(m, six, new, True)
        d = d.join(asked.filter(pl.col("market") == m).drop("market"), on=["player_id", "game_id"], how="semi")
        Xn = X(d)
        if f"{m}|X" in z.files:
            cx, cy = z[f"{m}|X"], z[f"{m}|y"]
        else:
            cx, cy = X(fit).astype("float32"), fit[col].to_numpy().astype(float)
        if model == "TabICLv2":
            cdf = B.TabICLDist().fit(cx, cy).cdf(Xn.astype("float32"), kmax)
        else:
            t = P.TabPFNDist()
            t.model.memory_saving_mode = False                        # same answers (checked: largest difference 0.0), about twice as fast
            if f"{m}|X" in z.files:                                   # as FrozenT does: the saved rows are the whole context
                t.model.fit(cx, cy)
            else:
                t.fit(cx, cy)
            cdf = t.cdf(Xn if f"{m}|X" in z.files else Xn.astype("float32"), kmax, chunk=6000)
        A.scored(model, m, d, A.cdf_score(m, cdf, A.truth(m, d))).write_parquet(out)
        print(f"{model} {m}: context {len(cy)}, {d.height} rows ({time.time() - t0:.0f} s)", flush=True)


SEASONS = range(2019, 2027)
STATS = ("pass_att", "pass_cmp", "pass_yds", "pass_td", "pass_int", "rush_att", "rush_yds", "rec", "rec_yds", "pass_rush_yds", "rush_rec_yds")
BLENDS = {"c1": ("ridge_v3", "xgb_v3", "tabpfn_v2"), "c2": ("xgb_v3", "tabpfn_v2"), "c3": ("ridge_v3", "tabpfn_v2"),            # allmodels_blends.BLENDS
          "c6": ("ridge_v3", "xgb_v3", "xgb_v3_huber", "xgb_v3_shallow", "tabpfn_v2"), "r_tft": ("oa_mkt", "tft_v1"), "r_lgbm_tft": ("oa_mkt", "lgbm", "tft_v1")}


def table(m: str):
    A, L, E1, AM = EC.setup("2026")
    games = pl.read_parquet(EC.INPUTS["2026"])
    d, y = E1.rows_of(A.frame(), m)
    return E1, AM, games, d, y


def tabpfn() -> None:
    """allmodels_explore4's loop run on through 2026; saved files are kept. A season's forecasts are for all its rows, since later seasons learn the spread of
    misses from them."""
    import allmodels_explore4 as E4
    from nflbet.propsml import arms as P
    reg = E4.model()
    reg.memory_saving_mode = False
    (SAVED / "tabpfn").mkdir(parents=True, exist_ok=True)
    for m in (sys.argv[2].split(",") if len(sys.argv) > 2 else STATS):
        todo = [s for s in SEASONS if not (SAVED / "tabpfn" / f"{m}_{s}.npy").exists()]
        if not todo:
            continue
        E1, AM, games, d, y = table(m)
        X, season = E1.blocks(d, m, games)["v3"].astype("float32"), d["season"].to_numpy()
        for s in todo:
            t0 = time.time()
            tr = np.flatnonzero(season < s)
            ctx = tr[P.context_rows(len(tr))]
            reg.fit(X[ctx], y[ctx])
            new = X[season == s]
            np.save(SAVED / "tabpfn" / f"{m}_{s}.npy", np.concatenate([reg.predict(new[i:i + 2000]) for i in range(0, len(new), 2000)]))
            print(f"tabpfn_v2 {m} {s}: {len(new)} rows ({time.time() - t0:.0f} s)", flush=True)


def tft() -> None:
    """allmodels_tft's fits run on through 2026."""
    import multiprocessing as mp
    from concurrent.futures import ProcessPoolExecutor

    import allmodels_tft as TF
    out, jobs = SAVED / "tft", []
    out.mkdir(parents=True, exist_ok=True)
    hist = TF.history(range(2010, 2027))
    for m in STATS:
        todo = [(s, k) for s in SEASONS for k in range(TF.SEEDS) if not (out / f"{m}_{s}_{k}.npy").exists()]
        if not todo:
            continue
        path = EC.HERE / f"tft_{m}.npz"
        E1, AM, games, d, y = table(m)
        if not path.exists():
            static = E1.blocks(d, m, games)["all"].astype(np.float32)
            seq, mask = TF.sequences(hist.with_columns(stat=TF.stat_column(m)), d)
            np.savez(path, static=static, seq=seq, mask=mask, y=y.astype(np.float32), season=d["season"].to_numpy())
        jobs += [(m, s, k, str(path), m not in AM.YARDS) for s, k in todo]
    print(f"{len(jobs)} fits to run", flush=True)
    t0 = time.time()
    with ProcessPoolExecutor(int(os.environ.get("TFT_WORKERS", 4)), mp_context=mp.get_context("spawn"), initializer=TF.init) as ex:
        for (m, s, k, *_), pred, epochs, secs in ex.map(TF.job, jobs):
            np.save(out / f"{m}_{s}_{k}.npy", pred)
            print(f"tft {m} {s} seed {k}: {epochs} epochs, {secs:.0f} s (total {time.time() - t0:.0f} s)", flush=True)


def blends(era: str) -> None:
    """The two models and their six blends as chances: misses of 2019 to the season before give the spread, as for every other forecast."""
    A, L, E1, AM = EC.setup(era)
    import allmodels_explore3 as E3
    import allmodels_tft as TF
    games, parts = pl.read_parquet(EC.INPUTS["2026"]), []
    for m in STATS:
        d, y = E1.rows_of(A.frame(), m)
        d, season = d.with_row_index("_r"), d["season"].to_numpy()
        past = pl.read_parquet(L.SRC / "mh" / f"{m}.parquet")
        need = [n for n in {q for b in BLENDS.values() for q in b} if n in past.columns]
        j = d.select("player_id", "game_id").join(past.select("player_id", "game_id", *need), on=["player_id", "game_id"], how="left", maintain_order="left")
        P = {n: j[n].to_numpy().astype(float).copy() for n in need}
        if max(A.TEST) == 2026:                                       # 2026 forecasts of the quick parts, as in edge_chances.mh
            X, te = E1.blocks(d, m, games), season == 2026
            got = {k: v for k, v in E1.forecast(d, y, X, 2026).items() if v is not None}
            E1.FORECAST, keep = (2026,), E1.FORECAST
            extra = E3.forecasts(d, y, X, E3.MAIN)
            E1.FORECAST = keep
            for n in need:
                P[n][te] = got[n] if n in got else extra[n][te]
        for n, f in (("tabpfn_v2", lambda s: np.load(SAVED / "tabpfn" / f"{m}_{s}.npy")),
                     ("tft_v1", lambda s: np.mean([np.load(SAVED / "tft" / f"{m}_{s}_{k}.npy") for k in range(TF.SEEDS)], axis=0))):
            P[n] = np.full(len(season), np.nan)
            for s in range(2019, max(A.TEST) + 1):
                try:
                    P[n][season == s] = f(s)
                except FileNotFoundError:
                    print("no saved forecast:", n, m, s, flush=True)
        P.update({n: np.mean([P[q] for q in b], axis=0) for n, b in BLENDS.items()})
        for n in ("tabpfn_v2", "tft_v1", *BLENDS):
            v = P[n]
            for s in A.TEST:
                old, now = (season >= 2019) & (season < s) & np.isfinite(v), (season == s) & np.isfinite(v)
                if now.any():
                    keys = d.filter(pl.Series(now))
                    parts.append(A.scored(n, m, keys, AM.score(m, AM.fit_wrapper(m, v[old], y[old]), v[now], A.truth(m, keys))))
        print(m, "done", flush=True)
    A.save("slow_blends", parts)


if __name__ == "__main__":
    if sys.argv[1] in ("tabpfn", "tft"):
        {"tabpfn": tabpfn, "tft": tft}[sys.argv[1]]()
    elif sys.argv[1] == "blends":
        blends(sys.argv[2])
    elif sys.argv[1] == "arms":
        if os.environ.get("ENGINE_B_VERSION") != "B-1.2":
            os.environ["ENGINE_B_VERSION"] = "B-1.2"
            os.execv(sys.executable, [sys.executable, *sys.argv])
        arms(sys.argv[2], sys.argv[3])

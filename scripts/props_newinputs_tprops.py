"""T-props-2 and T-props-1 (TabPFN) with the target depth and red-zone columns (docs/props_newinputs_preregistration.md).
No price is read. Needs tabpfn. Resumable: one file per model, arm and market.

  python scripts/props_newinputs_tprops.py tp2 [SECONDS]     all 15 markets on B-1.2 inputs; "without" is the saved run
  python scripts/props_newinputs_tprops.py tp1 [SECONDS]     its four frozen markets, both arms (importing props_tabfm sets
                                                             B-1.2; rows, inputs and outcomes of these four match B-1.1)

Context: the same fit rows as the model was frozen with (checked value for value), with the columns added."""
from __future__ import annotations

import os
import sys
if len(sys.argv) > 1 and sys.argv[1].startswith("tp2"):
    os.environ["ENGINE_B_VERSION"] = "B-1.2"                     # before the engine is imported

import time

import numpy as np
import polars as pl

import newinputs as NI
import props_tabfm as P
from nflbet.engine import scoring as S
from nflbet.propsml import arms as A

OUT = P.ROOT / "data" / "cache" / "newinputs_scores"
SIX = P.SIX
FOUR = ("pass_att", "pass_yds", "rush_att", "rush_yds")


def frame(model: str, market: str, keys_player, keys_game, per) -> None:
    arm_file = OUT / f"{model[0]}_{model[1]}_{market}.parquet"
    name = {"tp1": "T-props-1", "tp2": "T-props-2"}[model[0]]
    pl.DataFrame({"player_id": keys_player, "game_id": keys_game, "model": name, "market": market,
                  "score": np.asarray(per, float)}).write_parquet(arm_file)


def sides(model: str, arm: str, market: str, keys: pl.DataFrame, cdf: np.ndarray) -> None:
    """The chance of going over DraftKings' line, for the rows that have one (amendment 1)."""
    import newinputs_sides as NS
    j = keys.select("player_id", "game_id").with_row_index("_i").join(
        NS.lines().filter(pl.col("market") == market), on=["player_id", "game_id"], how="inner")
    if j.height:
        NS.save(model, arm, market, j, NS.chances_from_cdf(cdf[j["_i"].to_numpy()], j["line"].to_numpy()))


def predictor() -> A.TabPFNDist:
    t = A.TabPFNDist()
    t.model.memory_saving_mode = False                           # same answers, about twice as fast (scripts/edge_slow.py)
    return t


def tp2(budget: float) -> bool:
    frozen = np.load(P.BT / "props_tabpfn_T-props-2_context.npz")
    new, old = P.ROOT / "data" / "cache" / "tabfm_nx", P.CACHE
    t, t0 = None, time.time()
    for m in P.MARKETS:
        with_file = OUT / f"tp2_with_{m}.parquet"
        if with_file.exists():
            continue
        if time.time() - t0 > budget:
            return False
        t1 = time.time()
        rows, saved = [], []
        for era in P.ERAS:
            P.CACHE = new
            rows.append(P.rows(era, m))
            saved.append(np.load(old / era / f"tabpfn_{m}.npz")["score"])
        c_new = rows[0]                                          # the explore build holds the fit rows
        P.CACHE = old
        c_old = P.rows("explore", m)
        ctx = A.context_rows(len(c_new["y"]))
        if m in SIX:                                             # the frozen context rows, with the columns beside them
            f = frozen[f"{m}|X"]                                 # float64, as the frozen model was fit (precision moves TabPFN)
            gap = np.abs(c_old["X"][ctx] - f.astype("float32")).max(1)
            assert f.shape == c_old["X"][ctx].shape and (gap > 0).sum() <= 5, (m, "context inputs differ", int((gap > 0).sum()))
            assert np.allclose(c_old["y"][ctx], frozen[f"{m}|y"]), (m, "context outcomes differ")
            assert c_new["X"].shape[1] == f.shape[1] + len(NI.NAMES) and np.array_equal(c_new["X"][:, :f.shape[1]], c_old["X"])
            cx = np.column_stack([f, c_new["X"][ctx, -len(NI.NAMES):]])
        else:
            cx = c_new["X"][ctx]
        t = t or predictor()
        t.model.fit(cx, c_new["y"][ctx])
        cat = lambda k: np.concatenate([r[k] for r in rows])
        cdf = t.cdf(cat("Xt"), P.KMAX[m])
        per = P.score(m, cdf, cat("yt"))
        OUT.mkdir(parents=True, exist_ok=True)
        frame(("tp2", "without"), m, cat("player"), cat("game"), np.concatenate(saved))
        frame(("tp2", "with"), m, cat("player"), cat("game"), per)
        print(f"T-props-2 {m}: without {np.concatenate(saved).mean():.4f}, with {per.mean():.4f} ({time.time() - t1:.0f} s)", flush=True)
    return True


def tp2_sides(budget: float) -> bool:
    """T-props-2's picks: its saved distributions without the columns, and a forecast of the lined rows with them."""
    import newinputs_sides as NS
    frozen = np.load(P.BT / "props_tabpfn_T-props-2_context.npz")
    new, old = P.ROOT / "data" / "cache" / "tabfm_nx", P.CACHE
    want = NS.lines()
    t, t0 = None, time.time()
    for m in want["market"].unique().sort().to_list():
        if (NS.CHANCES / f"T-props-2__with__{m}.parquet").exists():
            continue
        if time.time() - t0 > budget:
            return False
        t1 = time.time()
        P.CACHE = new
        r, c_new = P.rows("confirm", m), P.rows("explore", m)
        P.CACHE = old
        ctx = A.context_rows(len(c_new["y"]))
        cx = (np.column_stack([frozen[f"{m}|X"], c_new["X"][ctx, -len(NI.NAMES):]])
              if m in SIX else c_new["X"][ctx])
        j = want.filter(pl.col("market") == m).join(
            pl.DataFrame({"game_id": r["game"], "player_id": r["player"]}).with_row_index("_i"), on=["game_id", "player_id"], how="inner")
        at, line = j["_i"].to_numpy(), j["line"].to_numpy()
        t = t or predictor()
        t.model.fit(cx, c_new["y"][ctx])
        cdf = t.cdf(r["Xt"][at], P.KMAX[m])
        with np.load(old / "confirm" / f"tabpfn_{m}.npz") as z:
            NS.save("T-props-2", "without", m, j, NS.chances_from_cdf(z["cdf"][at], line))
        NS.save("T-props-2", "with", m, j, NS.chances_from_cdf(cdf, line))
        print(f"T-props-2 picks {m}: {j.height:,} lines ({time.time() - t1:.0f} s)", flush=True)
    return True


def tp1(budget: float) -> bool:
    import engine_b_tune as T
    import props_ml_explore as E
    frozen = np.load(P.BT / "props_tabpfn_T-props-1_context.npz")
    extra = pl.read_parquet(P.ROOT / "data" / "cache" / "newinputs.parquet")
    fit, tune, test = T.load(T.FIT), T.load((2022, 2023)), T.load((2024, 2025))
    t, t0 = None, time.time()
    for m in FOUR:
        import newinputs_sides as NS
        with_file = OUT / f"tp1_with_{m}.parquet"
        if with_file.exists() and (NS.CHANCES / f"T-props-1__with__{m}.parquet").exists():
            continue
        if time.time() - t0 > budget:
            return False
        t1 = time.time()
        NI.unpatch()
        base = {k: E.prep(f, m) for k, f in (("fit", fit), ("tune", tune), ("test", test))}
        NI.patch(extra)
        more = {k: E.prep(f, m) for k, f in (("fit", fit), ("tune", tune), ("test", test))}
        NI.unpatch()
        ctx = A.context_rows(len(base["fit"][2]))
        gap = np.abs(base["fit"][1][ctx].astype("float32") - frozen[f"{m}|X"].astype("float32")).max(1)
        assert gap.shape[0] == len(frozen[f"{m}|y"]) and (gap > 1e-5).sum() <= 5, (m, "context rows differ", int((gap > 1e-5).sum()))
        assert np.allclose(base["fit"][2][ctx], frozen[f"{m}|y"]), (m, "context outcomes differ")
        k = len(NI.NAMES)
        assert np.array_equal(more["fit"][1][:, :-k], base["fit"][1]) and more["fit"][1].shape[1] == base["fit"][1].shape[1] + k
        context = {"without": frozen[f"{m}|X"], "with": np.column_stack([frozen[f"{m}|X"], more["fit"][1][ctx, -k:]])}
        asked = {"without": np.vstack([base["tune"][1], base["test"][1]]),
                 "with": np.vstack([np.column_stack([base[e][1], more[e][1][:, -k:]]) for e in ("tune", "test")])}
        keys = pl.concat([base[e][0].select("player_id", "game_id") for e in ("tune", "test")])
        y = np.concatenate([base["tune"][2], base["test"][2]])
        t = t or predictor()
        for arm in ("without", "with"):
            t.model.fit(context[arm], frozen[f"{m}|y"])                # as FrozenT: the saved rows are the whole context
            cdf = t.cdf(asked[arm], T.KMAX[m])
            per = S.crps(cdf, y)
            sides("T-props-1", arm, m, keys, cdf)
            OUT.mkdir(parents=True, exist_ok=True)
            frame(("tp1", arm), m, keys["player_id"], keys["game_id"], per)
        print(f"T-props-1 {m}: done ({time.time() - t1:.0f} s)", flush=True)
    return True


if __name__ == "__main__":
    done = {"tp1": tp1, "tp2": tp2, "tp2_sides": tp2_sides}[sys.argv[1]](float(sys.argv[2]) if len(sys.argv) > 2 else 1e9)
    print("DONE" if done else "MORE LEFT: run the same command again", flush=True)

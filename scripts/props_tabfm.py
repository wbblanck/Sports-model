"""TabFM on the 15 player-prop markets (docs/props_tabfm_preregistration.md). No price is read.

  python scripts/props_tabfm.py rows explore|confirm      feature rows of the phase, saved once
  python scripts/props_tabfm.py run explore|confirm       TabFM forecasts, saved unit by unit (--budget SECONDS, resumable)
  python scripts/props_tabfm.py placebo                   context outcomes shuffled, 1 member (resumable)
  python scripts/props_tabfm.py tabpfn explore|confirm    TabPFN T-props-2 on the same rows (needs tabpfn)
  python scripts/props_tabfm.py freeze                    pick each market's arm on 2022-2023, write the freeze record
  python scripts/props_tabfm.py confirm                   2024-2025, once: needs the committed freeze record
  python scripts/props_tabfm.py report                    docs/props_tabfm.md from the two records
"""
from __future__ import annotations

import os
os.environ.setdefault("ENGINE_B_VERSION", "B-1.2")           # research: B-1.2's leak-free inputs, as T-props-2

import argparse
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path
from statistics import NormalDist

import numpy as np

from nflbet.config import ROOT
from nflbet.engine import newtest as NT, scoring as S
from nflbet.propsml import tabfm as F

CACHE = ROOT / "data" / "cache" / "tabfm"
BT = ROOT / "data" / "backtests"
FREEZE, RESULT, REPORT = BT / "props_tabfm_freeze.json", BT / "props_tabfm_confirm.json", ROOT / "docs" / "props_tabfm.md"
OTHER = Path(os.environ.get("ALLMODELS_SCORES", "/mnt/project-files/all_models_cache_2026-12-22/test/scores"))
ERAS = {"explore": (2022, 2023), "confirm": (2024, 2025)}
SIX = ("pass_att", "pass_yds", "rush_att", "rush_yds", "rec", "rec_yds")
NINE = ("pass_cmp", "pass_rush_yds", "rush_rec_yds", "tds", "pass_td", "pass_int", "long_rec", "long_rush", "long_cmp")
MARKETS = (*SIX, *NINE)
KMAX = {"pass_att": 90, "pass_yds": 700, "rush_att": 60, "rush_yds": 350, "rec": 30, "rec_yds": 350, "pass_cmp": 70,
        "pass_rush_yds": 750, "rush_rec_yds": 450, "tds": 15, "pass_td": 15, "pass_int": 15, "long_rec": 110,
        "long_rush": 110, "long_cmp": 110}
COUNTS = ("pass_att", "pass_cmp", "rush_att", "rec", "tds", "pass_td", "pass_int")
ARMS = ("F-reg", "F-cls", "F-avg")
FIT = (2018, 2019, 2020, 2021)
CHUNK = 2000
DRAWS, SEED, ALPHA = 200_000, 0, 0.05


def engine_of(market: str) -> str | None:
    if market in ("pass_att", "pass_yds"):
        return "B-1.2 live"
    if market in ("rush_att", "rush_yds", "rec", "rec_yds", "pass_rush_yds", "rush_rec_yds"):
        return "B-1.1 live"
    return None if market == "pass_cmp" else "A-1.0 live"


FAMILY = 2 * len(MARKETS) + sum(engine_of(m) is not None for m in MARKETS)


def score(market: str, cdf: np.ndarray, y: np.ndarray) -> np.ndarray:
    return NT.score_cdf(market, cdf, y) if market == "tds" else S.crps(cdf, y)


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def save(path: Path, **arrays) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp.npz")
    np.savez_compressed(tmp, **arrays)
    os.replace(tmp, path)


def rows_path(era: str, market: str) -> Path:
    return CACHE / era / f"rows_{market}.npz"


def rows(era: str, market: str) -> dict:
    with np.load(rows_path(era, market), allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


# ------------------------------------------------------------------------------------------ rows

def stage_rows(era: str) -> None:
    import polars as pl

    import allmodels_explore as E1
    import arms_events_explore as AE
    import engine_b_events_explore as EV
    import engine_b_tune as T
    from nflbet.engine.challenger import model as M
    from nflbet.propsml import b12 as B
    assert M.VERSION == "B-1.2" and M.FIRST_WEEK == 2 and tuple(T.FIT) == FIT
    scored = ERAS[era]
    E1.SEASONS = tuple(range(2012, max(scored) + 1))
    EV.SCORED = scored if era == "explore" else (2022, 2023, *scored)
    fit6, test6 = T.load(FIT), T.load(scored)
    df = EV.frame("B-1.2")
    for m in MARKETS:
        if m in SIX:
            _, X, y = B.prep(fit6, m)
            season = B.prep(fit6, m)[0]["season"].to_numpy()
            d, Xt, yt = B.prep(test6, m)
        else:
            fit = df.filter(pl.Series(AE.fit_rows(df, m, True)))
            X, y = AE.inputs(fit, m, True), fit[AE.outcome(m)].to_numpy().astype(float)
            season = fit["season"].to_numpy()
            d, _ = E1.rows_of(df.filter(pl.col("season").is_in(scored)), m)
            d = d.filter((pl.col("listed") == 1) & (pl.col("week") >= M.FIRST_WEEK) & pl.col("played"))
            Xt, yt = AE.inputs(d, m, True), d[AE.outcome(m)].to_numpy().astype(float)
            assert AE.KMAX[m] == KMAX[m]
        assert set(np.unique(season)) == set(FIT) and set(np.unique(d["season"].to_numpy())) == set(scored)
        assert d["week"].min() >= 2 and np.isfinite(X).all() and np.isfinite(Xt).all()
        save(rows_path(era, m), X=X.astype("float32"), y=y, season=season, Xt=Xt.astype("float32"), yt=yt,
             player=d["player_id"].to_numpy().astype(str), game=d["game_id"].to_numpy().astype(str),
             week=(d["season"] * 100 + d["week"]).to_numpy())
        print(f"{era} {m}: {len(y):,} fit rows, {len(yt):,} scored rows, {X.shape[1]} inputs", flush=True)


# ------------------------------------------------------------------------------------------ TabFM forecasts

def context(r: dict, y: np.ndarray):
    from nflbet.propsml import arms as A
    ix = A.context_rows(len(y))
    return r["X"][ix], y[ix]


def fold_means(model, r: dict, y: np.ndarray, members: int) -> np.ndarray:
    """Each fit season forecast from the other three (context rows drawn as for the arm)."""
    from nflbet.propsml import arms as A
    out = np.empty(len(y))
    for s in FIT:
        held = r["season"] == s
        other = np.flatnonzero(~held)
        other = other[A.context_rows(len(other))]
        out[held] = F.reg_means(model, r["X"][other], y[other], r["X"][held], members)
    return out


def units(era: str, market: str, n: int) -> list:
    chunks = [(i, i * CHUNK, min((i + 1) * CHUNK, n)) for i in range((n + CHUNK - 1) // CHUNK)]
    out = [("folds", CACHE / f"folds_{market}.npz", None)]                   # fit seasons only: the same in both phases
    out += [(task, CACHE / era / f"{task}_{market}_{i}.npz", (a, b)) for task in ("reg", "cls") for i, a, b in chunks]
    return out


def stage_run(era: str, budget: float, markets, arms_needed: dict | None = None) -> bool:
    """Returns True when nothing is left."""
    F.check_weights()
    models, t0 = {}, time.time()
    for m in markets:
        r = rows(era, m)
        c = rows("explore", m)                      # the context never changes between seasons: the 2022-2023 build's fit rows
        for task, path, span in units(era, m, len(r["yt"])):
            if path.exists():
                continue
            if arms_needed is not None:                                      # confirm: only what the frozen arm reads
                need = {"F-reg": ("folds", "reg"), "F-cls": ("cls",), "F-avg": ("folds", "reg", "cls")}[arms_needed[m]]
                if task not in need:
                    continue
            if time.time() - t0 > budget:
                return False
            kind = "classification" if task == "cls" else "regression"
            if kind not in models:
                models[kind] = F.load(kind)
            t = time.time()
            if task == "folds":
                save(path, mean=fold_means(models[kind], c, c["y"], F.FOLD_MEMBERS), y=c["y"])
            else:
                X, y = context(c, c["y"])
                fn = F.reg_means if task == "reg" else F.cls_probs
                save(path, out=fn(models[kind], X, y, r["Xt"][span[0]:span[1]]))
            print(f"{era} {m} {path.stem}: {time.time() - t:.0f} s", flush=True)
    return True


def wrapper_of(market: str, mean: np.ndarray, y: np.ndarray) -> dict:
    import allmodels_lib as AM
    assert (market in AM.COUNT_KMAX or market == "pass_cmp") == (market in COUNTS)
    return AM.fit_wrapper(market, mean, y)


def arm_cdfs(era: str, market: str, arms) -> dict:
    r, c = rows(era, market), rows("explore", market)
    n, kmax, out = len(r["yt"]), KMAX[market], {}
    part = lambda task: np.concatenate([np.load(p)["out"] for t, p, _ in units(era, market, n) if t == task])
    if "F-reg" in arms or "F-avg" in arms:
        fo = np.load(CACHE / f"folds_{market}.npz")
        assert np.array_equal(fo["y"], c["y"]), f"{market}: fold forecasts are of other rows"
        out["F-reg"] = F.point_cdf(market, wrapper_of(market, fo["mean"], fo["y"]), part("reg"), kmax, COUNTS)
    if "F-cls" in arms or "F-avg" in arms:
        out["F-cls"] = F.cls_cdf(part("cls"), context(c, c["y"])[1], kmax)
    if "F-avg" in arms:
        out["F-avg"] = (out["F-reg"] + out["F-cls"]) / 2
    for a in out:
        assert out[a].shape == (n, kmax + 1) and np.isfinite(out[a]).all(), (market, a)
    return {a: out[a] for a in arms}


# ------------------------------------------------------------------------------------------ placebo

def stage_placebo(budget: float, seeds=(5,), only=None) -> bool:
    """Context outcomes shuffled within season, 1 member; compared with the context outcomes' own shape (no inputs)."""
    from nflbet.propsml import arms as A
    F.check_weights()
    models, t0 = {}, time.time()
    for m in only or MARKETS:
        r = rows("explore", m)
        for seed in seeds:
            path = CACHE / "placebo" / f"{m}_{seed}.npz"
            if path.exists():
                continue
            if time.time() - t0 > budget:
                return False
            for kind in ("regression", "classification"):
                if kind not in models:
                    models[kind] = F.load(kind)
            t = time.time()
            rng = np.random.default_rng(seed)
            ys = r["y"].copy()
            for s in FIT:
                ix = np.flatnonzero(r["season"] == s)
                ys[ix] = rng.permutation(ys[ix])
            X, y = context(r, ys)
            wrapper = wrapper_of(m, fold_means(models["regression"], r, ys, 1), ys)
            kmax, yt = KMAX[m], r["yt"]
            reg = F.point_cdf(m, wrapper, F.reg_means(models["regression"], X, y, r["Xt"], 1), kmax, COUNTS)
            cls = F.cls_cdf(F.cls_probs(models["classification"], X, y, r["Xt"], 1), y, kmax)
            free = np.searchsorted(np.sort(r["y"]), np.arange(kmax + 1), side="right") / len(r["y"])
            ref = score(m, np.tile(free, (len(yt), 1)), yt)
            save(path, **{"F-reg": score(m, reg, yt) - ref, "F-cls": score(m, cls, yt) - ref,
                          "F-avg": score(m, (reg + cls) / 2, yt) - ref, "ref": ref})
            print(f"placebo {m} seed {seed}: {time.time() - t:.0f} s", flush=True)
    return True


def placebo_table() -> dict:
    out = {}
    for m in MARKETS:
        week = rows("explore", m)["week"]
        files = sorted((CACHE / "placebo").glob(f"{m}_*.npz"), key=lambda p: int(p.stem.rsplit("_", 1)[1]) != 5)
        for a in ARMS:
            z = [np.load(p) for p in files]
            ref = float(z[0]["ref"].mean())
            d, lo, hi = S.paired_bootstrap(z[0][a], week)
            flagged = hi < 0 and d <= -0.01 * ref
            shares = [float(x[a].mean()) / ref for x in z]
            out[f"{m}|{a}"] = {"diff": d, "lo": lo, "hi": hi, "share": d / ref, "flagged_first_shuffle": bool(flagged),
                               "shuffles": len(z), "mean_share_all_shuffles": float(np.mean(shares)),
                               "passed": bool(not flagged or (len(z) >= 6 and np.mean(shares) > -0.01))}
    return out


# ------------------------------------------------------------------------------------------ TabPFN on the same rows

def stage_tabpfn(era: str, budget: float) -> bool:
    from nflbet.propsml import arms as A
    frozen = A.FrozenT(BT / "props_tabpfn_T-props-2_context.npz")
    model, t0 = None, time.time()
    for m in MARKETS:
        path = CACHE / era / f"tabpfn_{m}.npz"
        if path.exists():
            continue
        if time.time() - t0 > budget:
            return False
        r, c, t = rows(era, m), rows("explore", m), time.time()
        if m in SIX:
            cdf = np.vstack([frozen.cdf(m, r["Xt"][i:i + CHUNK], KMAX[m]) for i in range(0, len(r["Xt"]), CHUNK)])
        else:
            model = model or A.TabPFNDist()
            cdf = model.fit(c["X"], c["y"]).cdf(r["Xt"], KMAX[m])
        save(path, score=score(m, cdf, r["yt"]), cdf=cdf.astype("float32"))
        print(f"tabpfn {era} {m}: {score(m, cdf, r['yt']).mean():.4f} ({time.time() - t:.0f} s)", flush=True)
    return True


# ------------------------------------------------------------------------------------------ statistics

def boot(diff: np.ndarray, week: np.ndarray, draws: int = DRAWS, seed: int = SEED) -> dict:
    """Mean difference, its 95% interval and two-sided p from whole weeks resampled together."""
    ids, inv = np.unique(week, return_inverse=True)
    sums, counts = np.bincount(inv, weights=diff), np.bincount(inv).astype(float)
    rng = np.random.default_rng(seed)
    means = np.empty(draws)
    for a in range(0, draws, 20_000):
        pick = rng.integers(0, len(ids), size=(min(20_000, draws - a), len(ids)))
        means[a:a + len(pick)] = sums[pick].sum(axis=1) / counts[pick].sum(axis=1)
    p = min(1.0, 2 * (min((means <= 0).sum(), (means >= 0).sum()) + 1) / (draws + 1))
    return {"mean": float(diff.mean()), "lo": float(np.quantile(means, 0.025)), "hi": float(np.quantile(means, 0.975)),
            "se": float(means.std(ddof=1)), "p": float(p)}


def holm(p: dict, family: int, alpha: float = ALPHA) -> set:
    out = set()
    for i, (k, v) in enumerate(sorted(p.items(), key=lambda kv: kv[1])):
        if v > alpha / (family - i):
            break
        out.add(k)
    return out


def mde(se: float) -> float:
    z = NormalDist().inv_cdf
    return (z(1 - ALPHA / FAMILY / 2) + z(0.8)) * se


# ------------------------------------------------------------------------------------------ freeze

def baseline_explore(market: str, r: dict) -> np.ndarray:
    """The frozen baseline's per-row score on the explore rows (the all-models code)."""
    import polars as pl

    import allmodels_test as AT
    AT.E1.SEASONS = tuple(range(2012, 2024))
    if AT._frame is None:
        AT._frame = AT.E1.add_counts(AT.TN.frame(AT.E1.SEASONS))
    keys = pl.DataFrame({"player_id": r["player"], "game_id": r["game"]})
    d = keys.join(AT._frame, on=["player_id", "game_id"], how="left", maintain_order="left")
    assert d["season"].null_count() == 0
    return score(market, AT.baseline_rows(market, d), r["yt"])


def stage_freeze() -> None:
    assert not FREEZE.exists(), "already frozen"
    plc = placebo_table()
    assert all(v["passed"] for v in plc.values()), [k for k, v in plc.items() if not v["passed"]]
    out = {"family": FAMILY, "members": F.MEMBERS, "fold_members": F.FOLD_MEMBERS, "revision": F.REVISION,
           "weights_sha256": F.SHA256, "placebo": plc, "markets": {}}
    for m in MARKETS:
        r = rows("explore", m)
        cdfs = arm_cdfs("explore", m, ARMS)
        per = {a: score(m, c, r["yt"]) for a, c in cdfs.items()}
        per["T-props-2"] = np.load(CACHE / "explore" / f"tabpfn_{m}.npz")["score"]
        per["baseline"] = baseline_explore(m, r)
        arm = min(ARMS, key=lambda a: per[a].mean())
        det = {c: mde(boot(per[arm] - per[c], r["week"], draws=20_000)["se"]) for c in ("baseline", "T-props-2")}
        out["markets"][m] = {"arm": arm, "rows_2022_23": int(len(r["yt"])), "context_rows": int(min(len(r["y"]), 4000)),
                             "score_2022_23": {k: float(v.mean()) for k, v in per.items()}, "detectable": det}
        save(CACHE / "explore" / f"scores_{m}.npz", player=r["player"], game=r["game"], week=r["week"], **per)
        print(m, arm, {k: round(float(v.mean()), 4) for k, v in per.items()}, flush=True)
    FREEZE.write_text(json.dumps(out, indent=1) + "\n")


def frozen() -> dict:
    """The freeze record, which must be committed unchanged."""
    rel = str(FREEZE.relative_to(ROOT))
    subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=ROOT, check=True, capture_output=True)
    subprocess.run(["git", "diff", "--quiet", "HEAD", "--", rel, "src/nflbet/propsml/tabfm.py", "scripts/props_tabfm.py"], cwd=ROOT, check=True)
    return json.loads(FREEZE.read_text())


# ------------------------------------------------------------------------------------------ confirm

def others(market: str, r: dict) -> dict:
    """Baseline, engine and every other model's per-row scores of the 2026-12-22 run, in the rows' order."""
    import polars as pl
    keys = pl.DataFrame({"player_id": r["player"], "game_id": r["game"]})
    files = sorted(OTHER.glob("*.parquet"))
    d = pl.concat([pl.read_parquet(p).filter(pl.col("market") == market) for p in files])
    out = {}
    for (model,), g in d.group_by("model"):
        j = keys.join(g.select("player_id", "game_id", "score"), on=["player_id", "game_id"], how="left", maintain_order="left")
        assert j.height == keys.height
        if j["score"].null_count() == 0:                      # a model is ranked only where it forecast every row
            out[model] = j["score"].to_numpy()
    return out


def recorded_outcomes(market: str, r: dict) -> np.ndarray:
    """The outcomes the 2026-12-22 run scored on, in the rows' order: every forecast is scored on these, so that all models
    are graded against the same numbers if nflverse has revised a stat since."""
    import polars as pl
    keys = pl.DataFrame({"player_id": r["player"], "game_id": r["game"]})
    d = pl.read_parquet(OTHER.parent / "rows" / f"{market}.parquet").select("player_id", "game_id", "outcome")
    j = keys.join(d, on=["player_id", "game_id"], how="left", maintain_order="left")
    assert j.height == keys.height and j["outcome"].null_count() == 0, f"{market}: a row the 2026-12-22 run did not have"
    return j["outcome"].to_numpy().astype(float)


def stage_confirm() -> None:
    fz = frozen()
    assert not RESULT.exists(), "the confirm has been reported; it is not run twice"
    recorded = json.loads((BT / "props_tabpfn_T-props-2_confirm.json").read_text())["markets"]
    tests, info = {}, {}
    for m in MARKETS:
        r, arm = rows("confirm", m), fz["markets"][m]["arm"]
        cdf = arm_cdfs("confirm", m, (arm,))[arm]
        y = recorded_outcomes(m, r)
        revised = int((y != r["yt"]).sum())
        mine = score(m, cdf, y)
        z = np.load(CACHE / "confirm" / f"tabpfn_{m}.npz")
        if m in SIX:
            want = recorded[m]["crps"]["T"]                       # that file names T-props-2 "T"
            assert abs(z["score"].mean() - want) < 0.005 * want, f"{m}: TabPFN {z['score'].mean():.4f}, recorded {want:.4f}"
        pfn = score(m, z["cdf"].astype(float), y)
        cache = others(m, r)
        comp = {"baseline": cache["baseline"], "T-props-2": pfn}
        if engine_of(m):
            comp["engine"] = cache[engine_of(m)]
        for c, v in comp.items():
            assert len(v) == len(mine)
            tests[f"{m}|{c}"] = boot(mine - v, r["week"])
        ranked = {k: float(v.mean()) for k, v in cache.items() if k != "baseline"}
        info[m] = {"arm": arm, "revised_outcomes": revised, "rows": int(len(mine)), "weeks": int(len(np.unique(r["week"]))), "tabfm": float(mine.mean()),
                   "scores": {c: float(v.mean()) for c, v in comp.items()},
                   "rank": int(1 + sum(v < mine.mean() for v in ranked.values())), "ranked_among": len(ranked) + 1,
                   "best_other": min(ranked, key=ranked.get), "best_other_score": min(ranked.values())}
        save(CACHE / "confirm" / f"scores_{m}.npz", player=r["player"], game=r["game"], week=r["week"], tabfm=mine,
             cdf=cdf.astype("float32"), **comp)
        print(m, arm, f"{mine.mean():.4f}", {c: round(float(v.mean()), 4) for c, v in comp.items()}, flush=True)
    assert len(tests) == FAMILY == fz["family"]
    rej = holm({k: t["p"] for k, t in tests.items()}, FAMILY)
    for k, t in tests.items():
        t["verdict"] = ("PASS" if t["mean"] < 0 else "WORSE") if k in rej else "NOT SHOWN"
    RESULT.write_text(json.dumps({"family": FAMILY, "draws": DRAWS, "seed": SEED, "markets": info, "tests": tests,
                                  "other_scores_sha256": {p.name: sha(p) for p in sorted(OTHER.glob("*.parquet"))}}, indent=1) + "\n")


# ------------------------------------------------------------------------------------------ report

NAMES = {"pass_att": "Pass attempts", "pass_yds": "Passing yards", "rush_att": "Rush attempts", "rush_yds": "Rushing yards",
         "rec": "Receptions", "rec_yds": "Receiving yards", "pass_cmp": "Completions", "pass_rush_yds": "Pass + rush yards",
         "rush_rec_yds": "Rush + receiving yards", "tds": "Anytime touchdown", "pass_td": "Passing touchdowns",
         "pass_int": "Interceptions", "long_rec": "Longest reception", "long_rush": "Longest rush", "long_cmp": "Longest completion"}


def stage_report() -> None:
    fz, res = frozen(), json.loads(RESULT.read_text())
    t = res["tests"]
    count = lambda c, v: sum(1 for k, x in t.items() if k.endswith("|" + c) and x["verdict"] == v)
    n_of = lambda c: sum(1 for k in t if k.endswith("|" + c))
    L = ["# TabFM on the 15 player-prop markets", "",
         "Rules: `docs/props_tabfm_preregistration.md`. Written by `scripts/props_tabfm.py report`. No price is used, so nothing here",
         "says a bet would make money. TabFM's weights are licensed for non-commercial use only.", "",
         "**Score:** lower is better (log loss for anytime touchdown, CRPS for the rest). **PASS:** TabFM is better and the gap",
         f"survives the correction for {res['family']} tests. **WORSE:** TabFM is worse and the gap survives. **NOT SHOWN:** neither.", "",
         "## 2024-2025 (the confirm, run once)", "",
         "| Compared with | Markets | PASS | NOT SHOWN | WORSE |", "|---|---|---|---|---|"]
    for c, name in (("baseline", "The simple baseline"), ("engine", "The engine used today"), ("T-props-2", "TabPFN")):
        L.append(f"| {name} | {n_of(c)} | {count(c, 'PASS')} | {count(c, 'NOT SHOWN')} | {count(c, 'WORSE')} |")
    L += ["", "| Market | TabFM version | Rows | TabFM | Baseline | Engine today | TabPFN | Rank among models |", "|---|---|---|---|---|---|---|---|"]
    for m in MARKETS:
        i = res["markets"][m]
        def cell(c):
            if f"{m}|{c}" not in t:
                return "none"
            return f"{i['scores'][c]:.4f} ({t[f'{m}|{c}']['verdict']})"
        L.append(f"| {NAMES[m]} | {i['arm']} | {i['rows']:,} | {i['tabfm']:.4f} | {cell('baseline')} | {cell('engine')} | {cell('T-props-2')} | {i['rank']} of {i['ranked_among']} |")
    L += ["", "In brackets: TabFM's verdict against that column. Rank counts TabFM and every model of the 2026-12-22 run that forecast all of",
          "the same rows; it is not a test.", "",
          "**What the engine column does not show.** Engine B-1.1 is the engine compared in rush attempts, rushing yards, receptions,",
          "receiving yards and the two combined markets. Two of its inputs are built from which players went on to play, which nobody",
          "knows before kickoff and which TabFM does not get. So those gaps overstate how far TabFM is behind an engine that could be used",
          "live. The table \"The newer engine, B-1.2\" below compares with an engine that does not have those inputs. In the other markets",
          "compared with Engine A-1.0, A-1.0 knows the game-day active list, while TabFM has a projected one.", "",
          "**Rows:** 2024-2025 weeks 2-18, players listed for the game who played. That is why the baseline and engine averages here",
          "differ from those in `docs/props_all_models_test.md`. These two seasons had already been used to test the other models.", "", "## Differences (TabFM minus the other, negative = TabFM better)", "",
          "| Market | Compared with | Difference | 95% range | p |", "|---|---|---|---|---|"]
    for k, x in t.items():
        m, c = k.split("|")
        L.append(f"| {NAMES[m]} | {'TabPFN' if c == 'T-props-2' else 'engine' if c == 'engine' else 'baseline'} | {x['mean']:+.4f} | {x['lo']:+.4f} to {x['hi']:+.4f} | {x['p']:.5f} |")
    chk = json.loads((BT / "props_tabfm_b12_check.json").read_text())["tabfm_vs_b12"]
    L += ["", "## The newer engine, B-1.2, on the same rows (added after the results, not a test)", "",
          "| Market | TabFM | B-1.2 | B-1.1 | TabFM minus B-1.2 | 95% range |", "|---|---|---|---|---|---|"]
    L += [f"| {NAMES[m]} | {x['tabfm']:.4f} | {x['b12']:.4f} | {x['b11']:.4f} | {x['tabfm_minus_b12']:+.4f} | {x['lo']:+.4f} to {x['hi']:+.4f} |" for m, x in chk.items()]
    L += ["", "## 2022-2023 (exploration: how each version was chosen, not a result)", "",
          "| Market | Rows | F-reg | F-cls | F-avg | Frozen | TabPFN | Baseline |", "|---|---|---|---|---|---|---|---|"]
    for m in MARKETS:
        v = fz["markets"][m]
        s = v["score_2022_23"]
        L.append(f"| {NAMES[m]} | {v['rows_2022_23']:,} | {s['F-reg']:.4f} | {s['F-cls']:.4f} | {s['F-avg']:.4f} | {v['arm']} | {s['T-props-2']:.4f} | {s['baseline']:.4f} |")
    L += ["", "F-reg: TabFM's one number plus its own past misses. F-cls: TabFM's chances of up to 10 outcome classes. F-avg: the average of the two.",
          "", "## Checks", "",
          f"- Shuffled-outcome check on 2022-2023 (catches leaking through the examples TabFM learns from, not through a row's own inputs): {sum(v['passed'] for v in fz['placebo'].values())} of {len(fz['placebo'])} market and version cells passed.",
          f"- Outcomes revised by nflverse since the 2026-12-22 run (scored on that run's numbers): {sum(i['revised_outcomes'] for i in res['markets'].values())} rows.",
          "", "## Smallest difference the test could detect (80% power, first Holm step), from 2022-2023", "",
          "| Market | vs baseline | vs TabPFN |", "|---|---|---|"]
    L += [f"| {NAMES[m]} | {fz['markets'][m]['detectable']['baseline']:.4f} | {fz['markets'][m]['detectable']['T-props-2']:.4f} |" for m in MARKETS]
    REPORT.write_text("\n".join(L) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage", choices=("rows", "run", "placebo", "tabpfn", "freeze", "confirm", "report"))
    ap.add_argument("era", nargs="?", choices=tuple(ERAS))
    ap.add_argument("--budget", type=float, default=1e9)
    ap.add_argument("--seeds", type=int, nargs="+", default=[5])
    ap.add_argument("--markets", nargs="+", default=list(MARKETS))
    a = ap.parse_args()
    if a.era == "confirm":
        frozen()                                                              # nothing of 2024-2025 before the freeze is committed
    done = True
    if a.stage == "rows":
        stage_rows(a.era)
    elif a.stage == "run":
        need = None if a.era == "explore" else {m: v["arm"] for m, v in frozen()["markets"].items()}
        done = stage_run(a.era, a.budget, a.markets, need)
    elif a.stage == "placebo":
        done = stage_placebo(a.budget, a.seeds, a.markets)
    elif a.stage == "tabpfn":
        done = stage_tabpfn(a.era, a.budget)
    elif a.stage == "freeze":
        stage_freeze()
    elif a.stage == "report":
        stage_report()
    else:
        stage_confirm()
    print("DONE" if done else "MORE LEFT: run the same command again", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

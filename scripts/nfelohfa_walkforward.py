"""nfelohfa walk-forward test (docs/nfelohfa_walkforward_preregistration.md).

  python scripts/nfelohfa_walkforward.py check   <cache> <external>   known answers 3-7 on real data (reads 2016-2020 outcomes
                                                                      and the published file; nothing from the confirm samples)
  python scripts/nfelohfa_walkforward.py explore <cache> [<external>] scores 2016-2021, picks lambda; writes explore json
  python scripts/nfelohfa_walkforward.py freeze  <cache> [<external>] fits the confirm folds, writes the frozen json
  python scripts/nfelohfa_walkforward.py score   <cache> [<external>] scores confirm A and B once, writes the results json

<cache> is the frozen nflverse snapshot (schedules.parquet); <external> holds the clones of greerreNFL/nfelohfa and
greerreNFL/nfeloqb (read at run time, never committed).
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

from nflbet import config
from nflbet.ats import elo as E, hfa_wf as H

BT = config.ROOT / "data" / "backtests"
A_SEASONS, B_SEASONS = list(range(2010, 2016)), list(range(2022, 2026))
EXPLORE = list(range(2016, 2022))


def load(cache):
    sched = pl.read_parquet(f"{cache}/schedules.parquet").filter(pl.col("season") <= 2025)
    return sched, json.loads((BT / "elo_constants.json").read_text())


def qbelo_frame(sched, ext):
    """nfelo's qbelo rating margin per regular-season game, joined on season, week and franchise-mapped team pair."""
    q = pl.read_csv(f"{ext}/nfeloqb/qb_elos.csv", infer_schema_length=20000).filter(
        (pl.col("season").is_between(1999, 2025)) & (pl.col("game_type") == "REG"))
    fm = lambda c: pl.col(c).replace(E.FRANCHISE)  # noqa: E731
    q = q.with_columns(fm("team1").alias("t1"), fm("team2").alias("t2"), pl.col("week").cast(pl.Int64).alias("wk"))
    q = q.with_columns(pl.min_horizontal("t1", "t2").alias("lo"), pl.max_horizontal("t1", "t2").alias("hi"))
    s = sched.filter(pl.col("game_type") == "REG").with_columns(fm("home_team").alias("ht"), fm("away_team").alias("at"))
    s = s.with_columns(pl.min_horizontal("ht", "at").alias("lo"), pl.max_horizontal("ht", "at").alias("hi"), pl.col("week").cast(pl.Int64).alias("wk"))
    j = s.join(q, on=["season", "wk", "lo", "hi"], how="left", suffix="_q")
    cover = j.filter(pl.col("qbelo1_pre").is_not_null()).height / j.height
    home1 = (j["t1"] == j["ht"]).to_numpy()
    r1 = ((j["qbelo1_pre"] + j["qb1_adj"].fill_null(0) - 1505) / 25).to_numpy()
    r2 = ((j["qbelo2_pre"] + j["qb2_adj"].fill_null(0) - 1505) / 25).to_numpy()
    rh, ra = np.where(home1, r1, r2), np.where(home1, r2, r1)
    out = j.select("game_id").with_columns(pl.Series("mq", rh - ra))
    return out, cover, float(home1[~np.isnan(rh)].mean())


def check(cache, ext):
    sched, consts = load(cache)
    out = {}
    # 3: surface strings (flags raises on anything outside the list); gametime is Eastern
    fl = H.flags(sched)
    out["flags_rows"] = fl.height
    west = sched.filter((pl.col("game_type") == "REG") & pl.col("season").is_between(2010, 2019)
                        & (pl.col("home_team").is_in(["SF", "SEA", "LAC", "SD", "OAK", "LV"]) | ((pl.col("home_team") == "LA") & (pl.col("season") >= 2016)))
                        & pl.col("gametime").is_not_null())
    out["west_home_late_share"] = float((west["gametime"] >= "16:00").mean())
    out["west_home_n"] = west.height
    # 5: sign of spread_line (outcomes 2016-2020)
    x = sched.filter((pl.col("game_type") == "REG") & pl.col("season").is_between(2016, 2020) & pl.col("result").is_not_null() & pl.col("spread_line").is_not_null())
    out["spread_result_corr_2016_2020"] = float(np.corrcoef(x["spread_line"], x["result"])[0, 1])
    # 4 + 6: reproduce the published file on 2015-2019
    qf, cover, home1 = qbelo_frame(sched, ext)
    out["qbelo_join_cover"], out["qbelo_team1_is_home_share"] = cover, home1
    pub = pl.read_csv(f"{ext}/nfelohfa/estimated_hfa.csv")
    fm = lambda c: pl.col(c).replace(E.FRANCHISE)  # noqa: E731
    pub = pub.with_columns(fm("home_team").alias("ht"), fm("away_team").alias("at"))
    s = E.prep(sched).select("game_id", "season", "week", "game_type", "home_team", "away_team", "result", "neutral", "spread_line").join(qf, on="game_id")
    s = s.join(fl, on="game_id").with_columns((pl.col("result") - pl.col("mq")).alias("e"), (pl.col("season") * 100 + pl.col("week")).alias("cl"))
    fr = s.filter((pl.col("game_type") == "REG") & ~pl.col("neutral") & (pl.col("season") != 2020) & (pl.col("season") <= 2019)
                  & pl.col("mq").is_not_null()).sort("season", "week", "game_id")
    y, wi = H.week_series(fr)
    pb = H.PUB_BASE
    roll = H.base_path(y, pb["level"], pb["level_weeks"], pb["reg_weeks"], pb["kick_in"])[wi]
    fr = fr.with_columns(pl.Series("base", roll))
    w = np.array([H.PUB_WEIGHTS[k] for k in H.FLAGS])
    fr = fr.with_columns(pl.Series("adj", roll * H.bliss(fr.select(H.FLAGS).to_numpy().astype(float), w)))
    pj = pub.select("season", "week", pl.col("ht").alias("home_team"), pl.col("at").alias("away_team"), "hfa_base", "hfa_adj", *H.FLAGS)
    j = fr.join(pj, on=["season", "week", "home_team", "away_team"], how="inner", suffix="_p").filter(pl.col("season") >= 2015)
    out["repro_n"] = j.height
    out["repro_max_abs_base"] = float((j["base"] - j["hfa_base"]).abs().max())
    out["repro_max_abs_adj"] = float((j["adj"] - j["hfa_adj"]).abs().max())
    out["repro_mean_abs_adj"] = float((j["adj"] - j["hfa_adj"]).abs().mean())
    out["flag_agreement"] = {k: float((j[k] == j[k + "_p"]).mean()) for k in H.FLAGS}
    out["ok_base"] = out["repro_max_abs_base"] <= 0.005
    out["ok_adj"] = out["repro_max_abs_adj"] <= 0.005
    (BT / "nfelohfa_wf_check.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
    return out


def fit_fold(train: pl.DataFrame, S: int, lam: float, n_splits: int = 200) -> dict:
    assert train["season"].max() < S, "training frame reaches the scored season"
    return {"S": S, "n_train": train.height, "C": H.c_value(train, S), "C_all": float(train["e"].mean()),
            "L": H.l_fit(train, lam), "R": H.r_fit(train, n_splits), "R1": H.r_fit(train, single=True)}


def apply_fold(f: dict, hist: pl.DataFrame, te: pl.DataFrame) -> dict:
    zero = {**f["R"], "w": [0.0] * len(H.FLAGS)}
    return {"C": np.full(te.height, f["C"]), "plug": np.full(te.height, 2.5), "C_all": np.full(te.height, f["C_all"]),
            "L": H.l_predict(f["L"], te), "R": H.r_predict(f["R"], hist, te), "R1": H.r_predict(f["R1"], hist, te),
            "Rbase": H.r_predict(zero, hist, te)}


def metrics(e: np.ndarray, pred: dict) -> dict:
    return {k: {"rmse": float(np.sqrt(np.mean((e - v) ** 2))), "mae": float(np.mean(np.abs(e - v)))} for k, v in pred.items()}


def explore(cache, ext):
    sched, consts = load(cache)
    fr = H.frame(sched, consts, 2005, 2021)
    lam, tot = H.choose_lambda(fr)
    out = {"lambda": lam, "lambda_sse": {str(k): v for k, v in tot.items()}, "by_season": {}}
    allp, alle, allc = {}, [], []
    for S in EXPLORE:
        tr, te = fr.filter(pl.col("season") < S), fr.filter(pl.col("season") == S)
        f = fit_fold(tr, S, lam)
        pred = apply_fold(f, tr, te)
        e = te["e"].to_numpy()
        out["by_season"][str(S)] = {"n": te.height, "R_params": f["R"]["params"], "R_w": f["R"]["w"], "L_w": f["L"]["w"], **metrics(e, pred)}
        for k, v in pred.items():
            allp.setdefault(k, []).append(v)
        alle.append(e)
        allc.append(te["cl"].to_numpy())
        print(S, te.height, {k: round(v["rmse"], 4) for k, v in out["by_season"][str(S)].items() if isinstance(v, dict) and "rmse" in v}, flush=True)
    e, cl = np.concatenate(alle), np.concatenate(allc)
    pr = {k: np.concatenate(v) for k, v in allp.items()}
    out["pooled_2016_2021"] = {"n": len(e), **metrics(e, pr),
                               "HM_L": H.hm_test((e - pr["C"]) ** 2, (e - pr["L"]) ** 2, cl),
                               "HM_R": H.hm_test((e - pr["C"]) ** 2, (e - pr["R"]) ** 2, cl)}
    (BT / "nfelohfa_wf_explore.json").write_text(json.dumps(out, indent=1))
    print(json.dumps({k: out[k] for k in ("lambda", "lambda_sse")}), json.dumps(out["pooled_2016_2021"], indent=1))


def freeze(cache, ext):
    sched, consts = load(cache)
    lam = json.loads((BT / "nfelohfa_wf_explore.json").read_text())["lambda"]
    fr = H.frame(sched, consts, 2005, 2024)                       # outcomes after 2024 are never loaded here
    out = {"lambda": lam, "snapshot_sha256": hashlib.sha256(Path(f"{cache}/schedules.parquet").read_bytes()).hexdigest(),
           "seed": H.SEED, "elo": {}}
    for S in A_SEASONS + B_SEASONS:
        out["elo"][str(S)] = fit_fold(fr.filter(pl.col("season") < S), S, lam)
        print("fit", S, out["elo"][str(S)]["R"]["params"], flush=True)
    if ext:
        qf, cover, _ = qbelo_frame(sched, ext)
        if cover == 1.0:
            fq = fr.join(qf, on="game_id").with_columns(pl.col("mq").alias("m"), (pl.col("result") - pl.col("mq")).alias("e")).sort("season", "week", "game_id")
            out["qbelo"] = {}
            for S in A_SEASONS + B_SEASONS:
                out["qbelo"][str(S)] = fit_fold(fq.filter(pl.col("season") < S), S, lam)
                print("fit qbelo", S, flush=True)
    (BT / "nfelohfa_wf_frozen.json").write_text(json.dumps(out, indent=1))


def flag_effects(r: np.ndarray, cl: np.ndarray, F: np.ndarray, n=10_000) -> dict:
    """On minus off mean of r per flag (on = value > 0), cluster bootstrap 95% interval."""
    ids, inv = np.unique(cl, return_inverse=True)
    pick = np.random.default_rng(H.SEED).integers(0, len(ids), size=(n, len(ids)))
    out = {}
    for j, k in enumerate(H.FLAGS):
        on = (F[:, j] > 0).astype(float)
        st = np.stack([np.bincount(inv, weights=on), np.bincount(inv, weights=on * r), np.bincount(inv, weights=1 - on),
                       np.bincount(inv, weights=(1 - on) * r)], 1)
        tot = st.sum(0)
        res = {"n_on": int(tot[0]), "diff": float(tot[1] / tot[0] - tot[3] / tot[2]) if tot[0] and tot[2] else None}
        if tot[0] >= 5:
            x = st[pick].sum(1)
            with np.errstate(divide="ignore", invalid="ignore"):
                d = x[:, 1] / x[:, 0] - x[:, 3] / x[:, 2]
            d = d[np.isfinite(d)]
            res["lo95"], res["hi95"] = float(np.quantile(d, .025)), float(np.quantile(d, .975))
        out[k] = res
    return out


def arms_for(fr: pl.DataFrame, frozen: dict, seasons: list[int]) -> dict:
    """Concatenate arm predictions over the folds of one sample, in frame order."""
    parts, rows = {}, []
    for S in seasons:
        tr, te = fr.filter(pl.col("season") < S), fr.filter(pl.col("season") == S)
        for k, v in apply_fold(frozen[str(S)], tr, te).items():
            parts.setdefault(k, []).append(v)
        rows.append(te)
    te = pl.concat(rows)
    return {"te": te, "pred": {k: np.concatenate(v) for k, v in parts.items()}}


def sample_tests(te: pl.DataFrame, pred: dict) -> dict:
    e, cl = te["e"].to_numpy(), te["cl"].to_numpy()
    yc = (te["result"] - te["spread_line"]).to_numpy()
    ok = ~np.isnan(yc)
    out = {"n": te.height, "n_close": int(ok.sum())}
    for X in ("L", "R"):
        out["HM_" + X] = H.hm_test((e - pred["C"]) ** 2, (e - pred[X]) ** 2, cl)
        out["HQ_" + X] = H.hq_test(yc[ok], (pred[X] - pred["C"])[ok], cl[ok])
    out["HM_R1"] = H.hm_test((e - pred["C"]) ** 2, (e - pred["R1"]) ** 2, cl)
    out["HM_Rbase"] = H.hm_test((e - pred["C"]) ** 2, (e - pred["Rbase"]) ** 2, cl)
    out["HM_L_vs_plug"] = H.hm_test((e - pred["plug"]) ** 2, (e - pred["L"]) ** 2, cl)
    out["HM_R_vs_plug"] = H.hm_test((e - pred["plug"]) ** 2, (e - pred["R"]) ** 2, cl)
    out["HM_R_vs_Rbase"] = H.hm_test((e - pred["Rbase"]) ** 2, (e - pred["R"]) ** 2, cl)
    out["metrics"] = metrics(e, pred)
    out["by_season"] = {str(S): metrics(e[te["season"].to_numpy() == S], {k: v[te["season"].to_numpy() == S] for k, v in pred.items()})
                        for S in sorted(set(te["season"].to_list()))}
    out["flag_effects"] = flag_effects(e - pred["C"], cl, te.select(H.FLAGS).to_numpy().astype(float))
    return out


def score(cache, ext):
    from nflbet.quant.stats import holm_levels
    sched, consts = load(cache)
    frozen = json.loads((BT / "nfelohfa_wf_frozen.json").read_text())
    assert frozen["snapshot_sha256"] == hashlib.sha256(Path(f"{cache}/schedules.parquet").read_bytes()).hexdigest()
    fr = H.frame(sched, consts, 2005, 2025)
    out = {"lambda": frozen["lambda"], "elo": {}}
    pub = None
    if ext:
        fm = lambda c: pl.col(c).replace(E.FRANCHISE)  # noqa: E731
        pub = pl.read_csv(f"{ext}/nfelohfa/estimated_hfa.csv").select(
            "season", "week", fm("home_team").alias("home_team"), fm("away_team").alias("away_team"), pl.col("hfa_adj").alias("pub"))
    for name, seasons in (("A", A_SEASONS), ("B", B_SEASONS)):
        r = arms_for(fr, frozen["elo"], seasons)
        t = sample_tests(r["te"], r["pred"])
        if pub is not None:
            j = r["te"].join(pub, on=["season", "week", "home_team", "away_team"], how="left")
            ok = j["pub"].is_not_null().to_numpy()
            t["PUB"] = {"n": int(ok.sum()), **metrics(r["te"]["e"].to_numpy()[ok], {"PUB": j["pub"].to_numpy()[ok], "C": r["pred"]["C"][ok], "plug": r["pred"]["plug"][ok]})}
        out["elo"][name] = t
    # family: four hypotheses, each must pass in both samples (p = larger of the two), Holm at 0.05
    ph = {k: max(out["elo"]["A"][k]["p"], out["elo"]["B"][k]["p"]) for k in ("HM_L", "HM_R", "HQ_L", "HQ_R")}
    hl = holm_levels(ph, 0.05)
    out["family"] = {k: {"p": ph[k], "p_A": out["elo"]["A"][k]["p"], "p_B": out["elo"]["B"][k]["p"], "holm_level": hl[k][0], "pass": bool(hl[k][1])} for k in ph}
    if "qbelo" in frozen and ext:
        qf, cover, _ = qbelo_frame(sched, ext)
        fq = fr.join(qf, on="game_id").with_columns(pl.col("mq").alias("m"), (pl.col("result") - pl.col("mq")).alias("e")).sort("season", "week", "game_id")
        out["qbelo"] = {}
        for name, seasons in (("A", A_SEASONS), ("B", B_SEASONS)):
            r = arms_for(fq, frozen["qbelo"], seasons)
            t = sample_tests(r["te"], r["pred"])
            t.pop("flag_effects"), t.pop("by_season")
            out["qbelo"][name] = t
    (BT / "nfelohfa_wf_results.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out["family"], indent=1))
    return out


if __name__ == "__main__":
    cmd, cache = sys.argv[1], sys.argv[2]
    ext = sys.argv[3] if len(sys.argv) > 3 else None
    {"check": lambda: check(cache, ext), "explore": lambda: explore(cache, ext), "freeze": lambda: freeze(cache, ext), "score": lambda: score(cache, ext)}[cmd]()

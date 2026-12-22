"""docs/surface_mismatch_preregistration.md. Modes:
  step0    schedule-only counts (surface classes, M = 1 / 0 / unknown per season); reads no residual and no fair margin
  explore  fits (c, h, a, s) and the baseline (c0, h0, a0) on 2017-2021 weeks 2-18, power; writes data/backtests/surface_mismatch_explore.json
  confirm  2022-2025 weeks 2-18 with frozen explore coefficients, run once; refuses to run if its output exists; also 2026 weeks 2-12 descriptive
Needs <cache dir>/schedules.parquet and the G2 fair-margin files gamesim_inputs_fair_{explore,confirm,desc2026}.parquet in $SURFACE_FAIR_DIR
(default /tmp/x3/data/backtests, a checkout of branch claude/project-thread-x3edr9).
Usage: PYTHONPATH=src python scripts/surface_mismatch.py step0|explore|confirm <cache dir>"""
import json
import os
import sys
from pathlib import Path
from statistics import NormalDist

import numpy as np
import polars as pl

from nflbet.gamesim import surface as S

ROOT = Path(__file__).resolve().parents[1]
BT = ROOT / "data" / "backtests"
FAIR = Path(os.environ.get("SURFACE_FAIR_DIR", "/tmp/x3/data/backtests"))
EXPLORE, CONFIRM = range(2017, 2022), range(2022, 2026)
BASE, FULL = ["nn", "HT", "AT"], ["nn", "HT", "AT", "M"]
Z_POWER = NormalDist().inv_cdf(0.975) + NormalDist().inv_cdf(0.8)


def sched_frame(d):
    s = pl.read_parquet(f"{d}/schedules.parquet")
    return s, S.features(s), S.features_lookahead(s)


def step0(d):
    s, f, _ = sched_frame(d)
    x = s.join(f, on="game_id").filter((pl.col("game_type") == "REG") & pl.col("week").is_between(2, 18) & (pl.col("location") != "Neutral") & pl.col("home_score").is_not_null())
    x = x.filter((pl.col("season") <= 2025) | ((pl.col("season") == 2026) & (pl.col("week") <= 12)))
    x = x.filter(pl.col("season") >= 2017)
    unk = pl.col("game_cls").is_null() | pl.col("home_usual").is_null() | pl.col("away_usual").is_null()
    out = x.group_by("season").agg(pl.len().alias("games"), (pl.col("M") == 1).sum().alias("M1"), ((pl.col("M") == 0) & ~unk).sum().alias("M0_known"), unk.sum().alias("unknown"),
                                   pl.col("M_NA").sum().alias("M_home_nat"), pl.col("M_AN").sum().alias("M_home_art")).sort("season")
    print(out)
    for lbl, ss in (("explore 2017-2021", EXPLORE), ("confirm 2022-2025", CONFIRM)):
        o = out.filter(pl.col("season").is_in(list(ss))).sum()
        print(lbl, o.select("games", "M1", "M0_known", "unknown").to_dicts())


def build(d, modes):
    s, f, la = sched_frame(d)
    fair = pl.concat([pl.read_parquet(FAIR / f"gamesim_inputs_fair_{m}.parquet") for m in modes])
    x = fair.join(f, on="game_id", how="left").join(la, on="game_id", how="left").join(s.select("game_id", "spread_line", "stadium_id"), on="game_id", how="left")
    x = x.with_columns((pl.col("result").cast(pl.Float64) - pl.col("fair")).alias("resid"), (1 - pl.col("neutral").cast(pl.Float64)).alias("nn"))
    return x.sort(["season", "week", "game_id"])


def cl(x):
    return x["season"].to_numpy() * 100 + x["week"].to_numpy()


def eval_pair(tr, te, base_cols, full_cols, extra=None):
    """Fit baseline and full on tr, score on te. Returns dict with MAE change (full - base) and its cluster interval."""
    b0, b1 = S.fit(tr, base_cols), S.fit(tr, full_cols)
    r = te["result"].to_numpy().astype(float)
    e_base = np.abs(r - S.predict(te, base_cols, b0))
    e_full = np.abs(r - S.predict(te, full_cols, b1))
    e_fair = np.abs(r - te["fair"].to_numpy())
    m, lo, hi, p, sd = S.cluster_boot(e_full - e_base, cl(te))
    m2 = S.cluster_boot(e_full - e_fair, cl(te))
    out = {"n": te.height, "n_M1": int(te["M"].sum()) if "M" in te.columns else None, "beta_base": b0.tolist(), "beta_full": b1.tolist(),
           "mae_fair": float(e_fair.mean()), "mae_base": float(e_base.mean()), "mae_full": float(e_full.mean()),
           "primary_change_vs_base": {"mean": m, "lo95": lo, "hi95": hi, "p_two_sided": p, "boot_sd": sd},
           "change_vs_raw_fair": {"mean": m2[0], "lo95": m2[1], "hi95": m2[2]}}
    if te["spread_line"].null_count() == 0:
        out["mae_closing_spread"] = float(np.abs(r - te["spread_line"].to_numpy()).mean())
    return out


def explore(d):
    x = build(d, ["explore"]).filter(pl.col("season").is_in(list(EXPLORE)) & pl.col("week").is_between(2, 18))
    out = {"n_games": x.height, "n_M1": int(x["M"].sum()), "clusters": int(len(np.unique(cl(x)))),
           "beta_full": dict(zip(FULL, S.fit(x, FULL).tolist())), "beta_base": dict(zip(BASE, S.fit(x, BASE).tolist()))}
    b0, b1 = S.fit(x, BASE), S.fit(x, FULL)
    r = x["result"].to_numpy().astype(float)
    d_in = np.abs(r - S.predict(x, FULL, b1)) - np.abs(r - S.predict(x, BASE, b0))
    m, lo, hi, p, sd = S.cluster_boot(d_in, cl(x))
    out["in_sample_mae_change_vs_base"] = {"mean": m, "lo95": lo, "hi95": hi, "boot_sd": sd}
    out["coef_intervals"] = {n: dict(zip(("est", "lo95", "hi95", "sd"), S.coef_boot(x, FULL, i))) for i, n in enumerate(FULL)}
    n_cf, k_cf = 68, None
    se_cf = sd * (out["clusters"] / n_cf) ** 0.5
    out["power"] = {"primary_se_confirm_est": se_cf, "primary_min_detectable_mae_change": Z_POWER * se_cf, "confirm_clusters": n_cf,
                    "s_se_explore": out["coef_intervals"]["M"]["sd"]}
    # confirm M=1 count from the schedule alone (no outcomes)
    s, f, _ = sched_frame(d)
    cf = s.join(f, on="game_id").filter((pl.col("game_type") == "REG") & pl.col("week").is_between(2, 18) & pl.col("season").is_in(list(CONFIRM)) & (pl.col("location") != "Neutral"))
    n_cf_M = int(cf["M"].sum())
    out["power"]["confirm_M1_games_from_schedule"] = n_cf_M
    out["power"]["s_se_confirm_est"] = out["power"]["s_se_explore"] * (out["n_M1"] / max(n_cf_M, 1)) ** 0.5
    out["power"]["s_min_detectable_abs"] = Z_POWER * out["power"]["s_se_confirm_est"]
    # cells and per-season, descriptive
    x = x.with_columns(pl.when(pl.col("nn") == 0).then(pl.lit("neutral")).when(pl.col("home_usual").is_null() | pl.col("away_usual").is_null() | pl.col("game_cls").is_null()).then(pl.lit("unknown")).otherwise(pl.col("home_usual") + pl.lit("/") + pl.col("away_usual")).alias("cell"))
    out["cells"] = x.group_by("cell").agg(pl.len().alias("n"), pl.col("resid").mean().alias("mean_resid")).sort("cell").to_dicts()
    BT.mkdir(parents=True, exist_ok=True)
    (BT / "surface_mismatch_explore.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


def window_frame(d, window, modes):
    s = pl.read_parquet(f"{d}/schedules.parquet")
    f = S.features(s, window=window).rename({c: c + "_w" for c in ["HT", "AT", "M", "M_NA", "M_AN", "home_usual", "away_usual", "game_cls"]})
    return f


def confirm(d):
    outp = BT / "surface_mismatch_confirm.json"
    if outp.exists():
        sys.exit(f"{outp} exists: the confirm run is once only")
    ex = json.loads((BT / "surface_mismatch_explore.json").read_text())
    x_all = build(d, ["explore", "confirm", "desc2026"]).filter(pl.col("week").is_between(2, 18))
    tr = x_all.filter(pl.col("season").is_in(list(EXPLORE)))
    te = x_all.filter(pl.col("season").is_in(list(CONFIRM)))
    d26 = x_all.filter((pl.col("season") == 2026) & (pl.col("week") <= 12))
    out = {"primary": eval_pair(tr, te, BASE, FULL), "explore_coef_frozen": ex["beta_full"], "by_season": {}, "desc2026": eval_pair(tr, d26, BASE, FULL)}
    assert np.allclose(out["primary"]["beta_full"], list(ex["beta_full"].values())), "explore fit differs from the frozen file"
    for yr in CONFIRM:
        t = te.filter(pl.col("season") == yr)
        b0, b1 = S.fit(tr, BASE), S.fit(tr, FULL)
        r = t["result"].to_numpy().astype(float)
        out["by_season"][int(yr)] = {"n": t.height, "n_M1": int(t["M"].sum()), "mean_resid_M1": float(t.filter(pl.col("M") == 1)["resid"].mean()) if t["M"].sum() else None,
                                      "mae_change_vs_base": float((np.abs(r - S.predict(t, FULL, b1)) - np.abs(r - S.predict(t, BASE, b0))).mean())}
    # descriptive variants, each refitted on explore and scored on confirm
    out["direction_split"] = {k: eval_pair(tr, te, BASE, BASE + [k]) for k in ("M_NA", "M_AN")}
    out["lookahead_comparator"] = eval_pair(tr.rename({"HT_la": "HT_a", "AT_la": "AT_a", "M_la": "M_a"}), te.rename({"HT_la": "HT_a", "AT_la": "AT_a", "M_la": "M_a"}), ["nn", "HT_a", "AT_a"], ["nn", "HT_a", "AT_a", "M_a"])
    for w in (4, 16):
        fw = S.features(pl.read_parquet(f"{d}/schedules.parquet"), window=w).select("game_id", pl.col("HT").alias("HTw"), pl.col("AT").alias("ATw"), pl.col("M").alias("Mw"))
        a, b = tr.join(fw, on="game_id"), te.join(fw, on="game_id")
        out[f"window_{w}"] = eval_pair(a, b, ["nn", "HTw", "ATw"], ["nn", "HTw", "ATw", "Mw"])
    # cells by season and M + venue (only if Part B code is reachable)
    out["cells_confirm"] = te.with_columns(pl.when(pl.col("nn") == 0).then(pl.lit("neutral")).when(pl.col("home_usual").is_null() | pl.col("away_usual").is_null() | pl.col("game_cls").is_null()).then(pl.lit("unknown")).otherwise(pl.col("home_usual") + pl.lit("/") + pl.col("away_usual")).alias("cell")).group_by("cell").agg(pl.len().alias("n"), pl.col("resid").mean().alias("mean_resid")).sort("cell").to_dicts()
    out["coef_intervals_confirm_refit_reference_only"] = {n: dict(zip(("est", "lo95", "hi95", "sd"), S.coef_boot(te, FULL, i))) for i, n in enumerate(FULL)}
    xsrc = os.environ.get("SURFACE_X3_SRC", "/tmp/x3/src")
    if Path(xsrc).exists():
        import importlib.util
        spec = importlib.util.spec_from_file_location("inputs_game_x3", Path(xsrc) / "nflbet" / "gamesim" / "inputs_game.py")
        IG = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(IG)
        both = x_all.filter(pl.col("season") <= 2025).sort(["season", "week", "game_id"])
        both = both.with_columns(pl.col("stadium_id"))
        v = IG.venue_term(both)
        vt = both.with_columns(pl.Series("venue", v))
        a, b = vt.filter(pl.col("season").is_in(list(EXPLORE))), vt.filter(pl.col("season").is_in(list(CONFIRM)))
        def fitv(z, cols): return np.linalg.lstsq(S.design(z, cols), z["resid"].to_numpy() - z["venue"].to_numpy(), rcond=None)[0]
        r = b["result"].to_numpy().astype(float)
        e0 = np.abs(r - (b["fair"].to_numpy() + b["venue"].to_numpy() + S.design(b, BASE) @ fitv(a, BASE)))
        e1 = np.abs(r - (b["fair"].to_numpy() + b["venue"].to_numpy() + S.design(b, FULL) @ fitv(a, FULL)))
        m = S.cluster_boot(e1 - e0, cl(b))
        out["with_B1_venue"] = {"mean": m[0], "lo95": m[1], "hi95": m[2], "p": m[3]}
    else:
        out["with_B1_venue"] = "Part B code not reachable"
    outp.write_text(json.dumps(out, indent=1, default=float))
    print(json.dumps(out["primary"], indent=1))


if __name__ == "__main__":
    {"step0": step0, "explore": explore, "confirm": confirm}[sys.argv[1]](sys.argv[2])

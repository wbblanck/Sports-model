"""nfelo as an outside benchmark (docs/nfelo_benchmark_preregistration.md, Amendment 1: interim descriptive run).

Usage: python scripts/nfelo_benchmark.py <nfelo clone> <out stem> [--g3 <csv: game_id,g3>] [--label INTERIM]
Loads nflverse schedules fresh, runs the frozen Elo, reads the nfelo ledger from git history (never executed) and writes
<out stem>.md and <out stem>.json with counts and aggregate statistics only. No per-game nfelo value is written."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import polars as pl

from nflbet import config
from nflbet.ats import elo as E
from nflbet.quant import nfelo_history as H
from nflbet.quant import paired as P
from nflbet.quant.stats import holm_levels

MIN_WEEK = int(sys.argv[sys.argv.index("--min-week") + 1]) if "--min-week" in sys.argv else 2
SAMPLES = {"A (2026 weeks 2-N, confirm sample)": [2026], "B (2024-2025, second look)": [2024, 2025]}


def load_schedules() -> pl.DataFrame:
    import nflreadpy as nfl
    s = nfl.load_schedules(list(range(1999, 2027)))
    return s if isinstance(s, pl.DataFrame) else pl.from_pandas(s)


def elo_table(sched: pl.DataFrame) -> pl.DataFrame:
    ek = json.loads((config.ROOT / "data" / "backtests" / "elo_constants.json").read_text())
    games = E.prep(sched)
    r = E.run(games, ek["k"], ek["h"], ek["c"])
    x = r.join(E.scoring_level(games), on="game_id")
    mh, ma = E.means(x["d"], x["level"], ek["b"])
    win_nb, _ = E.probs(E.nb_pmf(mh, ek["theta"]), E.nb_pmf(ma, ek["theta"]), np.zeros(x.height))
    return x.select("game_id").with_columns(pl.Series("elo", mh - ma), pl.Series("elo_p", win_nb))


def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return float("nan")


def slope_bias(m, f):
    X = np.c_[np.ones_like(f), f]
    b = np.linalg.lstsq(X, m, rcond=None)[0]
    return float(b[1]), float(b[0])


def r_dm(ea, eb):
    with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False) as fh:
        fh.write("err_a,err_b\n" + "".join(f"{float(a)!r},{float(b)!r}\n" for a, b in zip(ea, eb)))
    try:
        out = subprocess.run(["Rscript", str(Path(__file__).parent / "dm_check.R"), fh.name], capture_output=True, text=True, timeout=120)
        tok = dict(t.split("=") for t in out.stdout.split() if "=" in t)
        return {"stat": float(tok["R_DM_stat"]), "p": float(tok["R_DM_p"])}
    except Exception as e:  # R missing or failed: reported, not hidden
        return {"error": f"{type(e).__name__}: {e}"}


def analyse(df: pl.DataFrame, g3: pl.DataFrame | None, label: str) -> dict:
    d = df if g3 is None else df.join(g3, on="game_id", how="inner")
    n = d.height
    out = {"n": n, "g3_included": g3 is not None}
    if n == 0:
        return out
    m = d["result"].to_numpy().astype(float)
    elo, nf, close = d["elo"].to_numpy(), -d["nf_line"].to_numpy(), d["spread_line"].to_numpy().astype(float)
    wk = (d["season"] * 100 + d["week"]).to_numpy()
    out["min_size_ok"] = n >= 100
    fc = {"nfelo": nf, "elo": elo, "nflverse_close": close}
    if g3 is not None:
        fc["g3"] = d["g3"].to_numpy().astype(float)
    out["mae_rmse"] = {k: {"mae": float(np.abs(v - m).mean()), "rmse": float(np.sqrt(((v - m) ** 2).mean()))} for k, v in fc.items()}
    out["slope_bias"] = {k: dict(zip(("slope", "intercept"), slope_bias(m, v))) for k, v in fc.items()}
    tests, ps = {}, {}

    def mae_test(name, other):
        dd = P.abs_err_diff(other, nf, m)
        p = P.sign_flip_p(dd)
        stat, pdm, df_ = P.dm_hln(dd)
        tests[name] = {"mean_d": float(dd.mean()), "p_perm": p, "dm_hln_stat": stat, "dm_hln_p": pdm,
                       "boot_ci_game": P.boot_ci(dd), "boot_ci_week": P.boot_ci(dd, clusters=wk),
                       "nfelo_closer": int((dd > 0).sum()), "ours_closer": int((dd < 0).sum()),
                       "R": r_dm(other - m, nf - m), "label_if_rejected": P.label(float(dd.mean()), True, "ours", "nfelo")}
        ps[name] = p

    mae_test("H1 MAE Elo vs nfelo", elo)
    if g3 is not None:
        mae_test("H2 MAE G3 vs nfelo", fc["g3"])
    enc = P.encompass(m, elo, nf)
    tests["H3 encompassing: nfelo adds beyond Elo (lam=0)"] = {"lam": enc["lam"], "se_lam": enc["se_lam"], "p": enc["p_lam0"]}
    tests["H4 encompassing: Elo adds beyond nfelo (lam=1)"] = {"lam": enc["lam"], "se_lam": enc["se_lam"], "p": enc["p_lam1"]}
    ps["H3 encompassing: nfelo adds beyond Elo (lam=0)"] = enc["p_lam0"]
    ps["H4 encompassing: Elo adds beyond nfelo (lam=1)"] = enc["p_lam1"]
    keep = (m != 0) & ~np.isnan(d["nf_p"].to_numpy())
    if keep.sum() >= 30:
        y = (m[keep] > 0).astype(float)
        eb = d["elo_p"].to_numpy()[keep]
        nb = d["nf_p"].to_numpy()[keep]
        bd = P.brier_diff(eb, nb, y)
        tests["H5 Brier win prob Elo vs nfelo"] = {"n": int(keep.sum()), "mean_d": float(bd.mean()), "p_perm": P.sign_flip_p(bd),
                                                  "brier_elo": float(((eb - y) ** 2).mean()), "brier_nfelo": float(((nb - y) ** 2).mean()),
                                                  "logloss_elo": float(-(y * np.log(eb) + (1 - y) * np.log(1 - eb)).mean()),
                                                  "logloss_nfelo": float(-(y * np.log(nb) + (1 - y) * np.log(1 - nb)).mean())}
        ps["H5 Brier win prob Elo vs nfelo"] = tests["H5 Brier win prob Elo vs nfelo"]["p_perm"]
    out["tests"] = tests
    out["holm_alpha_0.05"] = {k: {"level": lv, "reject": bool(rej)} for k, (lv, rej) in holm_levels(ps, 0.05).items()}
    out["verdict_status"] = label
    # descriptive only
    e_close = P.encompass(m, close, nf)
    out["descriptive"] = {"nfelo_beyond_close_lam": e_close["lam"], "nfelo_beyond_close_se": e_close["se_lam"],
                          "elo_beyond_close_lam": P.encompass(m, close, elo)["lam"]}
    if g3 is not None:
        e = P.encompass(m, fc["g3"], nf)
        out["descriptive"]["g3_vs_nfelo_lam"] = e["lam"]
    if "nf_line_latest" in d.columns:
        nl = -d["nf_line_latest"].to_numpy()
        ok = ~np.isnan(nl)
        out["descriptive"]["latest_row_mae"] = float(np.abs(nl[ok] - m[ok]).mean()) if ok.any() else None
        out["descriptive"]["latest_row_n"] = int(ok.sum())
        out["descriptive"]["first_row_mae_same_games"] = float(np.abs(nf[ok] - m[ok]).mean()) if ok.any() else None
    by_v = {}
    for v in d["version"].unique().to_list():
        i = (d["version"] == v).to_numpy()
        by_v[str(v) or "(empty)"] = {"n": int(i.sum()), "mae_nfelo": float(np.abs(nf[i] - m[i]).mean())}
    out["mae_by_ledger_version"] = by_v
    return out


def main():
    clone, stem = sys.argv[1], sys.argv[2]
    g3 = None
    label = "INTERIM, descriptive (no verdict)"
    if "--g3" in sys.argv:
        g3 = pl.read_csv(sys.argv[sys.argv.index("--g3") + 1])
    if "--label" in sys.argv:
        label = sys.argv[sys.argv.index("--label") + 1]
    sched = load_schedules()
    tmp = Path(tempfile.mkdtemp()) / "schedules.parquet"
    sched.write_parquet(tmp)
    sha_sched = hashlib.sha256(tmp.read_bytes()).hexdigest()
    et = elo_table(sched)
    # Elo reproduction check against the committed per-game file (2022-2025)
    old = pl.read_csv(config.ROOT / "data" / "backtests" / "elo_confirm_games.csv").select("game_id", pl.col("elo").alias("elo_old"))
    chk = et.join(old, on="game_id")
    elo_diff = float((chk["elo"] - chk["elo_old"]).abs().max()) if chk.height else None
    base = (sched.filter(pl.col("game_type") == "REG", pl.col("week") >= MIN_WEEK, pl.col("result").is_not_null(), pl.col("season") >= 2024)
            .select("game_id", "season", "week", "gameday", "gametime", "result", "spread_line").join(et, on="game_id", how="left"))
    first = H.first_appearance(clone)
    kick, status = {}, []
    for r in base.iter_rows(named=True):
        try:
            kick[r["game_id"]] = H.kickoff_utc(r["gameday"], r["gametime"])
        except ValueError:
            pass
    latest = H.latest_before_kickoff(clone, kick)
    rows, counts = [], {}
    for r in base.iter_rows(named=True):
        k = kick.get(r["game_id"])
        cl = "no_kickoff" if k is None else H.classify(first, r["game_id"], k)
        key = (r["season"], cl)
        counts[key] = counts.get(key, 0) + 1
        if cl == "before" and r["elo"] is not None:
            row = first[r["game_id"]]["row"]
            lt = latest.get(r["game_id"])
            rows.append({**r, "nf_line": fnum(row.get("home_line_pre_regression")), "nf_p": fnum(row.get("home_probability_nfelo")),
                         "version": row.get("nfelo_version", ""), "nf_line_latest": fnum(lt.get("home_line_pre_regression")) if lt else float("nan")})
    allg = pl.DataFrame(rows).filter(pl.col("nf_line").is_not_nan())
    res = {"label": label, "schedule_sha256": sha_sched, "nfelo_head": subprocess.run(["git", "-C", clone, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
           "elo_max_abs_diff_vs_committed_2022_25": elo_diff, "first_commit_counts": {f"{k[0]} {k[1]}": v for k, v in sorted(counts.items())},
           "g3_file": None if g3 is None else int(g3.height), "samples": {}}
    for name, seasons in SAMPLES.items():
        df = allg.filter(pl.col("season").is_in(seasons))
        res["samples"][name] = analyse(df, g3, label)
        res["samples"][name]["max_week_included"] = int(df["week"].max()) if df.height and seasons == [2026] else None
    Path(stem).with_suffix(".json").write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()

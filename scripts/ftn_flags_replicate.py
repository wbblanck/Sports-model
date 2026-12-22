"""One-test replication of FTN test T1 on 2026 (docs/ftn_flags_replication_preregistration.md).

    python scripts/ftn_flags_replicate.py --check   # data-readiness guard only: reads no flag value, no outcome
    python scripts/ftn_flags_replicate.py           # the replication: refuses before 2026 week 18 is in, runs once

Frozen from data/backtests/ftn_flags.json (training 2022-2023): market pass_int, a = 0.0, b = 0.25, c = -0.25.
Writes data/backtests/ftn_flags_replication.json and docs/ftn_flags_replication_report.md, and refuses to overwrite them."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

from nflbet import config
from nflbet.props import ftn_flags as F
from nflbet.props import player_proj as M

ROOT = Path(__file__).resolve().parents[1]
SEASON, LAST_WEEK = 2026, 18
MARKET = "pass_int"
FROZEN = {"a": 0.0, "b": 0.25, "c": -0.25}          # copied from ftn_flags.json T1; a test checks they still match
MIN_ROWS, MIN_WEEKS, MIN_GAMES_PER_WEEK = 400, 15, 10
ALPHA = 0.05
OUT_JSON = config.ROOT / "data" / "backtests" / "ftn_flags_replication.json"
OUT_MD = config.ROOT / "docs" / "ftn_flags_replication_report.md"


def _eval_module():
    spec = importlib.util.spec_from_file_location("ftn_flags_eval", ROOT / "scripts" / "ftn_flags_eval.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def readiness(pbp: pl.DataFrame, ftn: pl.DataFrame, st: pl.DataFrame) -> dict:
    """Is the 2026 regular season complete in all three sources? Uses only counts of weeks, games and rows:
    no flag value and no outcome. `pbp` needs season, season_type, week, game_id; `ftn` needs season, week,
    nflverse_game_id; `st` is raw player stats (season, week, season_type)."""
    p = pbp.filter(pl.col("season") == SEASON, pl.col("season_type") == "REG")
    f = ftn.filter(pl.col("season") == SEASON, pl.col("week").is_between(1, LAST_WEEK))
    s = st.filter(pl.col("season") == SEASON, pl.col("season_type") == "REG")
    weeks_p = sorted(p["week"].unique().to_list())
    weeks_s = sorted(s["week"].unique().to_list())
    games_f = {int(w): int(n) for w, n in f.group_by("week").agg(pl.col("nflverse_game_id").n_unique()).iter_rows()}
    short = [w for w in range(1, LAST_WEEK + 1) if games_f.get(w, 0) < MIN_GAMES_PER_WEEK]
    ok = (bool(weeks_p) and max(weeks_p) >= LAST_WEEK and bool(weeks_s) and max(weeks_s) >= LAST_WEEK and not short)
    return {"ready": ok, "pbp_last_week": max(weeks_p, default=None), "stats_last_week": max(weeks_s, default=None),
            "ftn_games_by_week": games_f, "ftn_weeks_short": short}


def evaluate(x: pl.DataFrame) -> dict:
    """The registered statistic on T1 rows (usage, team_factor, opp_factor, F1, actual, season, week): frozen
    proj = usage x team_factor^a x opp_factor^b and adjusted = proj x F1^c; difference of mean squared errors
    (adjusted minus current), week-clustered bootstrap (4,000, seed 7), two-sided percentile p."""
    x = x.filter(pl.col("season") == SEASON, pl.col("week") <= LAST_WEEK)
    x = M.project(x, {MARKET: {"a": FROZEN["a"], "b": FROZEN["b"]}})
    co = F.to_pressure_cols(x.with_columns(pl.lit(1.0).alias("F2"))).with_columns(
        F.adjusted({MARKET: (FROZEN["c"], 0.0)}).alias("adj"))
    a, p, j = (co[k].to_numpy().astype(float) for k in ("actual", "proj", "adj"))
    wk = co["week"].to_numpy()
    diff = (j - a) ** 2 - (p - a) ** 2
    bs = F.cluster_boot(diff, wk)
    pv = F.boot_p(bs)
    resid = a - p
    lf = np.log(co["D"].to_numpy().astype(float))
    n_weeks = int(len(np.unique(wk)))
    enough = len(a) >= MIN_ROWS and n_weeks >= MIN_WEEKS
    half = {"weeks_1_9": float(diff[wk <= 9].mean()) if (wk <= 9).any() else None,
            "weeks_10_18": float(diff[wk >= 10].mean()) if (wk >= 10).any() else None}
    return {"n": len(a), "weeks": n_weeks, "mse_current": float(np.mean((p - a) ** 2)),
            "mse_adjusted": float(np.mean((j - a) ** 2)), "diff": float(diff.mean()),
            "ci95": [float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975))], "p": pv,
            "mae_current": float(np.mean(np.abs(p - a))), "mae_adjusted": float(np.mean(np.abs(j - a))),
            "bias_current": float(np.mean(resid)), "diff_by_half": half,
            "corr_logIW_residual": float(np.corrcoef(lf, resid)[0, 1]) if np.std(lf) > 0 else None,
            "enough_data": enough,
            "verdict": "INCONCLUSIVE" if not enough else ("PASS" if (diff.mean() < 0 and pv < ALPHA) else "FAIL")}


def load_all():
    import nflreadpy as nfl

    ev = _eval_module()
    seasons = [2021, 2022, 2023, 2024, 2025, SEASON]
    flag_seasons = seasons[1:]
    st = M.stats(seasons, ev.STAT_X)
    imp = M.implied_points(seasons)
    ftn = nfl.load_ftn_charting(seasons=flag_seasons)
    pbp = nfl.load_pbp(seasons=flag_seasons)
    return ev, st, imp, ftn, pbp


def main() -> None:
    check_only = "--check" in sys.argv
    if not check_only and (OUT_JSON.exists() or OUT_MD.exists()):
        sys.exit("The replication has been run already (output exists); it runs once. Nothing was changed.")
    ev, st, imp, ftn, pbp = load_all()
    ready = readiness(pbp.select("season", "season_type", "week", "game_id"),
                      ftn.select("season", "week", "nflverse_game_id"),
                      st.select("season", "week", pl.lit("REG").alias("season_type")))
    print(json.dumps(ready, indent=1))
    if check_only:
        return
    if not ready["ready"]:
        sys.exit("2026 week 18 is not in all three sources yet; the replication does not run. Nothing was changed.")
    pbp = pbp.select("game_id", "play_id", "season", "week", "season_type", "posteam", "pass", "pass_attempt",
                     "qb_spike", "qb_kneel", "passer_id", "receiver_id", "complete_pass")
    x = ev.build_rows(st, imp, ftn, pbp)["T1"]
    res = {"frozen": FROZEN, "season": SEASON, "readiness": ready, **evaluate(x)}
    OUT_JSON.write_text(json.dumps(res, indent=1, default=str))
    md = ["# FTN charting flags, T1 replication on 2026", "",
          "Pre-registration: docs/ftn_flags_replication_preregistration.md. Frozen: a = 0.0, b = 0.25, c = -0.25 (from 2022-2023).", "",
          "| Rows | Weeks | MSE current | MSE adjusted | Diff (95% interval) | p | Verdict |", "|---|---|---|---|---|---|---|",
          f"| {res['n']:,} | {res['weeks']} | {res['mse_current']:.4f} | {res['mse_adjusted']:.4f} | {res['diff']:+.5f} "
          f"({res['ci95'][0]:+.5f} to {res['ci95'][1]:+.5f}) | {res['p']:.4f} | **{res['verdict']}** |"]
    OUT_MD.write_text("\n".join(md) + "\n")
    print("\n".join(md))
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    main()

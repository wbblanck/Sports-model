"""Walk-forward ridge_v2 game forecasts (market-hawk, no weather) for 2018-2023, saved for the props test
(docs/props_game_ridge_preregistration.md). Validation 1: reproduces market-hawk's recorded per-season MAE.

Only games of seasons <= 2023 are kept from nflverse games.csv, dropped by the season column before any other use.
Needs market-hawk (commit 3d0b85f) installed read-only (pip install -e <checkout> --no-deps) and its nflverse panels
built with nfl_market.data.nflverse_ext.download(2023). Writes data/backtests/game_ridge_v2_forecasts_2018_2023.csv.
"""
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "backtests" / "game_ridge_v2_forecasts_2018_2023.csv"
REPORT = ROOT / "data" / "backtests" / "game_ridge_v2_forecasts_report.json"
MH = Path("/home/user/wbblanck/market-hawk")
MH_COMMIT = "3d0b85f"
SEASONS = list(range(2018, 2024))
def _recorded() -> dict:
    """market-hawk docs/results/step4_model_health.json, ridge_v2 per-season rows, experiment 20261125-v2-epa-qb-01."""
    rows = json.loads((MH / "docs" / "results" / "step4_model_health.json").read_text())
    return {int(r["fold_id"]): (r["mae_margin"], r["mae_total"]) for r in rows
            if r["model_id"] == "ridge_v2" and r["scope"] == "fold" and r["experiment_id"] == "20261125-v2-epa-qb-01"
            and int(r["fold_id"]) in SEASONS}


TOL = 0.02


def main() -> int:
    head = subprocess.run(["git", "-C", str(MH), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    from nfl_market.data.games import download_games, load_games
    from nfl_market.models.ridge_model import ridge_v2
    from nfl_market.models.runner import attach_outcomes, metrics_table, run_walkforward

    raw = pd.read_csv(download_games(), low_memory=False, usecols=lambda c: True)
    raw = raw[raw["season"] <= 2023]
    filt = Path("/home/user/games_through_2023.csv")
    raw.to_csv(filt, index=False)
    games = load_games(filt)
    assert games["season"].max() <= 2023
    t0 = time.time()
    preds = run_walkforward(games, [ridge_v2()], SEASONS, verbose=True)
    secs = time.time() - t0
    out = attach_outcomes(preds, games)
    m = metrics_table(preds, games, by=("model_id", "fold_id"))
    RECORDED = _recorded()
    assert sorted(RECORDED) == SEASONS
    check, ok = {}, True
    for s in SEASONS:
        r = m[m.fold_id == str(s)].iloc[0]
        d1, d2 = r["mae_margin"] - RECORDED[s][0], r["mae_total"] - RECORDED[s][1]
        check[s] = {"mae_margin": float(r["mae_margin"]), "mae_total": float(r["mae_total"]), "diff_margin": float(d1),
                    "diff_total": float(d2), "n": int(r["n_games"])}
        ok &= abs(d1) <= TOL and abs(d2) <= TOL
    keep = ["game_id", "season", "week", "kickoff_utc", "home_team", "away_team"]
    f = preds[["game_id", "pred_margin", "pred_total"]].merge(games[keep], on="game_id")
    f = f.sort_values(["kickoff_utc", "game_id"]).reset_index(drop=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    f.to_csv(OUT, index=False)
    sha = hashlib.sha256(OUT.read_bytes()).hexdigest()
    rep = {"market_hawk_commit_checkout": head, "market_hawk_commit_required": MH_COMMIT, "games": len(f), "seconds": secs,
           "reproduction_within_tol": bool(ok), "tolerance": TOL, "per_season": check, "sha256": sha,
           "missing_pred": int(f[["pred_margin", "pred_total"]].isna().any(axis=1).sum())}
    REPORT.write_text(json.dumps(rep, indent=1) + "\n")
    print(json.dumps(rep, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

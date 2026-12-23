"""Market Hawk's ridge_v2 game forecasts for 2018-2026, inputs of B-G on 2024-2025
(docs/props_all_models_test_preregistration.md). Same walk-forward run as scripts/game_ridge_forecasts.py (on main),
with the seasons extended. The 2025 forecasts are made only to be player-model inputs and are never compared with 2025
results: no error of a game forecast is computed for any season here. The read of Market Hawk's locked 2025 season is
logged with its own read_holdout. Validation: the 2018-2023 rows must match the committed file B-G was explored with to 0.001
points (machines differ in the last decimals); those rows are then kept as committed.

    PYTHONPATH=src:scripts python scripts/allmodels_game_ridge.py <market-hawk checkout>
"""
from __future__ import annotations

import io
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import mh_game_inputs as MI
from nflbet.config import ROOT

OUT = ROOT / "data" / "cache" / "edge_audit" / "game_ridge_v2_forecasts_2018_2026.csv"
OLD = "origin/main:data/backtests/game_ridge_v2_forecasts_2018_2023.csv"
PURPOSE = ("Sports-model player-prop backtest: ridge_v2 game forecasts of 2025 made only as inputs to a player model (B-G); "
           "no game forecast is scored against a 2025 result. Owner approved 2025 games as inputs only, 2026-12-22.")


def main() -> int:
    repo = Path(sys.argv[1]).resolve()
    sys.path.insert(0, str(repo / "src"))
    from nfl_market.data import games as G, nflverse_ext as X
    from nfl_market.models import runner as R
    from nfl_market.models.ridge_model import ridge_v2

    ext_dir = ROOT / "data" / "cache" / "mh_ext_holdout"
    MI.open_holdout(repo, ext_dir, PURPOSE)
    from nfl_market.models import folds as F
    allow = lambda ids, *a, **k: pd.Series(False, index=ids.index)
    R.is_holdout = F.is_holdout = allow                  # in this process only; the read is logged above
    X.download(2026, out_dir=ext_dir)
    from nfl_market.features import external as EXT
    EXT._PANELS = X.load_panels(ext_dir)                 # the panels with 2025, kept out of Market Hawk's own folder
    games = G.load_games(include_holdout=True)
    games = games[games["season"] <= 2026].reset_index(drop=True)
    preds = R.run_walkforward(games, [ridge_v2()], list(range(2018, 2027)), verbose=False)
    keep = ["game_id", "season", "week", "kickoff_utc", "home_team", "away_team"]
    f = preds[["game_id", "pred_margin", "pred_total"]].merge(games[keep], on="game_id")
    f = f.sort_values(["kickoff_utc", "game_id"]).reset_index(drop=True)
    old = subprocess.run(["git", "show", OLD], capture_output=True, text=True, cwd=ROOT, check=True).stdout
    old = pd.read_csv(io.StringIO(old))
    j = old.merge(f, on="game_id", suffixes=("_old", ""))
    assert len(j) == len(old), "games missing from the extended run"
    worst = max(float(np.abs(j[c] - j[f"{c}_old"]).max()) for c in ("pred_margin", "pred_total"))
    print(f"2018-2023: {len(j)} games, largest difference from the committed forecasts {worst:.2e}")
    assert worst < 1e-3, "the extended run does not reproduce the committed forecasts"
    keep_old = old.set_index("game_id")[["pred_margin", "pred_total"]]
    at = f["game_id"].isin(keep_old.index)               # 2018-2023 stay exactly the committed values
    f.loc[at, ["pred_margin", "pred_total"]] = keep_old.loc[f.loc[at, "game_id"]].to_numpy()
    assert f[["pred_margin", "pred_total"]].notna().all().all()
    f.to_csv(OUT, index=False)
    print(f"{len(f)} games -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

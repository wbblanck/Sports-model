"""The Market Hawk game columns (G, E, W of docs/props_all_models_preregistration.md), one row per game, made by
Market Hawk's own unmodified code.

    python scripts/mh_game_inputs.py <market-hawk checkout> <last season> <out.parquet>

Market Hawk's loader leaves its locked 2025 season out and its feature builder refuses it, so a last season above
2024 is not possible here. The checkout's commit is stored in the output (column mh_commit).
"""
import subprocess
import sys
from pathlib import Path

import pandas as pd

FIRST = 2010


def main() -> int:
    if len(sys.argv) != 4:
        print(__doc__)
        return 2
    repo, last, out = Path(sys.argv[1]).resolve(), int(sys.argv[2]), Path(sys.argv[3])
    sys.path.insert(0, str(repo / "src"))
    from nfl_market.data import games as G, nflverse_ext as X
    from nfl_market.features.external import ExternalFeatures
    from nfl_market.features.weather import WeatherFeatures
    from nfl_market.models.features import team_features

    G.download_games()
    X.download(last)
    games = G.load_games()
    games = games[games["season"] <= last].reset_index(drop=True)
    rows = games[games["season"] >= FIRST]
    base = team_features(games, rows)
    ext = ExternalFeatures(games).features(rows)
    wx = WeatherFeatures().features(rows)
    wx.index = rows.index
    keep = rows[["game_id", "season", "week", "home_team", "away_team"]].rename(columns={"week": "game_week"})
    base = base.drop(columns=[c for c in base.columns if c.endswith("_utc") or c in keep.columns])
    t = pd.concat([keep, base, ext.drop(columns=[c for c in ext.columns if c.endswith("_utc")]), wx], axis=1)
    t["mh_commit"] = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=repo).stdout.strip()
    assert t["game_id"].is_unique and t.columns.is_unique
    out.parent.mkdir(parents=True, exist_ok=True)
    t.to_parquet(out, index=False)
    print(f"{len(t):,} games {int(t.season.min())}-{int(t.season.max())}, {len(t.columns)} columns -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

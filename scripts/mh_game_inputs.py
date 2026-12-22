"""The Market Hawk game columns (G, E, W of docs/props_all_models_preregistration.md), one row per game, made by
Market Hawk's own unmodified code.

    python scripts/mh_game_inputs.py <market-hawk checkout> <last season> <out.parquet> [tweaks ref]

With a git ref of the checkout (the branch holding scripts/experiments/tweaks), also the opponent-adjusted EPA ratings
(oa_*) and the past-lines ratings (mkt_*), made by that ref's own two modules with the study's settings.

Market Hawk's loader leaves its locked 2025 season out and its feature builder refuses it, so a last season above
2024 is not possible here. The checkout's commit is stored in the output (column mh_commit).
"""
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd

FIRST = 2010


def ratings(repo: Path, ref: str, games: pd.DataFrame) -> pd.DataFrame:
    """oa and mkt columns for every game from 2004, by the ref's own modules (half-life 16 weeks; penalties 300 and 20)."""
    from nfl_market.data import games as G, nflverse_ext as X
    from nfl_market.models.folds import prediction_time
    git = lambda *a: subprocess.run(["git", *a], capture_output=True, text=True, cwd=repo, check=True).stdout
    with tempfile.TemporaryDirectory() as tmp:
        for name in ("oa_epa", "mkt_rating"):
            code = git("show", f"{ref}:scripts/experiments/tweaks/{name}.py")
            code = code.replace("ROOT = Path(__file__).resolve().parents[3]", f"ROOT = Path({str(repo)!r})")
            (Path(tmp) / f"{name}.py").write_text(code)
        sys.path.insert(0, tmp)
        import mkt_rating
        import oa_epa
        d = games.assign(T=prediction_time(games).to_numpy(), neutral=games["neutral_site"].astype(float))
        d = d.merge(G.load_nflverse_lines()[["game_id", "spread_line", "total_line"]], on="game_id", how="left")
        d = d[d["season"] >= 2004]
        t = oa_epa.build(d, X.load_panels()["team"], 16.0, 300.0).merge(mkt_rating.build(d, 16.0, 20.0), on="game_id", how="outer")
    t["tweaks_commit"] = git("rev-parse", ref).strip()
    return t


def main() -> int:
    if len(sys.argv) not in (4, 5):
        print(__doc__)
        return 2
    repo, last, out = Path(sys.argv[1]).resolve(), int(sys.argv[2]), Path(sys.argv[3])
    ref = sys.argv[4] if len(sys.argv) == 5 else None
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
    if ref:
        t = t.merge(ratings(repo, ref, games), on="game_id", how="left")
    t["mh_commit"] = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=repo).stdout.strip()
    assert t["game_id"].is_unique and t.columns.is_unique
    out.parent.mkdir(parents=True, exist_ok=True)
    t.to_parquet(out, index=False)
    print(f"{len(t):,} games {int(t.season.min())}-{int(t.season.max())}, {len(t.columns)} columns -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

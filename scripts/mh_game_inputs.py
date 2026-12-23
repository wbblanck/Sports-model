"""The Market Hawk game columns (G, E, W of docs/props_all_models_preregistration.md), one row per game, made by
Market Hawk's own unmodified code.

    python scripts/mh_game_inputs.py <market-hawk checkout> <last season> <out.parquet> [tweaks ref]

2025 is Market Hawk's locked holdout. Will allowed (2026-12-22, "as inputs only") finished 2025 games to feed player
models; no Market Hawk game forecast is made or scored. A last season of 2025 logs the read with Market Hawk's own
read_holdout (config/holdout/access_log.jsonl), lifts the season's block inside this process only, and builds its panels
in data/cache/mh_ext_holdout so Market Hawk's own panels stay free of 2025.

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


PURPOSE = ("Sports-model player-prop backtest: finished 2025 games as inputs to player models only; no Market Hawk "
           "game forecast is made or scored. Approved by the owner 2026-12-22.")


def open_holdout(repo: Path, ext_dir: Path, purpose: str = PURPOSE) -> None:
    """Record the 2025 read, then lift Market Hawk's season block for this process. Panels go to ext_dir."""
    import shutil

    from nfl_market import holdout as H
    from nfl_market.data import games as G, nflverse_ext as X
    from nfl_market.features import external as EXT
    G.download_games()
    every = G.load_games(include_holdout=True)
    H.read_holdout(every, experiment_id="sports-model-props-2024-25",
                   purpose=purpose)
    X.holdout_seasons = lambda *a, **k: frozenset()
    EXT.is_holdout = lambda ids, *a, **k: pd.Series(False, index=ids.index)
    ext_dir.mkdir(parents=True, exist_ok=True)
    for f in Path(X.EXT_DIR).glob("*"):                                  # seasons already built are reused, not refetched
        if f.is_file() and not (ext_dir / f.name).exists():
            shutil.copy2(f, ext_dir / f.name)


def ratings(repo: Path, ref: str, games: pd.DataFrame, ext_dir: Path, holdout: bool) -> pd.DataFrame:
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
        d = d.merge(G.load_nflverse_lines(include_holdout=holdout)[["game_id", "spread_line", "total_line"]], on="game_id", how="left")
        d = d[d["season"] >= 2004]
        t = oa_epa.build(d, X.load_panels(ext_dir)["team"], 16.0, 300.0).merge(mkt_rating.build(d, 16.0, 20.0), on="game_id", how="outer")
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
    from nfl_market.features import weather as W
    from nfl_market.models.features import team_features

    holdout = last >= 2025
    ext_dir = Path(X.EXT_DIR)
    if holdout:
        ext_dir = Path(__file__).resolve().parents[1] / "data" / "cache" / "mh_ext_holdout"
        open_holdout(repo, ext_dir)
    else:
        G.download_games()
    X.download(last, out_dir=ext_dir)
    games = G.load_games(include_holdout=holdout)
    games = games[games["season"] <= last].reset_index(drop=True)
    rows = games[games["season"] >= FIRST]
    base = team_features(games, rows)
    ext = ExternalFeatures(games, X.load_panels(ext_dir)).features(rows)
    recorded = W.recorded_table(G._read_raw(None), X.load_weather_panel(ext_dir)) if holdout else None
    wx = W.WeatherFeatures(recorded=recorded).features(rows)
    wx.index = rows.index
    keep = rows[["game_id", "season", "week", "home_team", "away_team"]].rename(columns={"week": "game_week"})
    base = base.drop(columns=[c for c in base.columns if c.endswith("_utc") or c in keep.columns])
    t = pd.concat([keep, base, ext.drop(columns=[c for c in ext.columns if c.endswith("_utc")]), wx], axis=1)
    if ref:
        t = t.merge(ratings(repo, ref, games, ext_dir, holdout), on="game_id", how="left")
    t["mh_commit"] = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=repo).stdout.strip()
    assert t["game_id"].is_unique and t.columns.is_unique
    out.parent.mkdir(parents=True, exist_ok=True)
    t.to_parquet(out, index=False)
    print(f"{len(t):,} games {int(t.season.min())}-{int(t.season.max())}, {len(t.columns)} columns -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

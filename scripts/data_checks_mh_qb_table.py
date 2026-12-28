"""The games table Market Hawk's quarterback ratings read, without its 2025 holdout, for check 1's G-B quarterback inputs.

    python scripts/data_checks_mh_qb_table.py <market-hawk checkout of branch claude/project-thread-9k072e>

Writes <checkout>/data/processed/tweak_table_oa.parquet. Then, in that checkout, run scripts/experiments/tweaks/qb_rating.py
with `starters` and `write chart 1 3` (the frozen settings) to make qb_mkt.parquet."""
import sys

sys.path.insert(0, f"{sys.argv[1]}/src")
from nfl_market.data.games import load_games, load_nflverse_lines  # noqa: E402
from nfl_market.models.folds import labelled, prediction_time  # noqa: E402

g = load_games()
g = g[labelled(g)].sort_values(["kickoff_utc", "game_id"]).reset_index(drop=True)
if (g.season == 2025).any():
    raise SystemExit("2025 is Market Hawk's locked season and must not be in this table")
g["T"] = prediction_time(g).to_numpy()
out = g.merge(load_nflverse_lines()[["game_id", "spread_line", "total_line"]].drop_duplicates("game_id"), on="game_id",
              how="left", suffixes=("_x", ""))
if "neutral" not in out:
    out["neutral"] = out["neutral_site"]
keep = ["game_id", "season", "week", "T", "label_available_at_utc", "neutral", "spread_line", "total_line", "home_team", "away_team"]
out = out[out.season >= 2000][keep]
out.to_parquet(f"{sys.argv[1]}/data/processed/tweak_table_oa.parquet", index=False)
print(out.shape, out.season.min(), out.season.max())

"""Validation 2 of docs/props_game_ridge_preregistration.md: ridge_v2 forecasts are point in time.
(a) Scrambling every score from a cut-off week on leaves all forecasts up to that week identical (and changes later ones);
(b) an injury row dated after a game's prediction time does not change that game's forecast, one dated before does.
Season 2020 only, nothing from 2024+. Writes data/backtests/game_ridge_validation2.json."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
GAMES = Path("/home/user/games_through_2023.csv")
SEASON, CUT_WEEK = 2020, 10


def run(games, panels=None):
    from nfl_market.features.external import set_panels
    from nfl_market.models.ridge_model import ridge_v2
    from nfl_market.models.runner import run_walkforward
    set_panels(panels)
    try:
        return run_walkforward(games, [ridge_v2()], [SEASON]).set_index("game_id")[["pred_margin", "pred_total", "week"]]
    finally:
        set_panels(None)


def main() -> int:
    from nfl_market.data.games import load_games
    from nfl_market.features.external import default_panels
    from nfl_market.models.folds import prediction_time

    games = load_games(GAMES)
    base = run(games)
    res = {}
    # (a) scramble scores from the cut-off week on
    cut = games[(games.season == SEASON) & (games.week == CUT_WEEK)]["kickoff_utc"].min()
    late = (games.kickoff_utc >= cut) & games.home_score.notna()
    rng = np.random.default_rng(1)
    g2 = games.copy()
    g2.loc[late, "home_score"] = rng.integers(0, 50, int(late.sum())).astype(float)
    g2.loc[late, "away_score"] = rng.integers(0, 50, int(late.sum())).astype(float)
    scr = run(g2)
    both = base.join(scr, rsuffix="_s")  # noqa
    early = both[both.week <= CUT_WEEK]
    later = both[both.week > CUT_WEEK]
    res["scramble"] = {"games_up_to_cut_week": int(len(early)), "max_abs_diff_up_to_cut_week": float(
        max((early.pred_margin - early.pred_margin_s).abs().max(), (early.pred_total - early.pred_total_s).abs().max())),
        "games_after": int(len(later)), "after_changed": int(((later.pred_margin - later.pred_margin_s).abs() > 1e-9).sum())}
    # (b) an injury row after / before a game's prediction time
    panels = default_panels()
    g = games[(games.season == SEASON) & (games.week == 12)].sort_values("kickoff_utc").iloc[0]
    T = prediction_time(games[games.game_id == g.game_id]).iloc[0]
    qb = panels["qb"].merge(games[["game_id", "kickoff_utc"]], on="game_id")
    qb = qb[(qb.team == g.home_team) & (qb.kickoff_utc < g.kickoff_utc)]
    last = qb[qb.kickoff_utc == qb.kickoff_utc.max()].sort_values("dropbacks", ascending=False).iloc[0]

    def with_injury(when):
        p = dict(panels)
        row = {c: np.nan for c in panels["injuries"].columns}
        row.update({"season": SEASON, "week": int(g.week), "team": g.home_team, "gsis_id": last.player_id,
                    "report_status": "Out", "date_modified": when})
        p["injuries"] = pd.concat([panels["injuries"], pd.DataFrame([row])], ignore_index=True)
        return p
    after = run(games, with_injury(T + pd.Timedelta(hours=1)))
    before = run(games, with_injury(T - pd.Timedelta(hours=1)))
    res["injury"] = {"game": g.game_id, "prediction_time": str(T), "starter": str(last.player_id),
                     "diff_when_dated_after": float(abs(after.loc[g.game_id, "pred_margin"] - base.loc[g.game_id, "pred_margin"])
                                                   + abs(after.loc[g.game_id, "pred_total"] - base.loc[g.game_id, "pred_total"])),
                     "diff_when_dated_before": float(abs(before.loc[g.game_id, "pred_margin"] - base.loc[g.game_id, "pred_margin"])
                                                    + abs(before.loc[g.game_id, "pred_total"] - base.loc[g.game_id, "pred_total"]))}
    res["pass"] = bool(res["scramble"]["max_abs_diff_up_to_cut_week"] == 0 and res["scramble"]["after_changed"] > 0
                       and res["injury"]["diff_when_dated_after"] == 0 and res["injury"]["diff_when_dated_before"] > 0)
    (ROOT / "data" / "backtests" / "game_ridge_validation2.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())

"""Completions and interceptions of the two play-by-play simulators with the starting quarterback's own numbers (nflbet.gamesim.qb_own),
for the All models page. Forecasts only: no price is read and no side is chosen. Made beside the week's saved files, which stay as they are.

    PYTHONPATH=src:scripts python scripts/qb_own_week.py        the current week's games that have not started

Writes data/live/model_forecasts/<season>_w<week>/qbown.parquet and qbown.json. A game already started keeps its earlier rows."""
from __future__ import annotations

import json
import sys

import polars as pl

from nflbet.config import ROOT
from nflbet.gamesim import int_forward as I, mix_v2 as M, qb_own as QO
from nflbet.props import live as Lv

sys.path.insert(0, str(ROOT / "scripts"))
from model_forecasts import own_line  # noqa: E402

HOME = ROOT / "data" / "live" / "model_forecasts"
MODELS = {"game sim, QB's own numbers": I.old_named, "next game sim, QB's own numbers": I.next_named}
LINES = {"pass_cmp": ("cmp", range(5, 46)), "pass_int": ("int", range(0, 5))}      # half lines, as edge_week.GRID


def chances(res: dict, todo: pl.DataFrame, rosters: dict, season: int, week: int, model: str) -> list[dict]:
    """One row per starting quarterback, stat and half line: the share of simulated games over it."""
    out = []
    for r in todo.iter_rows(named=True):
        if r["game_id"] not in res:
            continue
        for side, team in enumerate((r["home_team"], r["away_team"])):
            qb = rosters[(season, week, team)]["qb"]
            for market, (stat, lines) in LINES.items():
                x = res[r["game_id"]][stat][:, side]
                out += [{"market": market, "game_id": r["game_id"], "player_id": qb, "model": model, "line": n + 0.5,
                         "p": float((x > n + 0.5).mean())} for n in lines]
    return out


def beside(lines: pl.DataFrame, saved: pl.DataFrame) -> tuple[pl.DataFrame, list[str]]:
    """Each model's own line, only for players the week's saved file has in that stat, under its name and team for them (a
    second spelling would make a second row on the page). Returns (rows, ids of the quarterbacks left out)."""
    who = saved.select("market", "game_id", "player_id", "player_name", "team").unique()
    out = own_line(lines).with_columns(pl.col("value").round(3).cast(pl.Float32))
    lost = sorted(out.join(who, on=["market", "game_id", "player_id"], how="anti")["player_id"].unique().to_list())
    return out.join(who, on=["market", "game_id", "player_id"]).select(saved.columns), lost


def main() -> int:
    season, week, now = M.SEASON, Lv.current_week(M.SEASON), Lv.now_utc()
    folder = HOME / f"{season}_w{week:02d}" if week else None
    if folder is None or not (folder / "forecasts.parquet").exists():
        print(f"no saved forecasts for {season} week {week} to stand beside")
        return 1
    data = {**M.load_inputs(), "now": now}
    sched, report, games, todo, kick, starting = I.slate(data, season, week, now)
    if not todo.height:
        print(f"no game left to start in week {week}")
        return 0
    ros = {(season, week, t): v["roster"] for t, v in I.lineups(data, season, week, report, todo, starting).items()}
    shift = QO.shift(data, season, week, sched, report, games)
    rows = []
    for model, run in MODELS.items():
        rows += chances(run(data, season, week, sched, report, games, todo, ros, shift=shift), todo, ros, season, week, model)
    saved = pl.read_parquet(folder / "forecasts.parquet")
    out, lost = beside(pl.DataFrame(rows), saved)
    done = Lv.now_utc()
    started = [g for g, k in kick.items() if k <= done]          # a game that started while this ran is not saved
    out = out.filter(~pl.col("game_id").is_in(started))
    remade = [g for g in todo["game_id"].to_list() if g not in started]
    path = folder / "qbown.parquet"
    if path.exists():
        old = pl.read_parquet(path)
        out = pl.concat([old.filter(~pl.col("game_id").is_in(remade)), out])
    out.sort("market", "game_id", "player_id", "model").write_parquet(path)
    names = dict(data["players"].select("gsis_id", "display_name").drop_nulls().iter_rows())
    rec = {"season": season, "week": week, "saved_utc": done.isoformat(timespec="seconds"), "models": sorted(out["model"].unique().to_list()),
           "games": sorted(out["game_id"].unique().to_list()), "left_out": [names.get(q, q) for q in lost]}
    (folder / "qbown.json").write_text(json.dumps(rec, indent=1) + "\n")
    print(f"week {week}: {out.height} lines for {len(rec['games'])} games; not on the page's saved list: {', '.join(rec['left_out']) or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

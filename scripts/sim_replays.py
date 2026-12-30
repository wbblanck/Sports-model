"""The simulator's forecast run, for when props mix v2 has not already saved a current one (docs/sim_record.md). Saves the same two
things from one run: the forecast record and the games the Simulator page replays.

  python scripts/sim_replays.py

A saved week is kept for 20 hours, unless a quarterback changed for a game not yet started, or an inactive list has come out
since it was saved (docs/sim_starters.md).
"""
from __future__ import annotations

import datetime as dt
import json

from nflbet.gamesim import forecast as F, mix_v2 as M, replays as RP, starters as ST
from nflbet.props import live as Lv

EVERY = dt.timedelta(hours=20)


def main() -> None:
    week = Lv.current_week(M.SEASON)
    if week is None:
        print("season over"); return
    p, now = RP.path(M.SEASON, week), Lv.now_utc()
    before = json.loads(p.read_text()) if p.exists() else None
    if before:
        age = now - dt.datetime.fromisoformat(before["made_utc"].replace("Z", "+00:00"))
        if age < EVERY:
            import nflreadpy as nfl

            light = {"sched": nfl.load_schedules(seasons=[M.SEASON]), "players": nfl.load_players(), "inj": nfl.load_injuries(seasons=[M.SEASON])}
            why = RP.stale(before, ST.current(light, M.SEASON, week, now)[2], ST.kickoffs(light["sched"], M.SEASON, week), now)
            if not why:
                print(f"simulator, week {week}: saved {age.total_seconds() / 3600:.0f} hours ago; kept"); return
            print(f"simulator, week {week}: {why}")
    data = {**M.load_inputs(), "now": now}
    _, run = F.run(M.SEASON, week, data)
    n, games = F.save(run, M.SEASON, week, data, now)
    print(f"simulator, week {week}: forecasts saved for {n} games not yet started, {RP.KEEP} of {games['sims']:,} games to watch for each")


if __name__ == "__main__":
    main()

"""Full simulated games of this week, play by play, for the retro game on the Simulator page (nflbet.gamesim.replays). Display only.

  python scripts/sim_replays.py          # this week, unless it was saved in the last 20 hours
"""
from __future__ import annotations

import datetime as dt
import json

from nflbet.gamesim import mix_v2 as M, replays as RP
from nflbet.props import live as Lv

EVERY = dt.timedelta(hours=20)


def main() -> None:
    week = Lv.current_week(M.SEASON)
    if week is None:
        print("season over"); return
    p = RP.path(M.SEASON, week)
    if p.exists():
        age = Lv.now_utc() - dt.datetime.fromisoformat(json.loads(p.read_text())["made_utc"].replace("Z", "+00:00"))
        if age < EVERY:
            print(f"simulated games, week {week}: saved {age.total_seconds() / 3600:.0f} hours ago; kept"); return
    d = RP.week(M.SEASON, week, M.load_inputs())
    print(f"simulated games, week {week}: {len(d['games'])} games, {RP.KEEP} of {d['sims']:,} saved for each: {RP.save(d).name}")


if __name__ == "__main__":
    main()

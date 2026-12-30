# Which players the simulator plays: two phases

Code: `src/nflbet/gamesim/starters.py`. Added 2026-12-28.

## What went wrong
2026 week 16, LAC at MIA. nflverse's schedule named Kyle McCord as MIA's starter; Malik Willis started. The simulator was run
again at 12:31 PM ET that Sunday, after the inactive list, and still used McCord: it read the schedule. ESPN's depth chart and
injury list, saved by the same run, had Willis.

## The rule
For each game not yet started:
1. **Quarterback:** the highest one on ESPN's depth chart whom ESPN's injury list does not have as Out, Doubtful, Injured
   Reserve, Suspension or Physically Unable to Perform. If ESPN cannot say, the schedule's name, logged as `schedule`.
2. **Everyone else:** where ESPN says Out, Doubtful, Questionable or Active, that replaces nflverse's status for the player.
   Only Out and Doubtful count. A healthy inactive (ESPN's "Coach's Decision") and a reserve list change nothing: the
   simulator's injury layer was fitted on injury reports, which hold neither.
3. A game that has started is never changed.

## The two phases
The rule is the same; what ESPN knows differs.
- **projected:** any run more than 90 minutes before kickoff. Depth chart and the injury reports as they stand. Early in
  the week ESPN still shows some statuses from the last game. A "Coach's Decision" from then is ignored, also for the
  quarterback; an injury listed Out stays until ESPN changes it.
- **gameday:** a run inside the 90 minutes before kickoff, when the inactive list is out. Week 16's 1 PM games: all 23
  players listed Questionable on Saturday night were Out or Active in ESPN's list by 12:24 PM Sunday, and each did or did not
  play as it said.

"gameday" is not a promise that the quarterback was confirmed: a healthy scratch or a change in warmups may not show.

## Triggers
- Every Refresh all run reruns props mix version 2 and the game forecasts, so it picks up whatever ESPN then has.
- The replayed games are kept for 20 hours, and are redone sooner when a quarterback changes or an inactive list comes out.
- The late run is the one the timers already aim at, about 25 minutes before kickoff (docs/scheduler.md). Without a working
  timer, start Refresh all by hand between 90 and about 30 minutes before kickoff.

Each forecast run (docs/sim_record.md) appends the quarterback it used for every game to `data/live/sim_starters_2026.csv`.

## How often the rule was right
Depth chart minus injury list, newest snapshot saved before kickoff, against who took the first dropback:

| Weeks 4-15 of 2026 | Right | Team-games |
|---|---|---|
| Newest snapshot before kickoff | 344 | 350 |
| Newest snapshot, when within 24 hours of kickoff | 277 | 278 |
| First snapshot of that week | 335 | 350 |
| For comparison: whoever started the team's last game | 314 | 350 |

Week 16, which prompted the change, is not in the table: the rule was right for 32 of 32, the schedule's names as the
simulator used them before kickoff for 30 of 32.
This is one check of a rule picked after week 16, not a registered test. It says nothing about forecast accuracy.

## Not changed
These still read the schedule's quarterback: props mix version 1 (frozen), the weekly frozen paper rules
(`scripts/edge_week.py`), and the January 2027 held-out check.

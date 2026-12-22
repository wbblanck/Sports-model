# How the game simulator works: every input, then one game in action (2026-12-09)

Read directly from `src/nflbet/gamesim/` (engine.py, teams.py, league.py, rules.py, fix.py, run.py) on branch claude/project-thread-x3edr9 at commit 598dd0a. This is the setup used for the ten-game comparison and all step C checks.

## 1. What the two teams bring (the only team-specific inputs)

Each team gets **7 numbers as offense and 6 numbers as defense**. Each number says how far that team is from the league average, before the game:

| Number | Offense meaning | Defense meaning (what it does to the opponent) |
|---|---|---|
| sack | how often its dropbacks end in a sack | how often it sacks the opponent |
| scr | how often a non-sack dropback is a QB scramble | same, forced by the defense |
| int | interceptions per pass attempt | interceptions it gets |
| comp | completion rate (on non-intercepted throws) | completion rate it allows |
| ypc | yards per completion | yards per completion it allows |
| ypr | yards per rush (runs and scrambles) | yards per rush it allows |
| proe | pass rate above what the situation predicts (more passing than normal) | not used (set to 0): a defense does not change how often the offense passes |

- The offense number and the opposing defense number are **added together** (in log-odds for rates, in log yards for yard sizes) and applied to that play. Nothing else connects them.
- How they are built (teams.py, constants h=8, k=8, r=0.7 chosen earlier on 2016-21 data): from the team's earlier games in the season only, games weighted by recency (a game 8 games ago counts half), blended with a prior worth 8 games. The prior is last season's final value times 0.7, so it shrinks toward average. Early in a season it is mostly last year's team; by midseason it is this year's.
- They are **not adjusted for opponent strength** (stated as a limitation in the file).
- **Home field:** the home offense's yardage is scaled by exp(+0.045) (about +4.6%) and the away offense's by exp(-0.045). Neutral-site games get none. Applies to completion yards and rush/scramble yards.
- Everything else in the game is **league-wide**, fitted from 2025 plus 2026 weeks 1-12 play-by-play: pass vs run odds, fourth-down choices, penalties, field goals, punts, kickoffs, two-point decisions, time per play, timeouts, onside kicks, and the pools of yard gains.

## 2. What is NOT in the simulation
- No players: no QB, receiver, lineman, injury or depth chart. (Optional layers exist in the code, one for a QB/injury adjustment, one for man/zone coverage, one assigning each play to a named player. All were tested earlier and **none are switched on** in the engine used here; the QB/injury and coverage layers did not beat the simple version in tests.)
- No weather, coach, scheme, tempo, rest, travel, turf or referee.
- No team-specific penalties, kicking, punting, fourth-down aggressiveness or two-point choices: all league average.
- No opponent adjustment in the team numbers; no in-game fatigue or momentum; no halftime adjustments.
- Yard gains do not depend on down or distance, only on field position (and the team scale above).

## 3. One game in action
The engine simulates thousands of games at once as columns of numbers; each column is one game. Every "step" is one snap (or kick). It repeats up to 600 steps until every game is over. For one game:

1. **Start.** Coin toss decides who receives. The kickoff start spot is drawn from a pool of real kickoff starts for that season (and a small chance of a return touchdown). Score 0-0, 3600 seconds left, 3 timeouts each per half.
2. **Before each snap** it sets the situation: down, yards to go, distance to the goal line, score margin, quarter, time left.
3. **Pick the play.**
   - 4th down: a league table of go for it / punt / field goal by field position (9 zones), yards to go (5 zones) and game situation (normal, trailing late by 1-8, trailing late by 9+, leading late). A field goal chosen from more than 60 yards out (a 78-yard kick) is turned into a punt.
   - Last 20 seconds of a half (or Q4 when down by 0-3) and inside the 40: kick the field goal on any down.
   - Leading late: kneel when the clock can be run out given the other team's timeouts. Spike when the clock is running, the offense is not leading, and the league odds say so.
   - Otherwise a snap: first, a penalty chance (league rate; defense or offense, a yardage drawn from real ones; sometimes an automatic first down).
4. **Pass or run.** League odds by down, yards to go (5 zones), score margin (7 zones) and time (normal, last 5 min of Q4, last 2 min of Q2), shifted by field position, then by the offense's proe. Run near the goal line is more likely.
5. **Pass outcome**, in order: sack? scramble? interception? complete? (else incomplete). Base odds by field position, shifted by offense + defense numbers. Interceptions can be returned for a touchdown; a spot is drawn for where the defense takes over.
6. **How many yards.** Each completion, rush or scramble draws a real gain from a pool of actual plays (for each exact yard line inside the 20; beyond the 20, pools by ten-yard zones), then scales it by the team yard numbers and home field. A gain that reaches the goal line is a touchdown. This is what step C changed: pools for plays 21+ yards out are separate by zone.
7. **Fumbles** (lost fumbles by play type, possible fumble-return touchdown) and **safeties** are drawn after. Down and distance update; a fourth-down fail turns it over.
8. **Scores.** Touchdown = 6, then a try: go for two or kick, from a table by score margin and quarter, with league success rates. No try if the touchdown ends overtime. Field goal: make odds by distance. After a score, a kickoff; trailing teams in Q4 may onside kick.
9. **Clock.** Seconds used = league average for that kind of play (clock stopping or running; normal, late-trailing, late-leading, end-of-half), times a random 0.75 to 1.25, times a calibration factor (1.0722) so snaps per game match real. Timeouts are called with league-fitted odds and stop the clock. Two-minute warning and quarter ends are enforced.
10. **Overtime** at 0 seconds if tied: 10 minutes; for 2025 onward both teams get a possession unless a first-possession touchdown rule applies (as coded). Game ends; the home and away scores are the output.

Run 10,000+ times and you get the spread of scores and win odds for that matchup.

## 4. Where it is known to be off (from this thread's checks)
- Scoring about 1.2 points per team too low (43.5 vs 46.0 total in 2025), mostly fewer touchdowns: 4.69 vs 5.13 per game.
- Drives reach the 10-yard line 6-8% less often and end in a field goal more; the loss is spread over every stretch of the field, not one spot (progress check, 2026-12-09).
- A real game is one draw: the simulator's 80% score range per team is about 20 points wide.

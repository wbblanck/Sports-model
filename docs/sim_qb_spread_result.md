# Why the named-player simulators barely tell quarterbacks apart. Result

What was to be measured: docs/sim_qb_spread_declaration.md (committed before the run). Code: scripts/sim_qb_spread.py
(`check`, `run`, `report`, `extra`). Seasons 2024 and 2025 only. 2,000 runs per game. Quarterback-games with a
DraftKings line whose passer the named-player version names (947 for passing yards). Diagnosis only: nothing live
changed.

## Audit, 2026-12-31 (Will asked): what changes
Recomputed with separate code (scripts/sim_qb_spread_audit.py) on the same 947 quarterback-games for every version. The
figures below hold. Three conclusions further down do not, and this section replaces them.

1. **The passer's unread numbers are real but are not the main reason for the lean.** They are about a fifth of it.
   Splitting the gap between how far the line moves and how far the forecast moves (918 games with all three lines):

   | Share of the gap | Older, named | Next, named |
   |---|---|---|
   | Pass attempts | 64% (58 to 70) | 61% (56 to 66) |
   | Completion rate | 20% (15 to 25) | 20% (15 to 25) |
   | Yards per completion | 16% (9 to 22) | 19% (13 to 25) |
   | Closed by giving the passer his own rates | 19% (14 to 24) | 16% (12 to 20) |

2. **The lean by itself is not evidence of a fault.** An honest forecast that knows less than the line moves less than the
   line. With these spreads it would show a correlation of -0.64 (older) and -0.63 (next) between the chance of the over
   and the line. The versions show -0.68 and -0.63. Running high decides which side is called; it does not create the
   correlation, as "two reasons together" below says.
3. **"Miss by less than the team-split versions" comes from one group of games.** By the passer's share of his team's
   throws in his last 8 games (older versions, passing yards):

   | Share | Games | Real | Team split | Miss, team split | Miss, named |
   |---|---|---|---|---|---|
   | 95% or more | 579 | 231.7 | 228.8 | 60.3 | 60.9 |
   | 80% to 95% | 235 | 219.9 | 202.3 | 54.6 | 55.2 |
   | Under 80% | 133 | 204.9 | 127.4 | 95.9 | 65.5 |

   Relief and partial games in his last 8 pull the share down and the team-split forecast with it. This is also most of
   why the older team-split version runs low. It is the fault described in docs/full_games_result.md (rule K6), which was
   not applied to the game-simulator versions. The next team-split version is still 12 yards low in the 95% group (220.0).

Also missing from the first write-up:
- On passing yards over/unders neither named version beat a coin flip in log loss (0.693): older 0.739 (worse by 0.022 to
  0.071), next 0.711 (0.002 better to 0.039 worse).
- The next version's league tables were fitted on 2025 and 2026 weeks 1-12, so its 2025 figures are partly in-sample.
- The players who recorded a stat that week were known to every version.
- In 38 of the 947 games the named passer was not the listed starter, while the starter adjustment was the listed
  starter's.
- The adjustment uses the quarterback's own efficiency rating, so "never read" holds for his completion rate, yards per
  completion and interception rate, not for everything about him.
- The `own` swap left that adjustment on, so a new starter was counted twice. It shows that this swap did not help; it
  does not show that his numbers cannot. docs/qb_rates_preregistration.md (branch claude/project-thread-2vd4jb) tests it
  properly. This audit scored only the versions and swaps already here, no new candidate, to leave that test clean.
- DraftKings' interception chances were screened to 0.35-0.65. Only 6 of 1,017 fall outside, so the 0.053 stands (0.055
  unscreened).

## The cause
In the named-player versions the passer's own numbers are never read. A team's passing yards are the yards of its
receivers. Their catch rates and yards per catch are scaled to average out to the **team's** number
(`gamesim/players.py`, `team_roster`), so they move targets around inside the team and leave the total where it was.
The team number comes from the team's own recent games, whoever threw, pulled toward the league average, plus an
adjustment when the starter differs from who has been throwing.

Known-answer check (2024 week 5, same seed):

| Change | Passing yards, named version |
|---|---|
| Passer's completion rate x1.2 and yards per completion x1.5 | 0.0 |
| Passer's completion rate 0.3 and yards per completion 1 | 0.0 |
| Every receiver's yards per catch x1.5 | 0.0 |
| Every receiver's catch rate +0.10 | -4.8 (the scaling is not exactly linear) |
| Team-split version, passer's yards per completion x1.5 | +115 |

Interceptions work the same way: the passer's own interception rate is never read.

## How big it is (passing yards)
| Version | Average | Spread (SD) | Yards moved per yard of line | Correlation with line | Correlation with real | Average miss |
|---|---|---|---|---|---|---|
| DraftKings line | 224 | 25.8 | 1.00 | 1.00 | 0.33 | 56.3 |
| Older, named | 245 | 19.7 | 0.56 | 0.73 | 0.25 | 60.1 |
| Next, named | 234 | 20.0 | 0.57 | 0.73 | 0.29 | 57.5 |
| Older, team split | 208 | 42.0 | 1.00 | 0.61 | 0.18 | 63.8 |
| Next, team split | 200 | 41.2 | 1.00 | 0.63 | 0.20 | 64.9 |

The real average was 225. (Team-split rows use 978 quarterback-games, a slightly larger set.)

So "barely tell apart" overstates it. The named versions move about half as much as the line, but they order
quarterbacks closer to the line and miss by less than the team-split versions. Real yards moved 0.97 (older) and 1.09
(next) yards per yard of named-version forecast, against 0.33 and 0.36 for team split: by that measure the team-split
versions spread quarterbacks far too much, and the named versions' spread is about right for what they know.

## Why the over/under calls lean
The chance of the over falls with the line (-0.68 older, -0.63 next; this run reproduces the hit-rate test) for two
reasons together: the forecast moves about half as fast as the line, and it sits high.

- Attempts: the older version gave the passer 33.9 a game. Teams really threw 32.5 and these starters 31.5. The next
  version gave 32.3.
- The passer is given every one of the team's throws. The gap between team and starter above is about one attempt.
- Older, named: average chance of the over 0.69 on the lowest third of lines, 0.54 on the highest. Next: 0.62 and 0.48.

## Swaps (one change at a time, passing yards, older / next)
| Swap | Spread (SD) | Yards per line yard | Correlation with real | Average miss |
|---|---|---|---|---|
| As is | 19.7 / 20.0 | 0.56 / 0.57 | 0.25 / 0.29 | 60.1 / 57.5 |
| Passer's own completion rate and yards per completion | 23.4 / 22.6 | 0.66 / 0.64 | 0.25 / 0.28 | 61.7 / 57.7 |
| Team numbers not pulled toward average | 39.6 / 42.2 | 0.93 / 0.90 | 0.17 / 0.18 | 62.7 / 62.8 |
| No starter and injury adjustment | 19.4 / 19.9 | 0.52 / 0.54 | 0.24 / 0.27 | 59.9 / 57.6 |

Reading the passer's own numbers widens the gap between quarterbacks somewhat and did not make the forecasts more
accurate on these seasons. Removing the pull toward average makes them spread as much as the line and miss by more.
Attempts spread stays narrow under the passer swap (SD 1.8 to 2.0 against the line's 2.7): it comes from the game
itself, which this swap does not touch.

## Interceptions
The same omission applies, but the symptom differs: the chance of an interception is not flat.

| Version | SD of chance | Correlation with DraftKings' chance |
|---|---|---|
| DraftKings | 0.053 | 1.00 |
| Older, named | 0.102 | 0.56 |
| Next, named | 0.095 | 0.57 |
| Older, named, passer's own rate instead | 0.081 | 0.37 |
| Next, named, passer's own rate instead | 0.074 | 0.37 |

- Of the 60%+ calls, 298 (older) and 283 (next). Under the passer's own rate 160 and 122 of them stayed on the same
  side. The "own rate" here is the team-split version's, which is pulled very hard toward the league (k = 1600).
- 77 of the 298 and 71 of the 283 were games where the passer had thrown under half of the team's passes over its
  previous 8 games, so the team number behind the call was mostly other quarterbacks'. 137 of each were games where he
  had thrown 90% or more.
- Hit rates were not scored here.

## Where this reaches
These named-player versions are research versions. The Simulator page's run since PR #106 plays teams and a
quarterback and puts names on the plays afterward, so this does not feed its forecasts, props mix v2 or any tracker.
It does feed any record built on the named-player versions' interception calls.

## Noticed, not looked into
The team-split versions run low on quarterback passing: 208 and 200 yards against a real 225, 30.8 and 29.2 attempts
against 31.5, with twice the line's spread in attempts.

## Caveats
2024 and 2025 were both already explored. The slopes, the thirds of lines and the throw shares were added after the
first results were read.

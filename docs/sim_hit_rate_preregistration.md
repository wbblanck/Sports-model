# How often is the simulator right about a player prop? Rules

Written 2026-12-30, before the run. Asked by Will: is the simulator right on some player prop more than 60% of the time?
Research only: no pick list, no tracker, no live change.

## What "right" means
For each prop DraftKings posted, the simulator calls over or under from its simulated box scores. The call is right if the
player's real stat lands on that side. Pushes and players who did not play (void) are left out.

## Simulators (all five that produce player lines)
1. Standalone prop simulator (`nflbet.props.sim`, no game simulation).
2. Older game simulator, team plays split among players (the Props mix's).
3. Older game simulator with a named player on every play.
4. Next version, team plays split among players (Props mix v2's).
5. Next version with a named player on every play (the Simulator page's).

The Props mix itself is not a simulator (it blends in DraftKings' price), so it is not here.

## Props
Receptions, receiving yards, rush attempts, rushing yards, rushing+receiving yards, pass attempts, completions, passing
yards, passing+rushing yards, passing TDs, interceptions, anytime TD. Longest reception, rush and completion are not
covered: no lines are saved for them.

- Over/under props: DraftKings' main line, both prices, no-vig P(over) 0.35-0.65 and hold under 10% (the repo's screen).
- Anytime TD: DraftKings' yes price. The simulator says "scores" if its chance of one or more TDs is over 50%, else "does
  not score". The two calls are reported apart, beside the share of those players who did not score.

## Groups
Simulator x prop x confidence. Confidence is the simulator's own chance for the side it calls: 50%+ (every call), 60%+, 70%+.

## Seasons
- **Look:** 2024 and 2025 (both already explored; 2024 also fitted the player-by-player share setting and the older
  player layer). Lines: Action Network.
- **Check, once:** 2026 weeks 4-13. Lines: the last saved DraftKings quote before kickoff (Action Network week 4, ParlayAPI
  weeks 5-13). No DraftKings lines are saved for weeks 1-3. Passing TDs, interceptions and anytime TD have week 4 only.
- **Weeks 14-18 of 2026 are not read** (held out for the January simulator check). Play-by-play is cut at week 13.

A group goes to the check if it is right more than 60% of the time in 2024 **and** in 2025, with at least 30 calls in each.

## Verdict for each checked group (2026)
- **Held, and more than luck:** above 60%, and the one-sided exact binomial test of "no better than 60%" gives p < 0.05
  after Holm over every group checked.
- **Held, could be luck:** above 60%, test not passed.
- **Did not hold:** 60% or lower.

Also printed for every group: count, right %, DraftKings' favored side on the same props, always-under, and the return at
DraftKings' price (a side can be right over 60% of the time and still lose money at its price).

## Power
Chance of passing the single test (p < 0.05, before Holm) by the number of 2026 calls:

| Calls | Right needed | If truly 62% | 65% | 70% |
|---|---|---|---|---|
| 30 | 23 (76.7%) | 7% | 12% | 28% |
| 50 | 37 (74.0%) | 5% | 12% | 33% |
| 100 | 69 (69.0%) | 9% | 23% | 63% |
| 200 | 132 (66.0%) | 14% | 41% | 90% |
| 400 | 257 (64.3%) | 19% | 64% | 99% |

## What the simulator is given that it would not have before kickoff
These help the simulator, so its real-time record would not be expected to be better than this one:
- the quarterback who actually started;
- in the player-by-player versions, who ended up playing (shares are split among them);
- the final injury report.

A player who played but recorded nothing is still simulated (from his earlier games) and graded 0. Players with fewer than
3 earlier games have no forecast; they are counted and reported.

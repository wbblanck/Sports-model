# Interception paper record: rules (pre-registered 2026-12-30, before its first run)

Will asked for it on 2026-12-30, after [the hit-rate test](sim_hit_rate_results.md). Paper only: no orders, no stakes, not on
the dashboard. Labeled **unvalidated**. It is the fifteenth pick-list exception in CLAUDE.md.

## Why
On Will's question whether any simulator is right about a prop more than 60% of the time, one over/under group passed on both
explored seasons: interception calls at 60% or more from the two simulators that name a player on every play. Right, at
DraftKings:

| Simulator | 2024 | 2025 | 2026 weeks 4-13 |
|---|---|---|---|
| Older game simulator, named players | 64.5% of 152 | 65.5% of 145 | 8 of 14 |
| Next version, named players | 68.4% of 133 | 65.2% of 138 | 6 of 11 |

2024 and 2025 were used to find the group and 2026 has too few calls to say, so this is a hypothesis. This record tests it.

## The call
- **Simulators:** the older game simulator and the next version, each choosing the player inside every play, 10,000 games a
  matchup, seeds as in the hit-rate test (505 + week; 303 + the game's place in the week). The two are recorded and judged
  apart.
- **Players:** each team's starting quarterback. Starters and Out/Doubtful players come from ESPN
  (docs/sim_starters.md); every other active player is on the roster.
- **Line:** DraftKings' line if it posts one, else the line most books post (the lower on a tie). Half lines only.
- **Call:** a side the simulator gives 60% or more at that line. Overs and unders both.

This differs from the test behind it in two ways that cannot be avoided: that test knew who ended up playing, and used
nflverse's listed quarterback.

## The price
Read in the same run as the simulation.

- **Books:** DraftKings, FanDuel, BetMGM, BetRivers, Caesars, Hard Rock and ProphetX through ParlayAPI (ProphetX with its
  commission added, `venues.px_fee`), and Novig from its own books (1,000 contracts, $10 of payout, must fill; its fee added).
  A book with no interception price at a run is absent from it. Bovada, the pick'em apps, Kalshi and Polymarket US are not
  read.
- **Screen:** a sportsbook quote counts only with both sides, a de-vigged P(over) of 0.35-0.65 and a hold under 10%.
- **Names:** the book's name must be the quarterback's full name. No last-name matching.
- **Best price:** the cheapest all-in cost per $1 of payout at the call's line. DraftKings' price and the best price at
  Hard Rock or Novig are kept beside it.

## Which run counts
For each game and simulator, the **last run before kickoff that read a price for the game**. A later run can add, remove or
reprice a call; nothing after kickoff counts. A run is stamped when its prices are in hand.

## Window
From the first run after this reaches `main` (2026 week 17) through week 18 of 2028. A week with no run is lost and is not
filled in. 2027 and 2028 each need a dated note here moving the season and the simulators' inputs before week 1.

## Results and the judgement
Interceptions are nflverse's `passing_interceptions`. A quarterback with no offensive snap is void. Each call is 1 unit at
its best price.

**Judged once, after the 2028 regular season** (`python scripts/int_forward.py judge`). Judged calls are those with a
sportsbook price that were not void. A simulator **passes** only if all of these hold:

1. at least 100 judged calls;
2. return per unit above zero;
3. one-sided p (whole weeks resampled, 10,000 times, seed 7) passes Holm over the two simulators at 0.05.

Anything else is a fail, and "neither passes" is a result. Looks before then are descriptive. Also reported, not judged: overs
and unders apart, each season, the return at DraftKings' price, and the return at Hard Rock or Novig.

### Power
About 145 calls a season per simulator in the hit-rate test (both sides), so about 310 by the judgement. At a break-even of
57.5% and one-sided 0.025 (Holm's first step), treating calls as independent, the chance of passing is:

| True share right | Return per unit | Chance of passing |
|---|---|---|
| 60% | +4% | 16% |
| 62.5% | +9% | 47% |
| 65% | +13% | 80% |

So a small real edge would most likely not pass. A better price than 57.5% lowers the share a call needs.

## Changes
The call, the 60% level, the books, the run that counts and the judgement do not change without a dated amendment here. Each
row saves the commit it was made from. A change to either simulator that moves its interception chances needs an amendment
here, saying how the judgement treats it, before it reaches `main`.

## Files
`data/live/int_forward/`: `chances.csv` (every starting quarterback's chances, each run), `quotes.csv` (every price used),
`novig/` (Novig's books as read), `calls.csv` (worked out from the first two, with results). `data/live/parlay_int/`:
ParlayAPI's answers as they came. `scripts/int_forward.py run` is a step of Refresh all's main stage: one ParlayAPI call a
run, none when fewer than 200 calls are left in the month.

# Interception paper record: rules (pre-registered 2026-12-30, before its first run)

Will asked for it on 2026-12-30, after [the hit-rate test](sim_hit_rate_results.md). Paper only: no orders, no stakes, not on
the dashboard. Labeled **unvalidated**. It is the sixteenth pick-list exception in CLAUDE.md (renumbered 2026-12-31 before the first run: another exception took fifteen).

## Why
On Will's question whether any simulator is right about a prop more than 60% of the time, one over/under group passed on both
explored seasons: interception calls at 60% or more from the two simulators that name a player on every play. Right, at
DraftKings:

| Simulator | 2024 | 2025 | 2026 week 4 |
|---|---|---|---|
| Older game simulator, named players | 64.5% of 152 | 65.5% of 145 | 8 of 14 |
| Next version, named players | 68.4% of 133 | 65.2% of 138 | 6 of 11 |

2024 and 2025 were used to find the group. The pre-set 2026 check's verdict was **did not hold** for both, on 14 and 11 calls,
too few to say much. So this is a hypothesis, and this record tests it. On the 2024-25 calls DraftKings' own favored side was
right about as often: 66.5% against the older simulator's 65.0%, and 66.0% against the next version's 66.8% (the favored side
is counted only where DraftKings had one).

## The call
- **Simulators:** the older game simulator and the next version, each choosing the player inside every play, 10,000 games a
  matchup. Seeds: 505 + week for the older one, as in the hit-rate test; 303 + the game's place in the week for the next
  version (the test used the place in the season). The two are recorded and judged apart. A run simulates only games not yet
  started, so a chance moves a little from run to run and a call close to 60% can come or go.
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
  A book with no interception price at a run is absent from it. ParlayAPI's probe of 2026-12-03 listed this market for
  BetMGM, DraftKings, Hard Rock and ProphetX, not for FanDuel, BetRivers or Caesars, which are asked for anyway. Bovada, the pick'em apps, Kalshi and Polymarket US are not
  read.
- **Screen:** a sportsbook quote counts only with both sides, a de-vigged P(over) of 0.35-0.65 and a hold under 10%.
- **Names:** the book's name must be the quarterback's full name. No last-name matching.
- **Best price:** the cheapest all-in cost per $1 of payout at the call's line. DraftKings' price and the best price at
  Hard Rock or Novig are kept beside it.

## Which run counts
For each game, simulator and quarterback, the **last run before kickoff that read a sportsbook price for him**. A later run
like that can add, remove or reprice his call. A run that read none for him (the download failed, too few free requests were
left, or only Novig answered) changes nothing, so a call needs at least one sportsbook price. A run is stamped when its prices
are in hand. Kickoff is the earliest start time nflverse, the sportsbooks or Novig give, and nothing from a started game is
read or saved.

## Window
From the first run after this reaches `main` (2026 week 17) through week 18 of 2028. A week with no run is lost and is not
filled in. 2027 and 2028 each need a dated note here moving the season and the simulators' inputs before week 1.

## Results and the judgement
Interceptions are nflverse's `passing_interceptions`. A quarterback with no offensive snap is void. Each call is 1 unit at
its best price.

**Judged once, after the 2028 regular season** (`python scripts/int_forward.py judge`). Judged calls are those that were not
void. A simulator **passes** only if all of these hold:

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

(Computed with the normal approximation; simulating the week resampling gives about the same.) So a small real edge would
most likely not pass. A better price than 57.5% lowers the share a call needs.

## Changes
The call, the 60% level, the books, the run that counts and the judgement do not change without a dated amendment here. Each
row saves the commit it was made from. A change to either simulator that moves its interception chances needs an amendment
here, saying how the judgement treats it, before it reaches `main`.

## Amendment 1 (2026-12-31): the same two with the starter's own numbers, recorded beside them
Made after the record's first run (2026-12-31 16:59 UTC, week 17) and before any recorded game had started.

- **Two more versions, `old_own` and `next_own`:** the older game simulator and the next version, with the same games,
  seeds, players, prices, call and counting run. The one difference is the offense shift: for the five passing rates the
  new-starter adjustment is taken out and the listed starter's own numbers are put in, as frozen in
  [qb_rates_results.md](qb_rates_results.md) (`data/backtests/qb_rates_choice.json`, code `gamesim/qb_own.py`).
- **Never judged.** The judgement below stays on `old_named` and `next_named`, with Holm over those two. The new versions
  are reported beside them.
- **Why:** that test passed neither simulator. Interceptions on their own leaned better with the change (more likely to
  help than not: 74 and 56 chances in 100), which was seen after looking, so these calls are the new sample for it.
- **Order:** the two judged versions are simulated, priced and saved first. The new ones run after that and take the same
  run stamp and prices.
- **Start:** the first run after this reaches `main`. If a new version fails in a run, the judged ones are already saved, and
  the new one keeps its call from its last finished run. Compare versions on rows that share a `run_utc`.

## Files
`data/live/int_forward/`: `chances.csv` (every starting quarterback's chances, each run), `quotes.csv` (every price used),
`novig/` (Novig's books as read), `calls.csv` (worked out from the first two, with results). `data/live/parlay_int/`:
ParlayAPI's answers as they came. `scripts/int_forward.py run` is a step of Refresh all's main stage: one ParlayAPI call a
run, none when fewer than 200 calls are left in the month.

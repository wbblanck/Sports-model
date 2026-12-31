# Simulators use the quarterback's own numbers: pre-registration (2026-12-30 ET)

Will approved the plain-language plan on 2026-12-30 ("Approves", 10:19 PM ET). Committed before any data is read for this
question. Research only: no live forecast, tracker, record or dashboard changes. A copy that passes is not adopted without
Will's word, and joins the interception record only after a dated amendment to docs/int_forward_rules.md.

## Question
The two simulators that name a player on every play (older: `players.simulate`; next version: `next_version.simulate`) use the
team's numbers for interceptions, completions, yards per completion, sacks and scrambles, whoever was throwing, plus a
quarterback term in the starter and injury shift (`qb_delta`, not for scrambles). Does using the starter's own numbers help
more than it hurts?

## Known before this test
- docs/int_repeatability_report.md: a passer's own interception rate did not beat the league rate (2024-2025); his
  interception-worthy (IW) rate did better than his interception rate.
- docs/sim_qb_spread_result.md (another branch): giving the named simulators the passer's own completion rate and yards per
  completion did not improve accuracy on 2024-2025.
- 2024, 2025 and 2026 weeks 1-13 have been studied with these simulators. They are a second look, not fresh data.

## The change being tried
Every choice is an addition to the simulator's existing offense shift for that team-game, the same for both simulators, in
log-odds (log scale for yards per completion). Opponent, win total, injuries, pace and punting stay as they are. For a rate
whose choice is not "leave", the `qb_delta` part of that rate's shift is removed.

- **U**, the team number: the older simulator's `teams.factors` value (frozen h, k, r, league), as a rate.
- **R**, the starter's rate: (successes + m x p0) / (tries + m) over all his earlier regular-season plays from 2015 on.
  m is 100, 200, 400, 800, 1600, 3200 or infinite, in that rate's tries. p0 is the simulator's league rate, or, for a passer
  with fewer than 100 earlier throws, the pooled 2018-2021 rate of passers in that position.
- **C**, the passers inside U: the average of R over the passers whose throws are in U, each weighted as in U (recency within
  the season; last season's passers in the carried-over part, k x r tries in all, in proportion to last season's weights). A
  starter with all of them has C = R.

| Choice | Added |
|---|---|
| Leave as is | nothing |
| His own | R - U |
| Mix, w = 0.25, 0.5, 0.75 | w x (R - U) |
| Corrected for who threw | R - C |
| IW (interceptions only) | own, mix and corrected forms with R = league int rate x ((his IW + 1600 x lamw) / (throws + 1600)) / lamw; FTN charting from 2022, lamw pooled over earlier weeks, league rate until 5,000 earlier throws |

Tries: interceptions per pass attempt; completions per attempt not intercepted; yards per completion per completion; sacks per
dropback; scrambles per dropback without a sack.

## Choosing (2022-2023 only, no simulator)
Each rate is chosen on its own: the lowest mean error over the listed starter's plays in 2022-2023 (log loss; squared yards
error per completion), where the play's prediction is league rate + team offense factor (with the choice) + defense factor +
injury shift. Ties go to "leave as is", then to the stronger pull. Every choice tried is saved with its error. The winners are
then frozen.

## Two controls
- **Pulled team number:** (U x T + m x league) / (T + m), T = the tries behind U, m chosen per rate the same way (0 and the grid
  above); `qb_delta` stays. m = 0 is today's version.
- **League for every quarterback:** U replaced by the league rate and `qb_delta` removed, on the five rates.

## Runs
2024, 2025 and 2026 weeks 1-13, 10,000 games a matchup, four versions (today, fixed, pulled, league) on each of the two
simulators, with the same seeds across versions (older 505 + week, next 303 + the game's place in the season). Every version
is told the schedule's listed starter is the passer. Rosters are otherwise as in docs/sim_hit_rate_preregistration.md (who
played is known). Weeks 14-18 of 2026 are not loaded.

## Scoring
- **Scored quarterback:** the listed starter, on his own box score; an early exit counts. A team-game is dropped if he threw no
  pass or has no roster row (fewer than 3 earlier games); drops are counted by reason.
- **Judged (mean over quarterback games):** log loss of the chance of 1+ interception; CRPS of passing yards; CRPS of
  completions.
- **Pass rule, each simulator on its own:** the fixed version's error is lower than today's, than the pulled control's and than
  the league control's, on all three. The best estimate decides ("more likely to help than hurt"). If the three split, Will
  decides.
- **Shown for each:** difference, chance it helps (share of 10,000 resamples of whole weeks with a lower error), 95% range,
  number of games; then Holm at 0.05 over the six fixed-against-today comparisons (one-sided p = 1 - chance it helps). The same
  resampled by quarterback.
- **Reported, not judged:** CRPS of pass attempts, passing touchdowns, quarterback rushing yards, passing plus rushing yards,
  and, over players in the roster, receptions and receiving yards. If any leans worse, Will sees it before anything is added.
  60%+ interception calls against DraftKings' lines in 2024 and 2025 (share right and return).
- **Game forecasts:** a fixed version is used for them only if its mean margin miss and total miss are no larger than today's.

## Order
1. Code, with checks on made-up data: hand cases for R, C, log loss and CRPS; a sole passer has C = R; a change to one
   passer's rate moves the fixed version's shift and not today's.
2. Choose on 2022-2023.
3. Run the simulators (forecasts only).
4. **Power, before any 2024-2026 outcome is scored:** draw made-up outcomes from the fixed version's forecasts, from 3:1 and 1:1
   mixes with the pulled control, and from the control; report how often the pass rule would be met, and how often Holm.
   Committed as a dated addendum.
5. Score once. A fresh reviewer checks the verdict.

## Use
A pass means these forecasts were more accurate on seasons already studied. The proof is 2027, saved before kickoff. It is not
a betting rule and adds no pick list.

## Addendum 1 (2026-12-31 UTC): the choice, the drops and power, before any 2024-2026 outcome was scored

**Chosen on 2022-2023** (data/backtests/qb_rates_choice.json, 1,082 team-games, every choice tried):

| Rate | Choice | Pulled control's m |
|---|---|---|
| Interceptions | his interception-worthy rate in place of the team number | 3200 |
| Completions | half his, half the team's (pull 800) | 200 |
| Yards per completion | half his, half the team's (pull 100) | 100 |
| Sacks | his own rate (pull 400) | 0 |
| Scrambles | corrected for who threw (pull 100) | 0 |

**Games:** 1,329 of 1,474 quarterback games can be scored. Dropped: 52 where the listed starter threw no pass, 51 with a starter
who has fewer than 3 earlier games (43 of them leave the team with no quarterback to simulate), 42 opponents of those 43.
nflverse's schedule names the wrong starter in some past games (2024: in 49 team-games the listed quarterback did not throw the
most passes); the rule above drops those where he threw none.

**Power** (data/backtests/qb_rates_power.json; 2,000 made-up sets of outcomes drawn from the forecasts). Chance each prop type
passes (lower than today and both controls), older / next version:

| If the truth is | Interceptions | Passing yards | Completions | All three |
|---|---|---|---|---|
| The fixed copy | 85% / 84% | 99% / 98% | 99% / 99% | 83% / 82% |
| Three parts fixed, one part pulled control | 68% / 69% | 86% / 85% | 87% / 86% | 53% / 53% |
| Half and half | 49% / 48% | 48% / 50% | 49% / 47% | 15% / 16% |
| The pulled control | 13% / 13% | 1% / 1% | 1% / 1% | 0% / 0% |

Chance fixed against today also clears the first Holm step (0.05/6), older version: interceptions 42%, yards 48%, completions
54% when the fixed copy is the truth; 43%, 15%, 15% for three to one.

Each made-up game is drawn on its own, so shared week effects are missing and these figures are on the generous side.

## Amendment 1 (2026-12-31 UTC): a code bug; the rules above are unchanged
A fresh reviewer found that `qb_rates.compose` cleared last season's carry-over before working out each season's end values, so
U was not the simulator's own team number (up to 0.23 in log-odds) and C, R - U and both controls were off with it. The unit
test used only two seasons and could not see it. It now uses four, fails on the old code, and the run itself checks U against
`teams.factors` for every team-game.

The first run had been scored (data/backtests/qb_rates_results_void_first_run.json; void). So the rerun of the choice, the runs,
the power figures and the score is a **second scoring**, by code that now does what the rules say. Nothing in the rules,
the choice list, the grid, the pass rule or the seasons changes. Drop reasons are also now counted as the rules describe them.

## Addendum 2 (2026-12-31 UTC): after the fix, before the second scoring
Addendum 1's choice table and power figures came from the faulty code. These replace them.

**Chosen on 2022-2023:** interceptions, his interception-worthy rate (pulled m 3200); completions, half his and half the team's
(pull 400; pulled m 200); yards per completion, half and half (pull 100; pulled m 100); sacks, three quarters his (pull 200;
pulled m 0); scrambles, corrected for who threw (pull 100; pulled m 0).

**Games:** 1,329 scored of 1,474; 52 listed starters threw no pass, 51 starters have too little history, 42 opponents of 43 of
those have no game to simulate.

**Power**, chance each prop type passes, older / next version:

| If the truth is | Interceptions | Passing yards | Completions | All three |
|---|---|---|---|---|
| The fixed copy | 84% / 84% | 98% / 97% | 99% / 98% | 82% / 80% |
| Three parts fixed, one part pulled control | 69% / 68% | 84% / 81% | 86% / 86% | 52% / 49% |
| Half and half | 47% / 48% | 47% / 48% | 49% / 48% | 14% / 14% |
| The pulled control | 13% / 12% | 1% / 2% | 2% / 1% | 0% / 0% |

Chance fixed against today also clears the first Holm step (0.05/6), older / next: when the fixed copy is the truth,
interceptions 45% / 46%, yards 44% / 39%, completions 50% / 45%; three to one, 45% / 43%, 13% / 12%, 15% / 14%.

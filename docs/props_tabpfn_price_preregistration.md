# TabPFN against the price: pre-registration (2026-12-04, revised the same day)

Requested by Will (2026-12-04, project thread "Test TabPFN for player props"): after the exploration in
`docs/props_ridge_tabpfn_explore.md` he asked whether better accuracy on props could be used by taking only the bets
with positive EV or a better price, said the idea is like the outlier picks (`docs/outliers_live_rules.md`), and then
said "Go" to a revision that puts the market test first. First version: commit `09e5d8c`. This revision is made before
any T-props-1 forecast exists for 2024-2025 or 2026, and before any price is joined to one. Nothing here is run until the
confirm run in `docs/props_ridge_tabpfn_preregistration.md` has been approved by Will and passed.

## Gate and order
1. **Confirm run** (outcome accuracy, 2024-2025, once, Will approves it). Only the markets that pass continue; the
   candidates are pass_att, pass_yds, rush_att and rush_yds. Receptions is out: T-props-1 was worse than the baseline
   there and its ranges are too narrow. It re-enters only through a dated amendment that fixes the calibration on
   2022-2023 first and is committed before the confirm run.
2. **Information test (the main gate, test I).** Is T-props-1's P(over) at the posted line more accurate than the
   market's own no-vig P(over)? Accuracy against simple baselines is not evidence of an edge: the price already holds
   most of what a model can know.
3. **Anchored test (test A).** A model that is allowed to see the price, because a raw model is judged against a
   price that already contains most of what it knows.
4. **Selection tests (T1, O1, TO).** Judged only if test I or test A passes. Choosing the sides a model rates EV+
   picks the props where it and the market disagree most, which is also where its mistakes concentrate; if the model has
   no information beyond the price there is nothing to select.

## Definitions (shared)
- **Line and side.** Half-point lines only. P_T(over) = P(Y > L) = 1 - F(floor(L)) from T-props-1's predictive CDF;
  P_T(under) = 1 - P_T(over). Raw, with no recalibration, shrinkage or blend, except in test A.
- **Cost** of a side at a book: all-in cost per $1 of payout (decimal odds inverted; for exchanges, with the fee and
  spread as the venue code records them). **Best price:** lowest cost among eligible books at that line (ties: the
  alphabetically first). **Next best:** the second-lowest. **Gap** = next-best cost / best cost - 1.
- **Market P(over):** the median over screened books of the multiplicatively de-vigged P(over). DraftKings' no-vig P(over)
  is the second comparator. **Market fair of a side for EV:** the leave-one-out median of the other books
  (`props.market_ev.fair_loo`, docs/market_ev_preregistration.md Part A), two or more other books required.
  Pinnacle is not used: no 2024-2025 Pinnacle price exists and the free feed ended on 2026-11-20.
- **Model EV** = P_T(side) / best cost - 1. **Market EV** = market fair / best cost - 1.
- **Screens** (CLAUDE.md): each book's two-sided quote has de-vigged P(over) 0.35-0.65 and hold under 10%;
  Action Network consensus (book 15) and open (book 30) are not books; `props.load_lines` refuses a file with two
  two-sided lines for one book and prop.
- **Result** per bet: win pays 1 / cost - 1, loss -1; pushes and voids dropped; a player who played without a stat row is
  graded 0 and one with no snaps is void (`props.core`).
- **Prospective** means: the game kicks off after the commit that freezes T-props-1 (and, for test A, the stacking
  weights) for this test, and the forecast and prices are saved before kickoff.

## Price data, by role
| Data | Seasons | Timestamps | Role |
|---|---|---|---|
| Action Network lines (`data/props/an_props_2024.csv`, `an_props_2025.csv`) | 2024-2025 | none | descriptive, and the only data on which test A's weights are fitted. These prices were explored before (CLAUDE.md season roles; docs/market_ev_report.md used 2025) |
| ParlayAPI snapshots, last one before kickoff (`data/live/parlay/`, DraftKings, FanDuel and the other books saved) | 2026 weeks 5-13 | yes | descriptive (Phase 1b): the prices were read by live trackers, never against a T-props-1 forecast |
| Same source, saved before kickoff | 2026 weeks after the freeze, 2027 | yes | **the verdict** (prospective) |

Prices for 2022-2023 exist nowhere in this repository's snapshot, so no earlier season is available. If a 2022-2023
price source is found it is a dated amendment, committed before it is read.

## Test I: information (the verdict)
- **Sample:** the markets that passed the confirm run; DraftKings props from the last ParlayAPI snapshot before kickoff,
  full game, half-point lines, the screens above, player matched and graded as in docs/engine_preregistration.md
  (Test M amendment of 2026-11-17). A prop with no T-props-1 forecast is dropped and counted.
- **Statistic:** per prop, log loss of T-props-1's P(over) (clipped to 0.001-0.999) minus log loss of DraftKings' no-vig
  P(over); mean over props pooled across the passed markets; week-clustered bootstrap, 10,000 resamples, seed 7,
  two-sided level 0.05 / 2 (tests I and A). Per market reported, not tested. The market median is a second comparator
  reported beside DraftKings.
- **Pass:** the interval lies entirely below 0 on at least 2,000 props over at least 8 prospective weeks. Fewer is
  "inconclusive". It is judged once, at the first week's end at which both conditions hold; weekly looks report counts
  only. This follows the Test M conventions.
- **Expected:** the existing simulator lost this test on 2025 (log loss 0.7266 against DraftKings' 0.6899,
  docs/gamesim_props_dist.md). T-props-1 starts from the assumption that it loses it.

## Test A: anchored model
- **Model:** logit P_A(over) = a + b * logit(market P(over)) + c * logit(P_T(over)). One set of three numbers fitted by
  logistic regression on all passed markets pooled, on the Action Network 2024-2025 props with T-props-1 forecasts (this
  is the only fit; the weights are then frozen, hashed and committed before any prospective forecast). Fitted on
  2024 and scored on 2025 first, descriptively, to show whether c is distinguishable from 0; the final weights use both
  seasons. The engines' ban on prices as inputs is untouched: this layer sits outside `engine/`.
- **Statistic, sample and pass:** as test I, with P_A(over) in place of P_T(over), on the same props. It is one of two
  tests at level 0.05 / 2.
- **What it answers:** whether T-props-1 adds anything to the price. If test I fails and test A passes, the model is a
  correction to the market, not a replacement for it.

## Selection tests (only after I or A passes)
Rules, frozen now (1 unit at the best price; at most one bet per prop, the side with the larger model EV, using P_T for T1
and TO and, if test A passed and test I did not, P_A in their place; thresholds are the outliers tracker's and are not
tuned):

| Rule | Bet when |
|---|---|
| T1 | model EV >= 3% |
| O1 | gap >= 5% and market EV >= 3% (an outlier side; the outliers rule with the market fair in place of Pinnacle) |
| TO | O1 holds and model EV >= 3% on the same side (an outlier price the model also likes: Will's idea) |

**Pass (Holm over 3 rules, family one-sided alpha 0.025):** 30+ graded bets in 5+ weeks, and the week-clustered bootstrap
p-value (share of 10,000 resampled ROIs <= 0, seed 7) below 0.00833 for the smallest p, 0.0125 for the next, 0.025 for
the largest. Reported, not tested: TO against O1 on the same props; closing-line value wherever a close exists. "Nothing
passes" is a valid result.

**Power (stated before any data; normal approximation, unit-return standard deviation 0.95, one-sided alpha 0.00833,
80% power).** About 10,498 bets are needed to detect a true ROI of +3%, 3,779 for +5%, 945 for +10%, 236 for +20%. A
rule that selects a few hundred bets in a season can detect only a very large edge, so a non-significant result is
reported as "underpowered at +X%", not "no edge". This is why the information test, not ROI, is the main gate.

## Descriptive phases (no verdicts, no threshold may change because of them)
- **Phase 1a, Action Network 2024-2025** and **Phase 1b, ParlayAPI 2026 weeks 5-13**, with the forecasts the confirm run
  and the 2026 forecaster (docs/engine_preregistration.md Test M amendment, inputs known before kickoff) produce:
  - test I's statistic per market;
  - EV buckets: both sides of every prop bucketed by model EV (< 0, 0-3%, 3-6%, 6%+): bets, win rate, mean implied win
    rate, ROI at the best price, and the slope of ROI on bucket with its week-clustered interval; a monotone rise would
    support selection, a flat or falling line is the pattern of disagreement that is only noise;
  - the outlier cross-tab: outlier sides split by model EV >= 3%, 0-3% and < 0;
  - calibration of P_T(over) in deciles against the observed over rate, per market.
- Power at the observed number of bets, for each.

## Validation before any real run
In `tests/`, committed first: hand cases for the line-to-probability conversion, EV, gap, tie-break and one-bet-per-prop
rules, and the stacking fit (recovers planted weights); a synthetic book where the model is the true distribution (the
EV+ rule earns a positive ROI, the buckets rise, test I passes) and one where the model is noise around the market (the
buckets do not rise, test I fails, c is near 0).

## What a result changes
Nothing live. CLAUDE.md allows a pick list only for the exceptions it names, so any live record of T1, O1 or TO sides
needs a new exception from Will and its own frozen rules file. A pass is grounds to ask for one; a fail ends the line.

## Not allowed
Changing a threshold, rule, market, weight or statistic after reading a Phase 1 or prospective result; recalibrating or
blending for tests I, T1, O1 or TO; using any price as an input to T-props-1 itself; reading 2026 Test M data (frozen for
the engines) for these tests beyond the prices the trackers already saved; any cron schedule or polling job.

## Amendment (2026-12-04, committed before any week-14 forecast exists): how the prospective forecasts are saved
No rule, threshold, market, statistic or sample above changes. This only fixes the procedure.
- **Forecaster.** `scripts/props_ml_forecast.py YEAR WEEK` makes T-props-1's forecasts for pass_att and rush_att from the same
  information as the engines' Test M forecasts (nflverse rows before the target week, the projected active list, the latest ESPN
  injury snapshot in `data/live/injuries` stamped before kickoff and at most 72 hours earlier, the depth chart). It reads no price.
  It refuses if the frozen record (`data/backtests/props_tabpfn_T-props-1_frozen.json`) no longer matches.
- **Saved once, before kickoff.** Per game, the predictive CDF (P(Y <= k) for every integer k) and quantiles go to
  `data/live/tabpfn_forecasts/YEAR_wWW/forecasts.parquet`, with `manifest.json` listing each game's injury snapshot and the UTC
  time it was saved. A run adds only games that have not been saved and have not kicked off; a saved game is never rewritten.
  A game with no injury snapshot in its 72-hour window gets no forecast and is not in the sample (counted as dropped).
- **Prospective means** the game kicks off after the commit that holds its forecast, and a price for it was saved before
  kickoff. The first sample week is 2026 week 14 (first kickoff Thursday 2026-12-10). Weeks 11-13 and earlier 2026 weeks are not
  prospective for this test: their forecasts, if made, are Phase 1b descriptive only.
- **Where it runs.** In the sandbox that made the freeze (tabpfn 10.3.0, torch 2.15.0, the same weights file), so the numbers match
  the frozen record. There is no schedule: a person or a session triggers each run, and a game that kicks off before its forecast
  is saved is dropped, not back-filled. Prices come from the existing manual tracker runs (ParlayAPI snapshots); a prop with a
  forecast but no price saved before kickoff is dropped and counted, as in test I.
- **Test A** still needs its stacking weights fitted on the Action Network 2024-2025 props, hashed and committed first. It is
  judged only on games that kick off after that commit.
- **Display.** The dashboard's TabPFN tab shows forecast ranges only, with no line, price, side or edge (Will, 2026-12-04:
  "Forecasts only, no picks"). A live record of sides would need its own CLAUDE.md exception.

## Amendment (2026-12-04, second, committed before any week-13 forecast exists): week 13 games count
Will (2026-12-04, after the merge of the freeze): "I want this week included." The definition of prospective above is unchanged:
a game counts if it kicks off after the commit that holds its forecast and a price was saved before kickoff. The earlier
amendment said week 14 is the first sample week; that is replaced by this: **2026 week 13 games that have not kicked off when
their forecast is committed are in the sample.** Games that had already kicked off (Thursday's) are not. No rule, threshold,
market or statistic changes. This commit precedes the week-13 forecasts, which use the injury snapshot of 2026-12-03 23:00 UTC
(the latest saved); injury news after it is not in them, as for the engines' Test M. Sunday and Monday games get that snapshot
unless a later one is committed before the forecast is saved. The "8 or more prospective weeks" condition cannot be met
within 2026 (weeks 13-18 are six); the verdict is judged when it is, in 2027, and weekly looks report counts only.

## Amendment (2026-12-23, before any week-16 forecast of this sample is saved): forecasts made on GitHub
This replaces "Where it runs" above. From week 16 the Refresh all workflow makes the forecasts on GitHub (tabpfn 10.3.0, torch
2.15.0, the same weights file, the same frozen record check; a run that fails the check saves nothing), for games kicking off
within 6 hours, started by the cron-job.org timers of docs/scheduler.md or by hand. The numbers differ a little from the ones
made in the sandbox of the freeze: on 2026-12-22 (2026 week 16, HOU at PHI, 8 rows) the largest gap was 0.023 in a cumulative
probability and 0.48 passing attempts in a mean. Weeks 14-15 were made in a session and weeks 16-18 on GitHub; the manifest
records `made_on` per run. Some week-16 DraftKings lines were already saved by the trackers when this was written; test dry
runs of week-16 forecasts (saved nowhere in the sample) were not compared with any price. The sample, the tests, the models and
the pass rules are unchanged.

## Amendment (2026-12-27 UTC, after the four games it names): backups made in a session
No timer run of Refresh all started after 2026-12-22 and no run saved a forecast on main before HOU at PHI (2026-12-24), GB at
CHI, BUF at DEN or LA at SEA (2026-12-25). Their forecasts were made in a Claude session and committed before kickoff as backups
(data/live/tabpfn_backup/), under a rule written before the games: use the backup only where main holds no forecast saved before
kickoff. Every game main lacked was added. They are recorded with `made_on: session` and `from_backup: true`, which departs from
"weeks 16-18 on GitHub" above. The forecaster reads no price, and these forecasts were not compared with any. The sample, the
tests, the models and the pass rules are unchanged.

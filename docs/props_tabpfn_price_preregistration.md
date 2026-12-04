# TabPFN against the price: pre-registration (2026-12-04)

Requested by Will (2026-12-04, project thread "Test ridge v3 and TabPFN for player props"): after the exploration in
`docs/props_ridge_tabpfn_explore.md` he asked whether better accuracy on props could be used by taking only the bets
with positive EV or a better price, and said the idea is like the outlier picks (`docs/outliers_live_rules.md`). He asked
for the price test to be pre-registered. This file is committed before any T-props-1 forecast exists for 2024-2025,
before any price is joined to one, and before the confirm run in `docs/props_ridge_tabpfn_preregistration.md` has been
made. Nothing here is run until that confirm run has been approved by Will and passed.

## Gate
The price test applies only to the markets in which T-props-1 passes the confirm run on 2024-2025 (outcome accuracy,
once, as that file says). If none passes, this test is not run. A market that fails the confirm run is dropped from every
part below.

## What is tested and what is not
Accuracy against baselines is not a test against the market. The market's price already uses most of what a model can
know, and a model that is more accurate than a simple baseline can still be worse than DraftKings' no-vig price. Taking
only positive-EV sides picks the props where the model and the market disagree most, which is also where the model's
mistakes concentrate. So two things are tested, in this order:
1. **Information:** is T-props-1's P(over) at the posted line more accurate than the market's own no-vig P(over)?
2. **Selection:** do the sides it rates EV+, or that are price outliers, earn more than the market's own price implies?

## Definitions (shared by both phases)
- **Line and side.** Half-point lines only. P_T(over) = P(Y > L) = 1 - F(floor(L)) from T-props-1's predictive CDF; P_T(under)
  = 1 - P_T(over). Raw, with no recalibration, shrinkage or blend.
- **Cost** of a side at a book: the all-in cost per $1 of payout (decimal odds inverted; for exchanges the cost includes
  fee and spread as the venue code records it).
- **Best price** of a side: the lowest cost among eligible books at that line (ties: alphabetically first). **Next
  best:** the second-lowest cost.
- **Market fair** of a side: the leave-one-out median of the other books' multiplicatively de-vigged probabilities
  (`props.market_ev.fair_loo`, docs/market_ev_preregistration.md Part A), two or more other books required. Pinnacle is
  not used: no Pinnacle price exists for 2024-2025 and the free Pinnacle feed ended on 2026-11-20.
- **Model EV** = P_T(side) / best cost - 1. **Market EV** = market fair / best cost - 1.
- **Gap** = next-best cost / best cost - 1 (the payout-ratio gap used by the outliers tracker).
- **Screens** (CLAUDE.md): each book's two-sided quote must have de-vigged P(over) between 0.35 and 0.65 and hold under
  10%; Action Network consensus (book 15) and open (book 30) are not books; a file with two two-sided lines for one book
  and prop is refused (`props.load_lines`).
- **Result** per bet: win pays 1 / cost - 1, loss -1; pushes and voids dropped; a player who played without a stat row
  is graded 0, no snaps is void (`props.core`).

## Phase 1: descriptive, 2024-2025 (hypothesis only)
Rows: Action Network prop lines of 2024 and 2025 (`data/props/an_props_2024.csv`, `an_props_2025.csv`), the six
markets, props with three or more screened books at one line, joined to the T-props-1 forecasts made for the confirm run
(the same frozen version; no new forecast is made for this phase). These seasons' prices have been explored before
(CLAUDE.md season roles; docs/market_ev_report.md used 2025 for the market-EV rules), and Action Network lines carry no
timestamps, so a best price may not have been live beside the others. Nothing in this phase is a verdict, and no
threshold below may be changed because of it. Reported:
- **P1 information.** Mean paired log loss, T-props-1 P(over) minus the market's no-vig P(over), per market and pooled.
  The market P(over) is the median over all screened books' multiplicatively de-vigged P(over); DraftKings' no-vig
  P(over) is reported beside it as a second comparator. Week-clustered bootstrap, 10,000 resamples, seed 7.
- **P2 EV buckets.** Both sides of every prop, bucketed by model EV (< 0, 0-3%, 3-6%, 6%+): bets, win rate, mean implied
  win rate at the price, ROI at the best price. Reported with the slope of ROI on bucket and its week-clustered interval.
  A monotone rise is the pattern that would support selection; a flat or falling line is the pattern of a model whose
  disagreements are noise.
- **P3 outlier cross-tab.** Sides with gap >= 5% and market EV >= 3% ("outlier sides", the outliers tracker's rule with the
  market fair in place of Pinnacle), split by whether model EV >= 3% on the same side, model EV between 0 and 3%, or
  model EV < 0: bets, win rate, ROI at the best price.
- **P4 calibration.** T-props-1 P(over) in deciles against the observed over rate, per market.
- Power for each of the above, stated as the smallest ROI detectable at the observed number of bets.

## Phase 2: prospective test (the verdict)
**Rules, frozen now** (1 unit per bet at the best price, at most one bet per prop: the side with the larger model EV):

| Rule | Bet when |
|---|---|
| T1 | model EV >= 3% |
| O1 | gap >= 5% and market EV >= 3% (outlier side) |
| TO | O1 holds and model EV >= 3% on the same side |

Thresholds (3%, 5%) are the outliers tracker's, set before this file and not tuned. TO is the idea Will described: an
outlier price that the model also likes.

**Window and forecasts.** The 2027 regular season, unless Will starts an earlier window by a dated amendment committed
before its first forecast. Forecasts come from the frozen T-props-1 (parameters, context rows and package and weights
hashes recorded at the confirm run), made before kickoff from data dated before kickoff, and saved with the prices they
are compared with. Prices are read in one run (exchanges, DraftKings, FanDuel; the sources the props-mix and outliers
trackers use), so the best price and the fair come from the same moment. A dated amendment, committed before the window
opens, fixes the price sources that exist then and the run times; it may not change the rules, thresholds, statistic or
pass criteria. A prop with no forecast, or whose price run is more than 60 minutes before kickoff, is not counted and the
count is reported.

**Statistic and pass criteria (Holm over 3 rules, family one-sided alpha 0.025).** A rule passes with all of:
- at least 30 graded bets in at least 5 weeks;
- a week-clustered bootstrap p-value (share of 10,000 resampled ROIs <= 0, seed 7) below its Holm threshold: 0.00833 for
  the smallest p, 0.0125 for the next, 0.025 for the largest.
"Nothing passes" is a valid result. Closing-line value is reported beside ROI wherever a close exists and does not decide
the verdict.

**Reported, not tested:** TO against O1 on the same props (does model agreement add to an outlier price?); T1 and TO by
market; the information test P1 on the prospective props.

**Power (stated before any data; normal approximation, unit-return standard deviation 0.95, one-sided alpha 0.00833 at the
first Holm step, 80% power).** About 10,498 bets are needed to detect a true ROI of +3%, 3,779 for +5%, 945 for +10% and
236 for +20%. A rule that selects a few hundred bets in a season can only detect a very large edge. If the rules select
fewer bets than that, the report says "underpowered at +X%" rather than "no edge".

## Validation before any real run
On known answers, in `tests/` and committed first: hand cases for the line-to-probability conversion, EV, gap, tie-break and
one-bet-per-prop rules; a synthetic book where the model is the true distribution (the EV+ rule must earn a positive ROI
and the buckets must rise) and one where the model is noise around the market (the buckets must not rise).

## What a result changes
Nothing live. CLAUDE.md allows a pick list only for the exceptions it names, so any live record of T1, O1 or TO sides
needs a new exception from Will and its own frozen rules file. A pass would be grounds to ask for one; a fail ends the
line.

## Not allowed
Changing a threshold, rule, market or statistic after reading a Phase 1 or Phase 2 result; recalibrating or blending the
model for this test; using Pinnacle or any price as a model input; reading 2026 Test M data (frozen) for this test; any
cron schedule or polling job.

# T-props-2 and B-1.2 against DraftKings' lines, all six prop types: pre-registration (2026-12-10)

Requested by Will (2026-12-10, after the T-props-2 confirm: "Can we test versus actual prop lines?", then "No all props should be tested").
Written and committed **before any T-props-2 or B-1.2 probability is compared with any price**. Extends
`docs/props_tabpfn_price_preregistration.md` (test I only) to the two list-share models, over all six markets. Where they differ,
this file rules for T-props-2 and B-1.2. It reads no price as an input to either model, makes no pick list and changes nothing live.

## Question
At DraftKings' posted line, is a model's P(over) closer to what happened than DraftKings' own de-vigged P(over)? Beating a simple
average (the accuracy tests) is easier than beating a price that already holds most of what a model can know.

## Models (both frozen, neither refit or tuned here)
- **T-props-2**: `data/backtests/props_tabpfn_T-props-2_context.npz` (all six markets) with `propsml.arms.FrozenT`; features
  `design.matrix(route_share=False, use_list_share=True)` on the B-1.2 feature table. Only pass_att passed its accuracy gate; the other
  five are tested here because Will asked for all props, and are labelled "not accuracy-confirmed".
- **B-1.2**: `data/backtests/engine_B-1.2_params.pkl.gz` (hash-checked), 4,000 runs per row, seed 7. P(over L) = share of runs above L.
- P(over L) for a half-point line L is P(Y > L) = 1 - F(floor L) (TabPFN: from its predictive CDF on the integer grid). Raw: no
  recalibration, shrinkage or blend. Clipped to [0.001, 0.999] for log loss.

## Price data and screens (CLAUDE.md data traps apply)
- **DraftKings only**, full-game, half-point lines, each two-sided quote with de-vigged P(over) in 0.35-0.65 and hold under 10%.
  De-vig is multiplicative: P = i_over / (i_over + i_under). Whole-number lines are dropped and counted.
- **A prop is scored only if the player is on the model's sample** (eligible, played, listed, week >= 2, as in the accuracy test); a prop
  with no forecast is dropped and counted by reason; a player who did not play is void (as books grade), who played without a stat row is 0.
- Markets: pass_att, pass_yds, rush_att, rush_yds, rec, rec_yds. Other prop types (touchdowns, interceptions, combos) have no frozen
  model here and are not tested; they would need one first.

## Phases
| Phase | Data | Timestamps | Role |
|---|---|---|---|
| 1a | Action Network DK NJ lines, `data/props/an_props_2024.csv`, `..._2025.csv`, weeks 2-18 | none (may not be pregame-synchronous) | descriptive only |
| 1b | ParlayAPI DraftKings snapshots, 2026 weeks 5-13: the last snapshot stamped before kickoff and at most 72 h earlier (`scripts/engine_test_m.dk_props` rules) | yes | descriptive only; forecasts rebuilt from nflverse with the injury-report stand-in for the list |
| P | the same source for games that kick off after the commit that adds the forecaster; model probabilities and the price snapshot both saved before kickoff | yes | **the verdict** |

Phases 1a and 1b give no verdict and no threshold may change because of them. Weeks 11-13 of 2026 were already scored for B-1.2 against
DraftKings in `docs/engine/b12_vs_b11_2026.md` (descriptive; all markets pooled 0.7277 vs 0.6897; pass_att 0.783 vs 0.697): disclosed here.
Test M (engines A-1.0 and B-1.1, frozen) is not touched: no forecast of theirs is used or changed.

## Statistic
Per prop, log loss of the model's P(over) minus log loss of DraftKings' no-vig P(over); week-clustered bootstrap (season-week
clusters), 10,000 resamples, seed 7, two-sided. Reported for each model: pooled over the six markets (the headline), per market
(with Holm over six within a model at 0.05, labelled secondary), and T-props-2 minus B-1.2 on the same props. Also reported: log loss
of the market itself, the number of props and weeks, the standard error and the smallest difference detectable at 80% power; a
non-significant result with a detectable difference larger than the gap is reported as underpowered, not as "no edge".

## Verdict (phase P only)
For each model separately, the pooled interval at level **0.05 / 2** (two models) lies entirely below 0 on at least **2,000 props over
at least 8 prospective weeks**. Fewer is "inconclusive". Judged once, at the first week's end where both hold; weekly looks report
counts only. Only five weeks (14-18) remain in 2026, so the verdict cannot be reached this season: it is judged in 2027 on the
frozen models, as the T-props-1 plan already provides. "Neither beats the market" is the expected result (the simulator lost this
test on 2025, 0.7266 against 0.6899; B-1.2 and DK on weeks 11-13 are above).

## Descriptive extras (phases 1a and 1b only, no verdict, no threshold)
- **Calibration:** P(over) in five equal-count bins against the observed over rate, per model.
- **Disagreement buckets:** both sides of every prop bucketed by model EV (< 0, 0-3%, 3-6%, 6%+) at DraftKings' price: bets, win rate,
  mean implied win rate, ROI at 1 unit, and the slope of ROI on bucket with its week-clustered interval. This is a backtest table,
  not a list of bets; a flat or falling line is the pattern of disagreement that is only noise.

## Validation on known answers (committed first, `tests/test_props_price.py`)
1. Hand cases: P(over) from a CDF and from simulated runs at half-point lines; multiplicative de-vig; log loss; the screens; one prop in, one
   out for each drop reason.
2. Planted: outcomes drawn from a known distribution; (a) a "model" that is the truth against a market that is the truth plus noise
   wins (interval below 0); (b) a "model" that is the market plus noise loses; (c) a model equal to the market ties (difference 0).

## Not allowed
Changing a model, line, screen, threshold, market or statistic after a phase 1 or prospective number is seen; recalibrating or
blending; any price as a model input; any pick list or bet record (CLAUDE.md allows one only for its named exceptions); any cron or
polling job.

## Disclosure
Read before this file: everything in `docs/props_tabpfn_b12_preregistration.md` and its results; the T-props-1 price pre-registration;
the B-1.2 vs DraftKings numbers named above. No Action Network or ParlayAPI price has been compared with any T-props-2 probability.

## Result of phase 1 (2026-12-10; `docs/props_tabpfn_b12_price_phase1.md`)
Run once by `scripts/props_tb12_price.py`, committed before it ran; no change to a model, screen or statistic. Descriptive, no verdict.
- **Both models lose to DraftKings in every market in both phases.** Pooled log loss (DraftKings / T-props-2 / B-1.2): 2024-25 Action Network
  0.6900 / 0.7281 / 0.7153 (12,483 props); 2026 weeks 5-13 ParlayAPI 0.6888 / 0.7194 / 0.7137 (2,538 props). Every pooled interval for
  "model minus DraftKings" is above 0.
- T-props-2 minus B-1.2: T better in pass_att on 2024-25 (-0.024, interval -0.045 to -0.007); B-1.2 better in rec (+0.037) and rec_yds (+0.007)
  on 2024-25; elsewhere level or mixed between the two phases.
- Both are over-confident: the model's lowest-probability bin (mean P(over) 0.25-0.30) saw overs 43-44% of the time, DraftKings' lowest bin
  (0.45) saw 40%.
- Disagreement buckets show no reliable rise of ROI with model EV (2024-25 slopes +0.006 and +0.014; 2026 +0.032 with interval +0.008 to +0.062
  for T-props-2 on 9 weeks and a few hundred bets in the middle buckets). Not a result to act on; the verdict is prospective only.
- Dropped as "not in the model sample" (unlisted, ineligible, did not play): 4,625 of the 2024-25 props and 1,089 of the 2026 props.

# Engine B B-1.2 on the tune seasons

Written by `scripts/engine_b_tune.py`. Fitted on 2018-2021 (yardage tail scales on 2022-2023); every Test S row
of 2022-2023 forecast with 4,000 runs. This is tuning, not Test S: no 2024-2025 outcome and no price was read.

CRPS is in the stat's own units, lower is better; the interval is a week-clustered bootstrap. Coverage in
brackets is what a forecast that was exactly right would show.

| Market | Rows | Baseline | Baseline CRPS | Engine B CRPS | B minus baseline (95% interval) | Central 50% covers (if right) | 80% | 90% |
|---|---|---|---|---|---|---|---|---|
| pass_att | 1,022 | B5 | 6.151 | 5.362 | -0.789 (-1.006 to -0.580) | 58.3% (53.9%) | 85.8% (82.4%) | 92.7% (91.4%) |
| pass_yds | 1,022 | B3 | 53.434 | 43.712 | -9.722 (-11.891 to -7.752) | 53.1% (52.1%) | 83.7% (81.3%) | 92.0% (90.9%) |
| rush_att | 1,872 | B4 | 3.120 | 2.868 | -0.252 (-0.301 to -0.201) | 55.9% (56.9%) | 84.8% (84.5%) | 92.9% (92.8%) |
| rush_yds | 1,872 | B3 | 18.630 | 17.175 | -1.454 (-1.693 to -1.197) | 52.8% (52.1%) | 83.0% (82.7%) | 91.6% (91.7%) |
| rec | 4,396 | B4 | 1.224 | 1.199 | -0.026 (-0.034 to -0.018) | 62.9% (64.6%) | 87.5% (88.2%) | 95.1% (95.2%) |
| rec_yds | 4,396 | B4 | 17.257 | 16.332 | -0.925 (-1.058 to -0.781) | 56.7% (54.3%) | 86.2% (85.7%) | 93.6% (93.8%) |

## Dependence layer (MODEL_SPECIFICATION 3.4)

The table above scores the joint runs: the copula, then the box reconciliation. Drawn each on its own, the
markets score as follows (the copula leaves each marginal exactly as it is; only the reconciliation can move
a market's score):

| Market | Each market on its own | Joint, reconciled (used) | Change | Joint with the quarterback caps (not used) | Change |
|---|---|---|---|---|---|
| pass_att | 5.360 | 5.362 | +0.002 | 5.362 | +0.002 |
| pass_yds | 43.737 | 43.712 | -0.025 | 43.712 | -0.025 |
| rush_att | 2.868 | 2.868 | +0.000 | 2.868 | +0.000 |
| rush_yds | 17.172 | 17.175 | +0.003 | 17.175 | +0.003 |
| rec | 1.199 | 1.199 | -0.000 | 1.207 | +0.008 |
| rec_yds | 16.353 | 16.332 | -0.021 | 16.623 | +0.270 |

Values changed out of 58,320,000 simulated values. Used (a player's yards need his own catch, carry or attempt): yards without volume 802,204. With the caps: yards without volume 863,465, receiving yards over passing 4,259,193, catches over attempts 864,850.

The caps are not used: they assume the forecast quarterback threw every pass. In 1,021 real 2022-2023
team-games with a forecast quarterback, the forecast receivers gained more yards than he threw for in 11.6% and caught more passes than he attempted in 7.2%
(another quarterback threw some), and the caps made the receiving scores worse. The spec's full reconciliation
needs a team passing total, which Engine B does not forecast.

Correlations of the normal scores (where each outcome fell in its own forecast), by pair kind, as fitted on
2018-2021 and as measured on 2022-2023. Kinds with at least 300 fit pairs:

| Pair kind | Fit 2018-2021 | Pairs | Tune 2022-2023 | Pairs |
|---|---|---|---|---|
| pass_att|pass_yds|same | +0.697 | 1,950 | +0.706 | 1,022 |
| pass_att|rec_yds|other | +0.182 | 8,843 | +0.168 | 4,411 |
| pass_att|rec|other | +0.246 | 8,843 | +0.248 | 4,411 |
| pass_att|rush_att_qb|same | +0.121 | 370 | +0.205 | 247 |
| pass_att|rush_att|other | -0.116 | 3,109 | -0.069 | 1,643 |
| pass_att|rush_yds_qb|same | +0.138 | 370 | +0.175 | 247 |
| pass_att|rush_yds|other | -0.159 | 3,109 | -0.121 | 1,643 |
| pass_yds|rec_yds|other | +0.292 | 8,843 | +0.295 | 4,411 |
| pass_yds|rec|other | +0.234 | 8,843 | +0.249 | 4,411 |
| pass_yds|rush_att_qb|same | +0.086 | 370 | +0.144 | 247 |
| pass_yds|rush_att|other | -0.049 | 3,109 | -0.015 | 1,643 |
| pass_yds|rush_yds_qb|same | +0.064 | 370 | +0.102 | 247 |
| pass_yds|rush_yds|other | -0.099 | 3,109 | -0.070 | 1,643 |
| rec_yds|rec_yds|other | -0.010 | 16,973 | -0.009 | 7,981 |
| rec_yds|rush_att_qb|other | -0.030 | 1,654 | -0.038 | 1,016 |
| rec_yds|rush_att|other | -0.031 | 12,649 | -0.014 | 6,288 |
| rec_yds|rush_att|same | +0.104 | 1,409 | +0.091 | 726 |
| rec_yds|rush_yds_qb|other | -0.024 | 1,654 | -0.013 | 1,016 |
| rec_yds|rush_yds|other | -0.054 | 12,649 | -0.028 | 6,288 |
| rec_yds|rush_yds|same | +0.068 | 1,409 | +0.024 | 726 |
| rec|rec_yds|other | +0.004 | 33,946 | +0.004 | 15,962 |
| rec|rec_yds|same | +0.794 | 8,818 | +0.787 | 4,396 |
| rec|rec|other | +0.023 | 16,973 | +0.029 | 7,981 |
| rec|rush_att_qb|other | -0.037 | 1,654 | -0.047 | 1,016 |
| rec|rush_att|other | -0.052 | 12,649 | -0.034 | 6,288 |
| rec|rush_att|same | +0.103 | 1,409 | +0.088 | 726 |
| rec|rush_yds_qb|other | -0.024 | 1,654 | -0.030 | 1,016 |
| rec|rush_yds|other | -0.082 | 12,649 | -0.049 | 6,288 |
| rec|rush_yds|same | +0.054 | 1,409 | +0.021 | 726 |
| rush_att_qb|rush_yds_qb|same | +0.736 | 376 | +0.697 | 252 |
| rush_att_qb|rush_yds|other | +0.074 | 608 | +0.050 | 403 |
| rush_att|rush_att_qb|other | +0.060 | 608 | +0.083 | 403 |
| rush_att|rush_att|other | -0.127 | 1,380 | -0.121 | 679 |
| rush_att|rush_yds_qb|other | -0.005 | 608 | +0.055 | 403 |
| rush_att|rush_yds|other | -0.047 | 2,760 | -0.054 | 1,358 |
| rush_att|rush_yds|same | +0.789 | 3,099 | +0.782 | 1,620 |
| rush_yds|rush_yds_qb|other | +0.002 | 608 | +0.043 | 403 |
| rush_yds|rush_yds|other | +0.018 | 1,380 | +0.029 | 679 |

## Family per market (chosen here, MODEL_SPECIFICATION 3.5)

| Market | Candidate | Engine B CRPS | Share of zeros, runs vs outcomes | Chosen |
|---|---|---|---|---|
| pass_att | nb | 5.519 | 0.2% vs 2.0% |  |
| pass_att | hurdle | 5.360 | 2.2% vs 2.0% | yes |
| rush_att | nb | 2.892 | 1.1% vs 3.4% |  |
| rush_att | hurdle | 2.868 | 3.0% vs 3.4% | yes |
| rec | nb | 1.201 | 7.5% vs 9.6% |  |
| rec | hurdle | 1.199 | 8.2% vs 9.6% | yes |
| pass_yds | quantile | 43.941 | 0.1% vs 2.8% |  |
| pass_yds | quantile+zero | 43.737 | 2.7% vs 2.8% | yes |
| rush_yds | quantile | 17.178 | 1.1% vs 4.1% |  |
| rush_yds | quantile+zero | 17.172 | 3.6% vs 4.1% | yes |
| rec_yds | quantile | 16.394 | 2.6% vs 10.0% |  |
| rec_yds | quantile+zero | 16.353 | 9.7% vs 10.0% | yes |

## Engine A on the same rows (reference, not a test)

| Market | Engine A CRPS | Engine B CRPS | B minus A |
|---|---|---|---|
| pass_att | rows differ | 5.362 | |
| pass_yds | rows differ | 43.712 | |
| rush_att | rows differ | 2.868 | |
| rush_yds | rows differ | 17.175 | |
| rec | rows differ | 1.199 | |
| rec_yds | rows differ | 16.332 | |

Engine A's figures are from its own tune run (`data/backtests/engine_a_v01.json`, 2,000 runs per game) on the
same Test S rows. No per-row comparison is made here; A versus B is reported, never a pass or fail.

## Fitted

- attempts: negative binomial on 1,950 fit rows (converged: True); size by position QB 18.1, RB 5.0, WR 5.0, TE 14.5; size multiplier per unit of role instability 0.01.
- carries: negative binomial on 3,475 fit rows (converged: True); size by position QB 9.7, RB 7.7, WR 22.6, TE 9.2; size multiplier per unit of role instability 0.15.
- targets: negative binomial on 8,818 fit rows (converged: True); size by position QB 5.0, RB 9.1, WR 15.1, TE 16.6; size multiplier per unit of role instability 0.11.
- Catches: beta-binomial, prior weight m = 160 targets, concentration kappa = 80; position catch rates QB 0.000, RB 0.769, WR 0.636, TE 0.675.
- pass_yds tails: upper scale 0.32 x (q95 - q75) from 46 rows above q95 (4.5%); lower width 0.76 x (q25 - q05) from 49 rows below q05 (4.8%).
- rush_yds tails: upper scale 0.54 x (q95 - q75) from 87 rows above q95 (4.6%); lower width 0.65 x (q25 - q05) from 105 rows below q05 (5.6%).
- rec_yds tails: upper scale 0.53 x (q95 - q75) from 213 rows above q95 (4.8%); lower width 0.48 x (q25 - q05) from 200 rows below q05 (4.5%).
- Quantile crossings before / after rearrangement: pass_yds 0 / 0, rush_yds 0 / 0, rec_yds 0 / 0.

Mean of the runs minus mean of the outcomes: pass_att +0.21, pass_yds +1.69, rush_att +0.04, rush_yds +0.92, rec +0.08, rec_yds +0.67.
Share of zeros, runs vs outcomes: pass_att 2.2% vs 2.0%, pass_yds 3.7% vs 2.8%, rush_att 3.0% vs 3.4%, rush_yds 5.3% vs 4.1%, rec 8.2% vs 9.6%, rec_yds 13.3% vs 10.0%.

## Reading (limits of this comparison)

- These are the tune seasons: the family per market, the yardage tree settings (five tried, the shallowest kept)
  and the yardage tail scales were all chosen on them, so the gaps flatter Engine B, as they flatter Engine A in
  its own tune report. Only Test S on 2024-2025, run once on a frozen version, counts.
- What Engine B is told: earlier games and the game-day active list (through the share of the team's recent
  volume held by active players). Each forecast is conditional on the player taking a snap, as a prop is.
  The rows of a team-game are exactly its active list: on 2018-2023 every player who played had roster status
  ACT that week except 0.03% of 2020 rows, so the row set does not reveal who played.
- The family per market is chosen on runs drawn market by market (which give the same marginals as the joint
  runs before reconciliation).
- The copula covers players of one team in the forecast set. Not modelled: the link between the two offenses
  of a game, backs with the game margin (Engine B has no margin variable), receivers outside the forecast set.
- Not in this version: random-effect terms (player and team effects come only through their trailing rates),
  touchdowns and interceptions (spec 3.3), pass_cmp and the combined markets.
- The hurdle's positive part is a negative binomial fitted on the positive rows, drawn with zeros redrawn; for
  these volumes a negative binomial puts almost no mass at zero, so the truncation changes little.

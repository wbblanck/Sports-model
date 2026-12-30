# Changes that are more likely to help than hurt (2026-12-24)

Will, 2026-12-24: "de-emphasize statistical significance and accept changes if they're more likely to help than hurt the result".

This list re-reads finished tests by that standard. No test was rerun, and no registered verdict or frozen test is changed. The chance is read from the published estimate and 95% interval on seasons the change was not fitted on (or from the published one-sided p), as if help and hurt were equally likely beforehand. A change picked because it looked best among many has a chance that is too high.

**Accepted means:** goes into the next version, as one dated amendment before 2027 week 1. Trackers and engines that are frozen through week 18 of 2026 keep their rules.

## Accepted

| Change | Held-out result | Chance it helps | Source |
|---|---|---|---|
| Simulator package: close-game pace, opponent adjustment, preseason win totals, punting | spread error -0.071 points (total -0.005) on 1,280 games, 2007-2011 | 97% (total 57%) | gamesim_five_piece_results.md |
| TabPFN (T-props-2) for passing yards instead of Engine B-1.2 | error -0.535 yards of 44.66, 1,051 rows, 2024-25 | 97% | props_tabpfn_b12_confirm.md |
| Elo: home-field flags (ridge) instead of one constant | better in both 2010-15 and 2022-25 | 93% | nfelohfa_walkforward_results.md |
| Elo: draft position sets a first-time quarterback's starting value (arm D) | squared error +0.00039 better, 92 quarterbacks | 89% | rookie_qb_report.md |
| Backup running backs get part of an absent teammate's carries (carries only) | error -0.24 carries, 137 rows | 86% | injury_redist_report.md |
| Simulator: play action in yards per completion | squared error 0.4% lower, 2024-25 | 85% | ftn_sim_results.md |
| Prop projection P1: recalibrate passing yards, pass attempts, rushing yards | error lower in all three, 2024-25 | 84%, 84%, 78% | props_recalibration_report.md |
| TabICLv2 for receiving yards instead of Engine B-1.1 | error -0.017 yards of 15.91, 4,637 rows | 68% | props_ticl_confirm.md |
| TabPFN (T-props-2) for rushing yards instead of Engine B-1.2 | error -0.032 yards of 16.69, 1,918 rows | 67% | props_tabpfn_b12_confirm.md |
| Elo: start the season from the market, weeks 2-6 | error 0.032 points lower, 811 games | 65% | batch5_report.md |

## Close to even, not taken

Simulator week-1 term 55%; T-props-2 for receiving yards 56% and rush attempts 50%; ridge rating for weeks 2-6 50%. The starter-only quarterback list (75%) is left out because Engine B-1.2 already fixed the fault it was made for.

## More likely to hurt, stay out

Surface mismatch 13%, special-teams bundle on the spread 15%, home-field refit in the simulator 16%, weather terms 14% and 16% (corrected 2026-12-24: first given as 18% and 20%, by reading wider intervals as 95%; now from the published two-sided p), handing an absent back's rushing yards to teammates 33%, T-props-2 for receptions under 1%.

## Betting props, by what was required

Return per $1, 2024-25 and 2026 pooled by precision, average of every model. "Chance" is the chance the true return is above zero.

| Required | Bets | Pooled return | Chance it makes money |
|---|---|---|---|
| Good price and a model likes it | 920 | +0.8% | 59% |
| Good price only | 1,753 | -2.3% | 25% |
| Model only | 10,745 | -3.0% | 1% |
| Neither | 18,224 | -3.9% | under 1% |

Moneylines with both conditions: -0.5% on 389 bets, 47%. Totals: 92% on 38 bets since 2022. Spreads: 95% on 240 bets over 2014-2026, but 1% on the 37 since 2022; some models were built on the earlier seasons, so the later ones count for more. 2024-25 prop prices and all sportsbook game prices carry no times.

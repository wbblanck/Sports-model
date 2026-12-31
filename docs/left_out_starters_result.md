# Starters the page leaves out: result (2026-12-31)

Plan, saved before any forecast: [left_out_starters_preregistration.md](left_out_starters_preregistration.md). Numbers: `data/backtests/left_out_starters.json`.
Code: `scripts/left_out_starters.py`. 57 starts, 2022 to 2026 week 13. **Nothing live changed.**

## Verdicts
Error is CRPS over the page's lines, lower is better. "Chance" is the share of 4,000 resamples (whole weeks) in which the first is better.

| Prop | The models together | Simple guess | Difference, 95% range | Chance | By the rule | Holm p |
|---|---|---|---|---|---|---|
| Passing yards (43 models) | 40.06 | 43.50 | -3.44 [-7.64, +0.66] | 95% | Pass | 0.15 |
| Passing attempts (43) | 5.17 | 5.37 | -0.20 [-0.91, +0.47] | 72% | Pass, fragile | 0.56 |
| Completions (42) | 3.50 | 3.60 | -0.10 [-0.49, +0.27] | 70% | Pass, fragile | 0.56 |

None clears Holm. The rule asked only for a chance above 50%.

**Fragile:** two of the 57 "starters" came off the bench and never threw (TEN 2023 week 8, HOU 2023 week 15). Without them, looked at after the result:

| Prop | Difference | Chance |
|---|---|---|
| Passing yards | -2.35 | 88% |
| Passing attempts | +0.02 | 48% |
| Completions | +0.03 | 45% |

By season (chance): yards 94% in 2022-2023 and 74% in 2024-2026; attempts 53% and 81%; completions 85% and 28%.
Models that beat the guess on their own: yards 35 of 43, attempts 17 of 43, completions 15 of 42.

## Beside `player_sim` with the short-games fix (51 shared starts, decides nothing)
| Prop | The models together | `player_sim` | Chance the models are better | `player_sim` against the guess |
|---|---|---|---|---|
| Passing yards | 41.31 | 48.16 | 96% | 48.16 vs 44.34, 19% |
| Passing attempts | 5.26 | 7.14 | 99% | 7.14 vs 5.52, 1% |
| Completions | 3.68 | 5.08 | 99.9% | 5.08 vs 3.74, 0.6% |

Without the two bench games the models still beat `player_sim`: 95%, 99%, 99.7%.
`player_sim_recalibrated` and `game_sim_props` were not run on these 57 starts.

## Independent review
A fresh reviewer recomputed every number above with their own code and got the same verdicts, rebuilt the 57 starts, and found no forecast that used a later game. They found the two bench games.

Not said in the plan:
- The tested rows also carry the depth chart fix the page already uses (`depth_rank` 2 to 1 for 39 of 57 in the engine tables). It is known before the game.
- `bias2` may still learn from a tested starter's earlier games of the same season, and so may `elo_v1`, `kalman_gs_v1` and `bayes_od_v1`. Past games only.

Not checked: the older history columns the Market Hawk models use, against an outside rebuild.

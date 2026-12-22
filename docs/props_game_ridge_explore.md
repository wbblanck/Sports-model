# Game-level ridge_v2 forecasts as features for Engine B-1.1: exploration result (2022-2023)

Pre-registration: `docs/props_game_ridge_preregistration.md`. Written by `scripts/props_game_ridge_explore.py` from the
forecast file `game_ridge_v2_forecasts_2018_2023.csv` (sha256 `798685a83c096f6f`). Fitted on 2018-2021, scored on 2022-2023 only; no 2024+ outcome and no price was read.
CRPS in the stat's own units, lower is better; 4,000 runs per row; week-clustered bootstrap, 10,000 resamples.

## Comparator reproduction (B-1.1 refit today vs its recorded tune-season score, runs drawn market by market)

| Market | Recorded | Refit | Difference |
|---|---|---|---|
| pass_att | 5.215 | 5.215 | +0.00% |
| pass_yds | 42.155 | 42.155 | +0.00% |
| rush_att | 2.845 | 2.845 | +0.00% |
| rush_yds | 17.019 | 17.019 | +0.00% |
| rec | 1.195 | 1.195 | +0.00% |
| rec_yds | 16.228 | 16.228 | +0.00% |

Largest share of scored rows without a forecast: 0.00% (limit 2%).

## B-G minus B-1.1 (negative = the game forecasts help)

| Market | Rows | B-1.1 CRPS | B-G CRPS | Mean diff | 95% interval | p | Holm (6, 0.05) | Gain % of B-1.1 | 2022 | 2023 | SE | Detectable diff (80%) | as % of B-1.1 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pass_att | 1,089 | 5.215 | 5.219 | +0.0037 | -0.0069 to +0.0142 | 0.4698 | no | -0.07% | +0.0017 | +0.0058 | 0.0053 | 0.0185 | 0.35% |
| pass_yds | 1,089 | 42.155 | 42.109 | -0.0460 | -0.1574 to +0.0559 | 0.4010 | no | +0.11% | -0.1344 | +0.0404 | 0.0544 | 0.1894 | 0.45% |
| rush_att | 2,029 | 2.845 | 2.844 | -0.0006 | -0.0026 to +0.0014 | 0.5463 | no | +0.02% | -0.0013 | +0.0001 | 0.0010 | 0.0035 | 0.12% |
| rush_yds | 2,029 | 17.019 | 17.015 | -0.0039 | -0.0202 to +0.0130 | 0.6341 | no | +0.02% | -0.0130 | +0.0051 | 0.0085 | 0.0297 | 0.17% |
| rec | 4,738 | 1.195 | 1.195 | +0.0000 | -0.0002 to +0.0002 | 0.8691 | no | -0.00% | +0.0001 | -0.0000 | 0.0001 | 0.0003 | 0.03% |
| rec_yds | 4,738 | 16.228 | 16.214 | -0.0135 | -0.0276 to +0.0006 | 0.0588 | no | +0.08% | -0.0151 | -0.0118 | 0.0072 | 0.0251 | 0.15% |

## Carry-forward gates (all four needed)

| Market | Holm improvement | Gain at least 1% | Same sign both seasons | Placebo shows no improvement rejection | Carried | Underpowered |
|---|---|---|---|---|---|---|
| pass_att | no | no | no | yes | **no** | no |
| pass_yds | no | no | no | yes | **no** | no |
| rush_att | no | no | no | yes | **no** | no |
| rush_yds | no | no | no | yes | **no** | no |
| rec | no | no | no | yes | **no** | no |
| rec_yds | no | no | yes | yes | **no** | no |

## Placebo (validation 5): forecasts shuffled across games within each season-week, B-G refit, minus B-1.1

| Market | Mean diff | 95% interval | p | Holm |
|---|---|---|---|---|
| pass_att | +0.0083 | -0.0085 to +0.0254 | 0.3350 | no |
| pass_yds | +0.0710 | -0.0115 to +0.1543 | 0.0954 | no |
| rush_att | +0.0020 | -0.0008 to +0.0050 | 0.1512 | no |
| rush_yds | +0.0011 | -0.0195 to +0.0207 | 0.9091 | no |
| rec | +0.0007 | +0.0002 to +0.0012 | 0.0120 | no |
| rec_yds | +0.0091 | +0.0008 to +0.0175 | 0.0326 | no |

Reading of the pre-registered rule: only a Holm rejection in the *improvement* direction counts as a failed placebo (it would mean the code lets the model see something real); a rejection in the worsening direction (noise columns adding variance) is reported here but is not a code bug. Improvement rejections in any market: none.

## Reported, not gated

| Market | B-G minus frozen baseline | B-1.1 minus frozen baseline | Bias B-1.1 / B-G | Coverage 50/80/90 B-1.1 | Coverage 50/80/90 B-G |
|---|---|---|---|---|---|
| pass_att | -0.970 | -0.973 | +0.236 / +0.226 | 57.1% / 84.8% / 92.2% | 57.0% / 85.1% / 91.8% |
| pass_yds | -11.492 | -11.446 | +3.709 / +3.897 | 50.0% / 81.9% / 91.2% | 49.9% / 81.4% / 91.0% |
| rush_att | -0.281 | -0.280 | +0.132 / +0.160 | 56.2% / 83.9% / 92.8% | 56.3% / 84.2% / 92.8% |
| rush_yds | -1.538 | -1.534 | +1.001 / +1.073 | 52.9% / 82.4% / 91.7% | 53.2% / 82.5% / 91.7% |
| rec | -0.026 | -0.026 | +0.099 / +0.100 | 63.3% / 88.0% / 95.4% | 63.1% / 87.9% / 95.4% |
| rec_yds | -0.936 | -0.922 | +1.216 / +1.139 | 55.4% / 85.3% / 93.5% | 55.4% / 85.3% / 93.5% |

By position, mean B-G minus B-1.1 (rows): pass_att: QB +0.0036 (1,088), TE +0.1321 (1); pass_yds: QB -0.0536 (1,088), TE +8.2006 (1); rush_att: QB +0.0001 (271), RB -0.0008 (1,731), TE +0.0013 (23), WR +0.0463 (4); rush_yds: QB +0.0134 (271), RB -0.0034 (1,731), TE -0.2155 (23), WR -0.1668 (4); rec: RB -0.0002 (871), TE +0.0003 (993), WR -0.0000 (2,874); rec_yds: RB -0.0063 (871), TE -0.0101 (993), WR -0.0168 (2,874)

Fitted coefficients on the standardized columns of the count models (log link; intercept excluded): attempts: g_margin -0.018, g_total_missing +0.000, g_total -0.008; carries: g_margin +0.006, g_total_missing +0.000, g_total -0.015; targets: g_margin -0.003, g_total_missing +0.000, g_total -0.003.


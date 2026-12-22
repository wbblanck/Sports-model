# Special-teams numbers: explore results (2017-2021, in-sample, descriptive; 2026-12-17)

Pre-registration: `docs/gamesim_special_teams_preregistration.md` (Amendments 1-3). Everything here is on the explore seasons, where the settings were chosen, so none of it is a verdict. The confirm run (2022-2025) has not been run. Source files: `data/backtests/gamesim_special_teams_explore.json`, `..._extras_explore.json`, `..._b_explore.json`, frozen settings `..._settings.json` (sha256 in the file: 3ef11751cef0c182ce51cb3e49d70a39006e041759838f1c8957754d96c4ad41).

## Events used (regular season, by season 2016-2021)

- FG: 2016: 1009, 2017: 1027, 2018: 946, 2019: 983, 2020: 960, 2021: 1027
- PUNT: 2016: 2325, 2017: 2433, 2018: 2206, 2019: 2150, 2020: 1892, 2021: 2075
- KO: 2016: 2569, 2017: 2489, 2018: 2574, 2019: 2521, 2020: 2694, 2021: 2709

## Part A: percent change in loss vs league-only baseline (95% season-week cluster interval; negative = lower loss), explore weeks 2-18

| Target | Chosen (h, k, r) | Chosen settings | Fixed (8, 8, 0.7) | Own side only | Opponent side only | Min. detectable at confirm (80% power, one-sided 0.01) |
|---|---|---|---|---|---|---|
| FG | (2, 16, 0.3) | 0.112% [-0.444, 0.694] | 2.724% | -0.172% | 0.304% | 1.017% |
| PUNT | (4, 16, 0.7) | -0.981% [-1.459, -0.528] | -0.681% | -0.600% | -0.437% | 0.816% |
| KO | (4, 16, 0.3) | -0.069% [-0.323, 0.190] | 0.465% | 0.009% | -0.075% | 0.454% |

Grid reading (stated, not interpreted): FG's chosen half-life 2, prior weight 16 and carry 0.3 are each an end of the registered grid (smallest h, largest k, smallest r); KO's chosen k 16 and r 0.3 are grid ends too.

## Repeatability across teams (unweighted, shrunk numbers; Pearson correlation, mean over seasons)

| Target | Own: odd vs even weeks | Own: season to next season's first half | Opponent role: odd vs even | Opponent role: season to next |
|---|---|---|---|---|
| FG | 0.078 | 0.051 | 0.007 | -0.001 |
| PUNT | 0.375 | 0.261 | 0.213 | 0.339 |
| KO | 0.132 | 0.182 | 0.100 | 0.085 |

## Descriptive arms on explore (code check; percent change vs league-only)

| Target | Primary | Look-ahead (walk-forward league) | Player level (own) | Team level, same events | Short punts removed | By season 2017 / 18 / 19 / 20 / 21 |
|---|---|---|---|---|---|---|
| FG | 0.112% | -0.079% | 0.087% | 0.112% | - | -0.60 / 0.21 / 0.67 / 0.23 / 0.10 |
| PUNT | -0.981% | -0.952% | -1.037% | -0.981% | -0.764% | -0.73 / -0.45 / -0.93 / -2.23 / -0.93 |
| KO | -0.069% | -0.090% | - | - | - | 0.08 / 0.30 / 0.05 / -0.55 / -0.19 |

## Part B on explore (1,000 simulations per game, seed 101, base = G2 + Part A frozen settings, 1,217 games weeks 2-18)

- Margin MAE: base 10.7655, with the ST bundle 10.7256, closing spread 10.1134 (reference only). Difference -0.0399 points [-0.0778, -0.0032].
- Slope b of (actual margin - base fair margin) on the change in fair margin: 1.565 [0.662, 2.501]; the change in fair margin has SD 0.745, mean absolute 0.602, largest 2.647 points.
- Total MAE difference -0.0013; mean simulated points per team 22.159 (base) and 22.244 (bundle), actual 23.120.
- Margin-MAE difference by season: 2017: -0.0634, 2018: 0.0048, 2019: -0.0601, 2020: -0.0357, 2021: -0.0449

## Power for the confirm run (one-sided 0.01 = 0.05/5, 80% power, 68 season-weeks)

- Margin MAE: smallest detectable improvement 0.0655 points.
- Slope b: smallest detectable value 1.610 (a slope of 1 would mean the engine's size of effect matches the realized one).
- Part A targets: see the table above.

## What this does not show
The explore seasons chose the special-teams settings and, earlier, the Part A settings used by the base engine, so all of the above is in-sample. Whether any special-teams number enters the engine is Will's decision after the confirm run.

# Simulator against a second closing line, 2022-2025 (run 2026-12-17)

Pre-registration: `docs/second_close_preregistration.md` (with Amendment 1). Runner `scripts/second_close_run.py`, tests `tests/test_second_close.py`, numbers `data/backtests/second_close.json`. Second close: nfelomarket_data `Data/lines.csv` at commit `6affd4f07f90670d1347eeaf1fb73444b80d9928`, sha256 `139db62ffd0aacac9eb4f49129408269144106f1b5cf2a8fae0d256a09c50855`. 1,023 games, weeks 2-18, saved simulator frames (1,000 simulations, seed 101), 4,000 season-week cluster resamples shared by both closes (seed 7). **Repeat look at 2022-2025: no new simulator pass or fail is claimed.** 2026 rows were dropped at load and never read.

Preconditions held: join 1,023 of 1,023; spread closes identical on 734 and different on 289 (max gap 5.5); totals identical on 878 and different on 145 (max gap 2.5); margin MAE against the result 9.5391 (`lines.csv`) vs 9.5367 (nflverse); all eight registered rows reproduced within tolerance; 3 games with a gap of 3.0 or more (ids in session scratch only). Quoted-price fallbacks to -110 in the `lines.csv` table: 43 games for spreads, 0 for totals.

## Primary: paired differences, G3, t = 1.5, flat -110 (alternate close minus nflverse close)

| | Statistic | nflverse close | `lines.csv` close | Difference (95%) | SE | Smallest difference with 80% power at 0.0125 | p | Holm level | Bets (nflverse / `lines.csv`) | Rejected |
|---|---|---|---|---|---|---|---|---|---|---|
| H1 | spread T3 ROI at t=1.5 | -5.7% | -5.0% | 0.7% (-1.0% to 2.4%) | 0.9% | 2.7% | 0.3994 | 0.0250 | 666 / 657 | no |
| H2 | total T3 ROI at t=1.5 | -6.5% | -5.0% | 1.6% (0.5% to 2.9%) | 0.6% | 1.9% | 0.0070 | 0.0125 | 611 / 617 | yes |
| H3 | spread T1 coefficient | 0.018 | 0.018 | 0.001 (-0.038 to 0.047) | 0.021 | 0.066 | 0.9758 | 0.0500 | n/a | no |
| H4 | total T1 coefficient | -0.231 | -0.193 | 0.038 (0.001 to 0.083) | 0.021 | 0.065 | 0.0410 | 0.0167 | n/a | no |

Holm step-down at family alpha 0.05 over the four p-values, with at least 30 bets and 20 per season under each close for H1 and H2 (all met). Smallest-difference column = 2.2414 + 0.8416 standard errors.

## Sensitivity (same four differences; descriptive, no Holm)

| Subset | Games | H1 diff (95%) | H2 diff (95%) | H3 diff (95%) | H4 diff (95%) |
|---|---|---|---|---|---|
| all games | 1023 | 0.7% (-1.0% to 2.4%) | 1.6% (0.5% to 2.9%) | 0.001 (-0.038 to 0.047) | 0.038 (0.001 to 0.083) |
| a_exclude_timestamp_over_6h_before_kickoff | 993 | 0.6% (-1.1% to 2.3%) | 1.6% (0.5% to 3.0%) | -0.001 (-0.039 to 0.046) | 0.025 (-0.003 to 0.059) |
| b_exclude_legacy | 512 | 0.6% (-1.1% to 2.3%) | 3.2% (0.8% to 5.8%) | -0.022 (-0.056 to 0.009) | 0.080 (-0.002 to 0.178) |

(a) drops games where the spread or total last timestamp is more than 6 hours before kickoff (untimed games stay); (b) drops games with a `legacy` spread or total source, which removes all of 2022-2023 (no timestamps), so the per-season bet condition cannot be met there.

## All rows, both closes (t = 1.5 shown; every threshold is in the JSON)

| Row | Close | Spread MAE sim / close | Spread T1 (95%) | Spread t=1.5: bets, cover, ROI (95%) | Total MAE sim / close | Total T1 (95%) | Total t=1.5: bets, win, ROI (95%) |
|---|---|---|---|---|---|---|---|
| G2 | nflverse, quoted prices | 10.094 / 9.537 | -0.145 (-0.455 to 0.171) | 710, 49.8%, -4.3% (-10.7% to 1.9%) | 10.429 / 10.162 | -0.209 (-0.596 to 0.187) | 636, 48.1%, -7.5% (-14.9% to -0.1%) |
| G2 | nflverse, flat -110 | 10.094 / 9.537 | -0.145 (-0.455 to 0.171) | 710, 49.8%, -4.8% (-11.1% to 1.4%) | 10.429 / 10.162 | -0.209 (-0.596 to 0.187) | 636, 48.1%, -8.1% (-15.4% to -0.8%) |
| G2 | `lines.csv`, quoted prices | 10.094 / 9.539 | -0.149 (-0.457 to 0.169) | 696, 48.7%, -6.6% (-12.8% to -0.6%) | 10.429 / 10.174 | -0.173 (-0.552 to 0.210) | 638, 48.3%, -7.2% (-14.3% to 0.1%) |
| G2 | `lines.csv`, flat -110 | 10.094 / 9.539 | -0.149 (-0.457 to 0.169) | 696, 48.7%, -6.8% (-12.8% to -0.7%) | 10.429 / 10.174 | -0.173 (-0.552 to 0.210) | 638, 48.3%, -7.7% (-14.8% to -0.5%) |
| G2 + Part A | nflverse, quoted prices | 10.204 / 9.537 | -0.205 (-0.616 to 0.217) | 750, 49.6%, -4.7% (-11.3% to 1.7%) | 10.431 / 10.162 | -0.227 (-0.636 to 0.200) | 643, 48.8%, -6.2% (-13.1% to 0.4%) |
| G2 + Part A | nflverse, flat -110 | 10.204 / 9.537 | -0.205 (-0.616 to 0.217) | 750, 49.6%, -5.2% (-11.8% to 1.2%) | 10.431 / 10.162 | -0.227 (-0.636 to 0.200) | 643, 48.8%, -6.7% (-13.6% to -0.2%) |
| G2 + Part A | `lines.csv`, quoted prices | 10.204 / 9.539 | -0.217 (-0.627 to 0.206) | 747, 49.0%, -6.1% (-12.5% to -0.0%) | 10.431 / 10.174 | -0.185 (-0.584 to 0.235) | 641, 49.8%, -4.3% (-11.0% to 2.1%) |
| G2 + Part A | `lines.csv`, flat -110 | 10.204 / 9.539 | -0.217 (-0.627 to 0.206) | 747, 49.0%, -6.2% (-12.6% to -0.1%) | 10.431 / 10.174 | -0.185 (-0.584 to 0.235) | 641, 49.8%, -4.8% (-11.4% to 1.5%) |
| G3 | nflverse, quoted prices | 9.980 / 9.537 | 0.018 (-0.326 to 0.359) | 666, 49.3%, -5.3% (-12.9% to 2.4%) | 10.402 / 10.162 | -0.231 (-0.623 to 0.140) | 611, 48.9%, -6.0% (-13.1% to 0.7%) |
| G3 | nflverse, flat -110 | 9.980 / 9.537 | 0.018 (-0.326 to 0.359) | 666, 49.3%, -5.7% (-13.2% to 1.8%) | 10.402 / 10.162 | -0.231 (-0.623 to 0.140) | 611, 48.9%, -6.5% (-13.5% to 0.2%) |
| G3 | `lines.csv`, quoted prices | 9.980 / 9.539 | 0.018 (-0.326 to 0.359) | 657, 49.7%, -4.9% (-12.4% to 2.6%) | 10.402 / 10.174 | -0.193 (-0.580 to 0.176) | 617, 49.8%, -4.5% (-11.5% to 2.0%) |
| G3 | `lines.csv`, flat -110 | 9.980 / 9.539 | 0.018 (-0.326 to 0.359) | 657, 49.7%, -5.0% (-12.5% to 2.5%) | 10.402 / 10.174 | -0.193 (-0.580 to 0.176) | 617, 49.8%, -5.0% (-11.9% to 1.6%) |
| G3 + Part A | nflverse, quoted prices | 10.134 / 9.537 | -0.027 (-0.416 to 0.355) | 733, 48.7%, -6.4% (-13.3% to 0.1%) | 10.390 / 10.162 | -0.256 (-0.724 to 0.201) | 621, 48.3%, -7.2% (-13.8% to -0.5%) |
| G3 + Part A | nflverse, flat -110 | 10.134 / 9.537 | -0.027 (-0.416 to 0.355) | 733, 48.7%, -6.9% (-13.8% to -0.4%) | 10.390 / 10.162 | -0.256 (-0.724 to 0.201) | 621, 48.3%, -7.7% (-14.3% to -1.1%) |
| G3 + Part A | `lines.csv`, quoted prices | 10.134 / 9.539 | -0.030 (-0.416 to 0.352) | 730, 48.7%, -6.7% (-13.2% to -0.4%) | 10.390 / 10.174 | -0.218 (-0.681 to 0.234) | 625, 48.7%, -6.5% (-12.9% to 0.1%) |
| G3 + Part A | `lines.csv`, flat -110 | 10.134 / 9.539 | -0.030 (-0.416 to 0.352) | 730, 48.7%, -6.9% (-13.4% to -0.6%) | 10.390 / 10.174 | -0.218 (-0.681 to 0.234) | 625, 48.7%, -7.0% (-13.3% to -0.4%) |
| Step C engine | nflverse, quoted prices | 10.093 / 9.537 | -0.093 (-0.435 to 0.257) | 707, 48.9%, -5.9% (-12.3% to 0.4%) | 10.740 / 10.162 | -0.225 (-0.706 to 0.266) | 803, 48.7%, -6.4% (-13.2% to 0.3%) |
| Step C engine | nflverse, flat -110 | 10.093 / 9.537 | -0.093 (-0.435 to 0.257) | 707, 48.9%, -6.5% (-12.8% to -0.2%) | 10.740 / 10.162 | -0.225 (-0.706 to 0.266) | 803, 48.7%, -6.9% (-13.6% to -0.3%) |
| Step C engine | `lines.csv`, quoted prices | 10.093 / 9.539 | -0.099 (-0.444 to 0.257) | 693, 48.5%, -7.2% (-13.5% to -0.9%) | 10.740 / 10.174 | -0.186 (-0.655 to 0.301) | 798, 49.0%, -6.0% (-12.8% to 0.5%) |
| Step C engine | `lines.csv`, flat -110 | 10.093 / 9.539 | -0.099 (-0.444 to 0.257) | 693, 48.5%, -7.3% (-13.5% to -1.1%) | 10.740 / 10.174 | -0.186 (-0.655 to 0.301) | 798, 49.0%, -6.4% (-13.2% to 0.1%) |
| Step C engine + Part A | nflverse, quoted prices | 10.236 / 9.537 | -0.260 (-0.716 to 0.203) | 759, 49.3%, -5.1% (-11.6% to 1.3%) | 10.712 / 10.162 | -0.277 (-0.795 to 0.234) | 772, 49.5%, -4.8% (-11.7% to 2.1%) |
| Step C engine + Part A | nflverse, flat -110 | 10.236 / 9.537 | -0.260 (-0.716 to 0.203) | 759, 49.3%, -5.7% (-12.1% to 0.8%) | 10.712 / 10.162 | -0.277 (-0.795 to 0.234) | 772, 49.5%, -5.4% (-12.1% to 1.4%) |
| Step C engine + Part A | `lines.csv`, quoted prices | 10.236 / 9.539 | -0.266 (-0.723 to 0.194) | 754, 48.3%, -7.4% (-13.9% to -1.0%) | 10.712 / 10.174 | -0.232 (-0.741 to 0.275) | 773, 49.7%, -4.6% (-11.3% to 2.0%) |
| Step C engine + Part A | `lines.csv`, flat -110 | 10.236 / 9.539 | -0.266 (-0.723 to 0.194) | 754, 48.3%, -7.6% (-14.0% to -1.1%) | 10.712 / 10.174 | -0.232 (-0.741 to 0.275) | 773, 49.7%, -5.1% (-11.7% to 1.5%) |
| Step C engine, factors centered on 2025 | nflverse, quoted prices | 10.115 / 9.537 | -0.144 (-0.490 to 0.197) | 705, 49.3%, -5.3% (-11.9% to 1.4%) | 10.495 / 10.162 | -0.236 (-0.678 to 0.207) | 667, 48.5%, -6.8% (-13.5% to -0.3%) |
| Step C engine, factors centered on 2025 | nflverse, flat -110 | 10.115 / 9.537 | -0.144 (-0.490 to 0.197) | 705, 49.3%, -5.8% (-12.4% to 0.9%) | 10.495 / 10.162 | -0.236 (-0.678 to 0.207) | 667, 48.5%, -7.4% (-14.0% to -1.0%) |
| Step C engine, factors centered on 2025 | `lines.csv`, quoted prices | 10.115 / 9.539 | -0.145 (-0.487 to 0.199) | 698, 48.4%, -7.4% (-13.7% to -1.1%) | 10.495 / 10.174 | -0.195 (-0.627 to 0.239) | 669, 48.9%, -6.1% (-12.7% to 0.6%) |
| Step C engine, factors centered on 2025 | `lines.csv`, flat -110 | 10.115 / 9.539 | -0.145 (-0.487 to 0.199) | 698, 48.4%, -7.4% (-13.8% to -1.2%) | 10.495 / 10.174 | -0.195 (-0.627 to 0.239) | 669, 48.9%, -6.5% (-13.1% to 0.0%) |
| Step C engine + Part A, factors centered on 2025 | nflverse, quoted prices | 10.218 / 9.537 | -0.141 (-0.611 to 0.309) | 749, 49.0%, -5.7% (-12.2% to 0.7%) | 10.523 / 10.162 | -0.178 (-0.650 to 0.304) | 688, 48.6%, -6.6% (-13.0% to -0.2%) |
| Step C engine + Part A, factors centered on 2025 | nflverse, flat -110 | 10.218 / 9.537 | -0.141 (-0.611 to 0.309) | 749, 49.0%, -6.2% (-12.8% to 0.0%) | 10.523 / 10.162 | -0.178 (-0.650 to 0.304) | 688, 48.6%, -7.1% (-13.6% to -0.8%) |
| Step C engine + Part A, factors centered on 2025 | `lines.csv`, quoted prices | 10.218 / 9.539 | -0.149 (-0.616 to 0.302) | 744, 48.4%, -7.2% (-13.6% to -1.0%) | 10.523 / 10.174 | -0.138 (-0.613 to 0.342) | 693, 49.0%, -6.0% (-12.4% to 0.3%) |
| Step C engine + Part A, factors centered on 2025 | `lines.csv`, flat -110 | 10.218 / 9.539 | -0.149 (-0.616 to 0.302) | 744, 48.4%, -7.4% (-13.7% to -1.2%) | 10.523 / 10.174 | -0.138 (-0.613 to 0.342) | 693, 49.0%, -6.4% (-12.9% to -0.2%) |

Absolute G3 intervals at t = 1.5 against zero are the `nflverse` and `lines.csv` flat -110 rows above (former H1-H4 form).

## Fixed bet sets, G3, flat -110 (bets chosen at one close, graded at the other)

| Market, t | Bets at nflverse / at `lines.csv` | Same side at both | Chosen nflverse, graded nflverse: n, ROI | Chosen nflverse, graded `lines.csv`: n, ROI | Chosen `lines.csv`, graded nflverse: n, ROI | Chosen `lines.csv`, graded `lines.csv`: n, ROI |
|---|---|---|---|---|---|---|
| spread_t0.5 | 907 / 900 | 883 | 907, -4.9% | 907, -5.9% | 900, -5.2% | 900, -5.8% |
| spread_t1.0 | 780 / 767 | 751 | 780, -4.5% | 780, -5.4% | 767, -4.8% | 767, -5.3% |
| spread_t1.5 | 666 / 657 | 640 | 666, -5.7% | 666, -6.6% | 657, -4.4% | 657, -5.0% |
| spread_t2.0 | 574 / 560 | 544 | 574, -4.1% | 574, -5.4% | 560, -2.9% | 560, -3.3% |
| spread_t3.0 | 376 / 369 | 351 | 376, -3.9% | 376, -5.5% | 369, -4.7% | 369, -5.2% |
| total_t1.0 | 735 / 743 | 729 | 735, -6.8% | 735, -6.7% | 743, -6.3% | 743, -6.0% |
| total_t1.5 | 611 / 617 | 602 | 611, -6.5% | 611, -6.4% | 617, -5.3% | 617, -5.0% |
| total_t2.0 | 508 / 511 | 498 | 508, -5.4% | 508, -5.3% | 511, -4.5% | 511, -4.3% |
| total_t3.0 | 297 / 301 | 289 | 297, -2.6% | 297, -2.6% | 301, -1.0% | 301, -0.7% |

## Which close carries the information (G3): result on close1 and (close2 - close1)

| Fit | Games | Intercept (95%) | close1 (95%) | close2 - close1 (95%) |
|---|---|---|---|---|
| spread_pooled | 1023 | 0.507 (-0.218 to 1.211) | 1.085 (0.955 to 1.219) | 0.598 (-0.638 to 2.762) |
| spread_closes_differ | 289 | 1.309 (-0.205 to 2.764) | 0.942 (0.705 to 1.192) | 0.184 (-1.146 to 2.330) |
| total_pooled | 1023 | 2.067 (-5.011 to 9.157) | 0.974 (0.813 to 1.132) | -1.705 (-4.396 to 1.434) |
| total_closes_differ | 145 | -11.690 (-30.710 to 8.865) | 1.297 (0.833 to 1.716) | -1.453 (-4.051 to 1.520) |

## Splits, G3, flat -110, t = 1.5

| Subset | Market | Close | Games | MAE sim / close | Bets, win rate, ROI (95%) |
|---|---|---|---|---|---|
| spread/total closes identical | spread | nflverse | 734 | 10.086 / 9.554 | 472, 47.3%, -9.5% (-18.7% to -0.3%) |
| spread/total closes identical | spread | `lines.csv` | 734 | 10.086 / 9.554 | 472, 47.3%, -9.5% (-18.7% to -0.3%) |
| spread/total closes identical | total | nflverse | 878 | 10.442 / 10.251 | 525, 50.0%, -4.5% (-12.0% to 2.6%) |
| spread/total closes identical | total | `lines.csv` | 878 | 10.442 / 10.251 | 525, 50.0%, -4.5% (-12.0% to 2.6%) |
| spread/total closes differ | spread | nflverse | 289 | 9.709 / 9.493 | 194, 54.2%, 3.4% (-9.5% to 16.0%) |
| spread/total closes differ | spread | `lines.csv` | 289 | 9.709 / 9.502 | 185, 55.8%, 6.4% (-6.9% to 19.4%) |
| spread/total closes differ | total | nflverse | 145 | 10.159 / 9.624 | 86, 42.4%, -18.9% (-44.0% to 4.1%) |
| spread/total closes differ | total | `lines.csv` | 145 | 10.159 / 9.710 | 92, 48.4%, -7.6% (-31.3% to 14.0%) |
| season 2022 | spread | nflverse | 255 | 9.005 / 8.718 | 165, 53.1%, 1.4% (-9.5% to 13.6%) |
| season 2022 | spread | `lines.csv` | 255 | 9.005 / 8.729 | 159, 53.8%, 2.7% (-7.8% to 14.4%) |
| season 2022 | total | nflverse | 255 | 10.562 / 10.325 | 143, 50.0%, -4.5% (-17.6% to 9.9%) |
| season 2022 | total | `lines.csv` | 255 | 10.562 / 10.325 | 143, 50.0%, -4.5% (-17.6% to 9.9%) |
| season 2023 | spread | nflverse | 256 | 10.354 / 9.818 | 157, 43.9%, -15.2% (-32.2% to 1.8%) |
| season 2023 | spread | `lines.csv` | 256 | 10.354 / 9.838 | 155, 44.2%, -14.8% (-31.3% to 2.2%) |
| season 2023 | total | nflverse | 256 | 10.483 / 10.338 | 170, 51.2%, -2.2% (-14.9% to 9.6%) |
| season 2023 | total | `lines.csv` | 256 | 10.483 / 10.338 | 170, 51.2%, -2.2% (-14.9% to 9.6%) |
| season 2024 | spread | nflverse | 256 | 10.162 / 9.648 | 170, 48.8%, -6.8% (-23.2% to 10.4%) |
| season 2024 | spread | `lines.csv` | 256 | 10.162 / 9.652 | 172, 48.5%, -7.2% (-23.4% to 9.0%) |
| season 2024 | total | nflverse | 256 | 9.959 / 9.723 | 151, 47.3%, -9.5% (-24.3% to 4.3%) |
| season 2024 | total | `lines.csv` | 256 | 9.959 / 9.760 | 157, 48.7%, -6.9% (-21.0% to 6.4%) |
| season 2025 | spread | nflverse | 256 | 10.395 / 9.959 | 174, 50.9%, -2.9% (-17.0% to 11.3%) |
| season 2025 | spread | `lines.csv` | 256 | 10.395 / 9.934 | 171, 51.8%, -1.2% (-14.8% to 12.5%) |
| season 2025 | total | nflverse | 256 | 10.606 / 10.262 | 147, 46.9%, -10.4% (-23.6% to 2.5%) |
| season 2025 | total | `lines.csv` | 256 | 10.606 / 10.273 | 147, 49.0%, -6.5% (-19.9% to 6.8%) |
| spread source action-hq-consensus | spread | nflverse | 444 | 10.347 / 9.854 | 303, 49.7%, -5.2% (-18.0% to 8.2%) |
| spread source action-hq-consensus | spread | `lines.csv` | 444 | 10.347 / 9.846 | 302, 50.0%, -4.5% (-16.9% to 8.3%) |
| spread source action-hq-consensus | total | nflverse | 444 | 10.333 / 9.990 | 264, 46.4%, -11.4% (-22.3% to -1.4%) |
| spread source action-hq-consensus | total | `lines.csv` | 444 | 10.333 / 10.015 | 269, 48.1%, -8.0% (-18.9% to 2.2%) |
| spread source draftkings | spread | nflverse | 68 | 9.830 / 9.478 | 41, 51.2%, -2.2% (-32.6% to 28.9%) |
| spread source draftkings | spread | `lines.csv` | 68 | 9.830 / 9.449 | 41, 51.2%, -2.2% (-32.6% to 28.9%) |
| spread source draftkings | total | nflverse | 68 | 9.950 / 10.007 | 34, 52.9%, 1.1% (-36.4% to 43.2%) |
| spread source draftkings | total | `lines.csv` | 68 | 9.950 / 10.029 | 35, 54.3%, 3.6% (-31.8% to 41.4%) |
| spread source legacy | spread | nflverse | 511 | 9.680 / 9.269 | 322, 48.7%, -6.7% (-16.8% to 3.9%) |
| spread source legacy | spread | `lines.csv` | 511 | 9.680 / 9.285 | 314, 49.2%, -5.9% (-16.1% to 4.4%) |
| spread source legacy | total | nflverse | 511 | 10.522 / 10.332 | 313, 50.6%, -3.3% (-12.3% to 5.8%) |
| spread source legacy | total | `lines.csv` | 511 | 10.522 / 10.332 | 313, 50.6%, -3.3% (-12.3% to 5.8%) |

## Timing of the `lines.csv` last-set timestamp (hours before kickoff, nflverse `gametime`)

- spread: 0-1h 472, 1-6h 10, 6-24h 2, no timestamp 511, over 24h 28
- total: 0-1h 472, 1-6h 10, 6-24h 2, no timestamp 511, over 24h 28

The nflverse close has no timestamp, so neither close is called the true close.

## Gap between the two closes (`lines.csv` minus nflverse, rounded to 0.5)

- spread_alt_minus_first: -5.5: 1, -5.0: 1, -3.5: 1, -2.5: 1, -2.0: 1, -1.5: 4, -1.0: 19, -0.5: 109, 0.0: 734, 0.5: 120, 1.0: 27, 1.5: 2, 2.0: 2, 2.5: 1
- total_alt_minus_first: -2.0: 1, -1.5: 1, -1.0: 22, -0.5: 55, 0.0: 878, 0.5: 52, 1.0: 11, 1.5: 2, 2.5: 1

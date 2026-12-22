# Weather terms: confirm results, 2022-2025 (run once, 2026-12-17)

Pre-registration: `docs/gamesim_weather_preregistration.md` (Amendments 1 and 2). Explore stage and frozen coefficients: `docs/gamesim_weather_explore.md`. Nothing was refit. Output: `data/backtests/gamesim_weather_confirm.json`. These games were used before (simulator margin and closing-line tests, Part A inputs tests), so this is a repeat look at the same outcomes. Weather is realized (Open-Meteo reanalysis), not forecast. Confirm games kept: 1,067 of 1,087 regular-season games. Intervals are at the first Holm step (tail 0.0125); the primary statistic is the mean over comp, int, ypc, ypr of the percent change in Part A loss vs B1 (negative = lower loss).

## Primary verdicts (family of 2, Holm 0.05)
| Test | Mean % change | Interval | Bootstrap p | Verdict by the pre-registered rule |
|---|---|---|---|---|
| P1: W1 (linear) vs B1 | +0.126 | -0.142 to +0.391 | 0.283 | interval includes zero: **inconclusive** |
| P2: W2 (S-curve) vs B1 | +0.103 | -0.129 to +0.343 | 0.326 | interval includes zero: **inconclusive** |

Smallest detectable change at 80% power (explore stage): W1 0.361%, W2 0.330%.
Per target (percent change vs B1): W1 comp -0.002, int +0.005, ypc -0.193, ypr +0.695; W2 comp +0.006, int -0.004, ypc -0.094, ypr +0.505.

## Descriptive (same interval, no verdict)
| Row | Mean % change | Interval | p |
|---|---|---|---|
| W1 vs B0 | -0.022 | -0.520 to +0.458 | 0.901 |
| W2 vs B0 | -0.044 | -0.535 to +0.440 | 0.843 |
| B1 vs B0 | -0.145 | -0.555 to +0.254 | 0.433 |
| W1 wind only vs B1 | -0.024 | -0.248 to +0.186 | 0.792 |
| W1 temperature only vs B1 | +0.170 | -0.003 to +0.365 | 0.032 |
| W1 indoor only vs B1 | -0.012 | -0.164 to +0.128 | 0.871 |
| Part A-settings base, W1 vs B1 | +0.164 | -0.105 to +0.422 | 0.171 |
| Part A-settings base, W2 vs B1 | +0.123 | -0.100 to +0.354 | 0.223 |
| nflverse readings, W1 vs B1 (939 games) | +0.090 | -0.228 to +0.420 | 0.515 |
| nflverse readings, W2 vs B1 | +0.039 | -0.241 to +0.339 | 0.732 |
| W1h history-adjusted vs B1 (unadjusted factors) | +0.133 | -0.155 to +0.402 | 0.274 |

Per season, W1 / W2 vs B1: 2022 +0.700 [+0.165, +1.194] / +0.605 [+0.110, +1.097]; 2023 -0.192 [-0.858, +0.302] / -0.255 [-0.771, +0.131]; 2024 -0.035 [-0.533, +0.461] / -0.120 [-0.524, +0.277]; 2025 +0.075 [-0.262, +0.470] / +0.196 [-0.171, +0.638].

2026 weeks 2-12 (descriptive, frozen coefficients, weather from the same fetch): W1 vs B1 -0.514 [-0.972, -0.041], p 0.017; W2 vs B1 -0.393 [-0.649, -0.064], p 0.004. Per target W1: comp -0.047, int -0.093, ypc -1.845, ypr -0.073. Weeks 14-18 of 2026 were not touched.

## Notes
- The 2026 window here is weeks 2-12 as registered. Will's later instruction to test weeks 1-14 instead of 14-18 was not applied to this run: the cache and weather fetch end at week 12, and the primary test is on 2022-2025.

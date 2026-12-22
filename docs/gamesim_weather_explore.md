# Weather terms: explore stage (2017-2021), run 2026-12-17

Pre-registration: `docs/gamesim_weather_preregistration.md` (Amendments 1 and 2). Inputs: Open-Meteo temperature and wind from `data/weather/game_temp.csv` (fetched in Actions; its wind matches `game_wind.csv` exactly on the 1,718 games both hold), nflverse cache `data_snapshots/nflverse_cache_2026-12-10`. Files: `data/backtests/gamesim_weather_source.json`, `data/backtests/gamesim_weather_explore.json` (all frozen coefficients). Everything below is **in-sample on the explore seasons** and descriptive; it is not a test. The confirm run (2022-2025, once) has not been run.

## Source check (non-outcome), 2017-2021 outdoor games where Open-Meteo and nflverse both have a reading (n = 904)
| Variable | Correlation | Mean difference (Open-Meteo - nflverse) | Slope of Open-Meteo on nflverse |
|---|---|---|---|
| Wind (knots) | 0.706 | +0.22 | 0.609 |
| Temperature (°F) | 0.973 | -0.67 | 0.963 |

## Sample
Explore games kept with Open-Meteo weather: 1,280 of 1,296 regular-season games (indoor games, plus outdoor non-neutral games with both readings). With nflverse readings: 1,252 of 1,296.

## Fitted coefficients (explore, frozen)
Order of each list: intercept, then the form's terms (F1: wind per 10 kn, temperature per 10°F from 60°F, indoor; F2: wind S-curve, cold S-curve, indoor). Scale: logit for comp and int, log yards for ypc and ypr. Full set including the nflverse, Part A-settings and history-adjusted variants is in the JSON.
| Arm | comp | int | ypc | ypr |
|---|---|---|---|---|
| B1 | -0.0058 | 0.0103 | -0.0251 | -0.0293 |
| W1 | 0.0712, -0.1120, 0.0256, -0.0525 | 0.0449, -0.0271, 0.0069, -0.0752 | 0.0008, -0.0451, 0.0048, -0.0075 | -0.0282, -0.0002, -0.0108, -0.0102 |
| W2 | 0.0455, -0.5357, -0.2501, -0.0268 | 0.0450, -0.5430, 0.0800, -0.0752 | -0.0156, -0.2130, -0.0426, 0.0089 | -0.0352, 0.0049, 0.0738, -0.0031 |

## In-sample change in loss vs B1 (mean over comp, int, ypc, ypr; negative = lower loss; season-week cluster bootstrap, 4,000 resamples, interval at the first Holm step)
| Arm | Mean % change | Interval | comp | int | ypc | ypr |
|---|---|---|---|---|---|---|
| W1 | -0.338 | -0.579 to -0.098 | -0.053 | -0.008 | -0.979 | -0.312 |
| W2 | -0.284 | -0.498 to -0.059 | -0.053 | -0.019 | -0.876 | -0.187 |

## Power (pre-registered)
- Smallest mean percent change detectable at the confirm sample (68 season-weeks) with 80% power at the first Holm step, from the explore standard error: W1 0.361%, W2 0.330%. The explore standard error uses in-sample coefficients, so this is a rough guide.
- Planted-effect check (explore team-games, 200 repetitions per size, fit 2017-2019, scored 2020-2021, planted decrease per 10 kn of wind and per 10°F below 60°F on all four targets): share passing P1 is 0.99 at 0.01, 1.00 at 0.02, 1.00 at 0.05.

## Not yet run
Confirm (P1, P2, descriptive arms, 2026 weeks 2-12). It stays behind Will's go.

# Test N: new prop markets on 2024-2025

Pre-registration: docs/engine_newmarkets_preregistration.md. Written by `scripts/engine_test_new.py`.
Code at commit `20eb9aea74`; frozen files match: True. 4,000 runs per game. Outcomes only: no price was read.
Lower scores are better; a negative difference favours the engine. Holm over 10 tests at 0.05. p: week-clustered bootstrap.

| Engine | Market | Rows | Score | Engine | Baseline (which) | Engine minus baseline (95% interval) | p | Holm level | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| Engine A-1.0 (events-0.1) | anytime TD | 5,982 | log loss | 0.5704 | 0.5785 (E5) | -0.0082 (-0.0126 to -0.0036) | 0.0004 | 0.0125 | **PASS** |
| Engine A-1.0 (events-0.1) | passing TDs | 1,115 | CRPS | 0.5997 | 0.6339 (BS) | -0.0342 (-0.0489 to -0.0195) | 0.0002 | 0.0050 | **PASS** |
| Engine A-1.0 (events-0.1) | interceptions thrown | 1,115 | CRPS | 0.3876 | 0.3993 (B5) | -0.0117 (-0.0196 to -0.0032) | 0.0068 | 0.0167 | **PASS** |
| Engine A-1.0 (events-0.1) | longest reception | 4,637 | CRPS | 6.7476 | 6.8902 (E3) | -0.1425 (-0.1807 to -0.1055) | 0.0002 | 0.0056 | **PASS** |
| Engine A-1.0 (events-0.1) | longest rush | 2,059 | CRPS | 5.6165 | 5.6956 (E5) | -0.0791 (-0.1438 to -0.0147) | 0.0138 | 0.0500 | **PASS** |
| Engine A-1.0 (events-0.1) | longest completion | 1,115 | CRPS | 8.1308 | 8.7328 (E5) | -0.6020 (-0.8977 to -0.2972) | 0.0002 | 0.0063 | **PASS** |
| Engine A-1.0 (events-0.1) | passing + rushing yards | 1,115 | CRPS | 46.5066 | 50.7398 (E3) | -4.2332 (-6.6165 to -1.8415) | 0.0002 | 0.0071 | **PASS** |
| Engine A-1.0 (events-0.1) | rushing + receiving yards | 5,659 | CRPS | 18.4030 | 18.8338 (E3) | -0.4308 (-0.5848 to -0.2782) | 0.0002 | 0.0083 | **PASS** |
| Engine B-1.1 | passing + rushing yards | 316 | CRPS | 45.2437 | 52.9909 (B3) | -7.7471 (-10.9823 to -4.6660) | 0.0002 | 0.0100 | **PASS** |
| Engine B-1.1 | rushing + receiving yards | 714 | CRPS | 22.6154 | 23.3086 (E3) | -0.6932 (-1.2221 to -0.1688) | 0.0100 | 0.0250 | **PASS** |

PASS: Holm rejects and the engine's score is lower. WORSE: Holm rejects and it is higher. NOT SHOWN: neither.

## Reported, not tested

| Engine | Market | Difference 2024 | Difference 2025 | Mean forecast | Mean actual | Central 50% / 80% / 90% covers |
|---|---|---|---|---|---|---|
| Engine A-1.0 (events-0.1) | anytime TD | -0.0100 | -0.0063 | 0.344 | 0.348 | not for a yes/no market |
| Engine A-1.0 (events-0.1) | passing TDs | -0.0279 | -0.0406 | 1.363 | 1.374 | 72.9% / 93.7% / 98.1% |
| Engine A-1.0 (events-0.1) | interceptions thrown | -0.0093 | -0.0142 | 0.624 | 0.610 | 85.1% / 96.0% / 97.7% |
| Engine A-1.0 (events-0.1) | longest reception | -0.1449 | -0.1400 | 18.342 | 18.012 | 54.5% / 86.4% / 94.0% |
| Engine A-1.0 (events-0.1) | longest rush | -0.0634 | -0.0946 | 15.010 | 14.346 | 51.9% / 79.7% / 90.5% |
| Engine A-1.0 (events-0.1) | longest completion | -0.5257 | -0.6801 | 35.198 | 34.358 | 57.1% / 85.2% / 92.8% |
| Engine A-1.0 (events-0.1) | passing + rushing yards | -3.9211 | -4.5527 | 227.594 | 224.404 | 53.4% / 80.3% / 87.6% |
| Engine A-1.0 (events-0.1) | rushing + receiving yards | -0.5077 | -0.3535 | 51.865 | 50.344 | 52.7% / 83.3% / 92.1% |
| Engine B-1.1 | passing + rushing yards | -9.2159 | -6.2021 | 243.786 | 231.918 | 54.4% / 83.9% / 93.0% |
| Engine B-1.1 | rushing + receiving yards | -0.2179 | -1.2279 | 81.257 | 79.548 | 51.7% / 81.9% / 91.0% |

Anytime TD: engine's average probability 27.7%, baseline's 27.4%, actual 28.5%. Brier score 0.1927 against 0.1960. 2 or more TDs: engine 5.6%, actual 5.4%.

| Engine's probability | Rows | Engine average | Actual |
|---|---|---|---|
| 0% to 10% | 59 | 7.5% | 11.9% |
| 10% to 20% | 1,484 | 16.2% | 16.0% |
| 20% to 30% | 2,235 | 24.9% | 25.6% |
| 30% to 40% | 1,447 | 34.4% | 36.7% |
| 40% to 50% | 567 | 44.3% | 46.4% |
| 50% to 60% | 171 | 53.8% | 49.1% |
| 60% to 100% | 19 | 62.4% | 57.9% |

Anytime TD by position (rows, engine minus baseline): QB 323, +0.0065; RB 1,815, -0.0156; WR 2,766, -0.0064; TE 1,078, -0.0045.

## Checks after the run (added 2026-12-22; descriptive, the verdicts above stand as registered)
- A second fresh reviewer recomputed counts, means, differences and Holm from `data/backtests/engine_test_new_rows.csv.gz`
  with its own code: the same 10 verdicts. It compared every outcome with nflverse: 3 of 1,115 longest completions differ
  (plays with a lateral).
- **"Baseline" does not always mean the player's own history.** For anytime TD, longest rush and longest completion
  (E5) and interceptions (B5) the baseline chosen on 2022-2023 is an average over players of the same position and usage
  level. None is a sportsbook price.
- **Quarterback markets split by who threw first (a split chosen after seeing the result).** Engine minus baseline,
  with a week-resampled 95% interval; negative favours the engine.

| Engine | Market | Threw the team's first pass (rows) | Did not (rows) |
|---|---|---|---|
| A | passing TDs | -0.004 (-0.017 to +0.009), 1,011 | -0.330 (-0.427 to -0.220), 104 |
| A | interceptions thrown | +0.000 (-0.009 to +0.010), 1,011 | -0.128 (-0.171 to -0.082), 104 |
| A | longest completion | +0.083 (-0.086 to +0.254), 1,011 | -7.258 (-9.237 to -5.113), 104 |
| A | passing + rushing yards | +1.684 (+0.064 to +3.335), 1,011 | -61.759 (-77.281 to -44.465), 104 |
| B-1.1 | passing + rushing yards | -5.773 (-8.307 to -3.322), 297 | -38.604 (-64.276 to -14.755), 19 |

  Engine A's passes in those four markets come from the rows of players who did not throw first. The engines are given
  the game-day active list and the quarterback depth chart and the baselines are not; whether that is the reason was not
  tested. The same split was not made for other positions.
- The random seed used (as in the trackers' forecasts) is the same for every game of a season.

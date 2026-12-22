# Home-field constant refit: Test B result (run once)

Pre-registration: docs/gamesim_hfa_refit_preregistration.md (with Amendment 1). Constants: data/backtests/gamesim_hfa_recent.json, frozen before this run.

Non-neutral games, 2022-2025 weeks 2-18, n = 1002. Loss = squared error of the fair margin against the result; difference = h_new minus h_old (negative = refit better).

- Mean loss difference **+0.537**, 95% interval -0.498 to +1.580 (10,000 week-cluster resamples). Two-sided bootstrap p = 0.315. Reading: **indistinguishable**.
- Mean error (result minus fair margin): h_old -0.284, h_new -0.198; mean shift in fair margin (new minus old) -0.086 points.
- h_old 0.0452; h by season: 2022 0.0420, 2023 0.0410, 2024 0.0434, 2025 0.0490

| Season | Games | Mean loss diff | Mean error old | Mean error new |
|---|---|---|---|---|
| 2022 | 249 | +2.334 | -0.145 | +0.029 |
| 2023 | 251 | +0.431 | +0.491 | +0.709 |
| 2024 | 252 | +0.147 | -1.043 | -0.918 |
| 2025 | 250 | -0.751 | -0.437 | -0.610 |

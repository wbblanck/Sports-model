# Power analysis for the opening-line test (no game data used)

Assumptions: normal approximation, one-sided, week clustering ignored. sd(margin residual) 12.17, sd(total residual) 12.74, T2 residual/x ratio 0.917. Held-out n = 190 games, 2025 n = 242.

## Minimum true coefficient detected with 80% power

| test | sd(sim-open) | n | alpha 0.05/6 | alpha 0.05 |
|---|---|---|---|---|
| O1 spread | 3.5 | 190 | 0.82 | 0.63 |
| O1 total | 3.5 | 190 | 0.85 | 0.66 |
| O1 spread | 4.5 | 190 | 0.64 | 0.49 |
| O1 total | 4.5 | 190 | 0.66 | 0.51 |
| O2 (spread and total) | any | 190 | 0.22 | 0.17 |
| O1 spread | 3.5 | 242 | 0.72 | 0.56 |
| O1 total | 3.5 | 242 | 0.76 | 0.58 |
| O1 spread | 4.5 | 242 | 0.56 | 0.43 |
| O1 total | 4.5 | 242 | 0.59 | 0.45 |
| O2 (spread and total) | any | 242 | 0.19 | 0.15 |

## Power for a stated true coefficient (held-out n = 80)

| true b | O1 spread (sd_x 3.5) | O2 |
|---|---|---|
| 0.1 | 0.02 | 0.19 |
| 0.2 | 0.05 | 0.73 |
| 0.3 | 0.11 | 0.98 |
| 0.5 | 0.34 | 1.00 |
| 1.0 | 0.94 | 1.00 |

## O3 betting at -110: power for a stated true cover rate (break-even 52.38%)

| bets | cover 55% | cover 57% | cover 60% | min cover for 80% power (alpha 0.05/6) |
|---|---|---|---|---|
| 30 | 0.02 | 0.03 | 0.06 | 81.9% |
| 56 | 0.02 | 0.04 | 0.10 | 74.0% |
| 80 | 0.03 | 0.06 | 0.15 | 70.5% |
| 170 | 0.04 | 0.12 | 0.34 | 64.8% |

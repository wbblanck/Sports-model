# Combined calibration (bundle): fit results, 2026-12-10 (descriptive; the held-out verdict is still to come)

Pre-registration: `docs/gamesim_bundle_preregistration.md` (amendment 1). Scripts: `scripts/gamesim_cell_fit.py`, `scripts/gamesim_cell_fd_diag.py`. Every number below is from the committed JSON files in `data/backtests/` (`gamesim_cell_split.json`, `gamesim_cell_final.json`, `gamesim_cell_fd_diag.json`), 100,000 league-average games per row (the first-down diagnostic uses 40,000).

## Split-sample check (fit on 2025 only, look at 2026 weeks 1-12)
Gap = engine minus real, 2026 weeks 1-12 (the cells and clock were not fit on these weeks; the clock for both rows is fit to 2025 snaps per game):

| configuration | points per team | touchdowns per game | snaps per game | drives reaching the 10 |
|---|---|---|---|---|
| step C (far only), clock refit to 2025 | -1.591 | -0.468 | -3.05 | -0.409 |
| bundle (far + pshift + fumble + 23 cells (2025 only)), clock 1.0873 | -1.532 | -0.467 | -3.11 | -0.438 |

By the declared rule the bundle's points gap is smaller, so the cell part stays. The difference is 0.06 points per team; I would not call that a gain. (The sim's own noise at 100,000 games is about 0.02; the real-games noise is far larger.)

## Final fit (2025 + 2026 weeks 1-12, in-sample, descriptive)
Clock multiplier 1.0764 (step C: 1.0722). 29 of 48 cells had 300+ real snaps and were calibrated; multipliers ranged 0.83-1.11. (The split fit on 2025 alone calibrated 23 cells.)

| sample | points per team (real) | step C | bundle | touchdowns (real) | step C | bundle | drives reaching 10 (real) | step C | bundle |
|---|---|---|---|---|---|---|---|---|---|
| 2025 | 23.013 | 21.831 | 21.816 | 5.129 | 4.689 | 4.672 | 4.224 | 3.979 | 3.928 |
| 2026 wk 1-12 | 23.106 | 21.748 | 21.755 | 5.095 | 4.676 | 4.663 | 4.330 | 3.964 | 3.920 |

**The bundle and step C are the same engine in practice.** Fitting every situation's mean yards to real moved scoring by 0.01 points per team. Real-vs-engine points gap stays about -1.2 (2025) and -1.35 (2026).

## Why: mean yards were already right (first-down diagnostic, descriptive)
After the cell fit, mean yards per snap match real in every calibrated cell, and the overall first-down share per non-sack snap is 0.3053 engine vs 0.3028 real. The engine is, if anything, too generous on conversions in some mid-field situations: second and 4-7 to go (cells 17-19) first-down share 0.351/0.386/0.372 real vs 0.387/0.422/0.418 engine; third and 3 or fewer from the 31-60 and 61-99 bands (cells 26-27) 0.640/0.633 real vs 0.685/0.678 engine. So the scoring shortfall is not "the offense gains too few yards or first downs per snap". It is somewhere else: how drives end (punts, turnovers, penalties, kicks), the spread of yardage rather than its mean, or field-position effects outside these cells. The engine reaches the 10-yard line on 7% fewer drives despite equal or higher first-down rates.

## What this means
- The "many small gains" test of this particular idea came back about zero: calibrating yards by situation is a small correction and does not move the score. That is a result about this piece, not a verdict on the approach; other pieces (drive endings, yard spread) have not been tried.
- Nothing here is held-out. The one verdict that counts is bundle vs step C on 2026 weeks 14-18 on or after 2027-01-13, and given the above I expect "indistinguishable". Configuration for that check: bundle = `gamesim_rules_2025_26_bundle.json` + `gamesim_cell_2025_26.json` + `gamesim_fix_2025_26.json` (far, pshift, fumble on).
- Engine still not usable for totals or spreads.
- Candidates if Will wants to continue (each would need its own pre-registration): where drives end by field position (punt, turnover, kick, penalty) real vs engine; yard-gain spread (variance) by situation; the over-conversion in cells above.

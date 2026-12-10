# FTN flags, T1 replication on 2026: Pre-registration (2026-12-04)

Requested by Will (2026-12-04). Follows `docs/ftn_flags_preregistration.md`, whose confirm run on 2024-2025 gave **T1 PASS** (`pass_int`, interception-worthy
rate IW, c = -0.25) with a sign **opposite to the stated idea**: QBs with a higher interception-worthy rate had *fewer* interceptions than projected.
The 2024-2025 seasons are spent for this question. This document tests the one surviving finding on a season not yet seen. Committed with its code
(`scripts/ftn_flags_replicate.py`, `tests/test_ftn_flags_replicate.py`) **before any 2026 flag value or any 2026 outcome is read for this question**.
Before this commit, only 2026 row counts and null counts of FTN (in the package review) were looked at. Tests use synthetic data only.
Nothing here changes any live tracker or rule, and no engine is touched.

## One test
- **Market and rows:** `pass_int`, QBs with `pass_att` usage >= 20 and at least 3 earlier games, 2026 regular-season weeks 1-18, exactly as T1.
- **Frozen model (from the 2022-2023 training fit, nothing refitted):** `proj = usage x team_factor^0.0 x opp_factor^0.25`,
  `adjusted = proj x IW^-0.25`. The IW factor is built by the same code and recipe as before (half-life 4 games, previous season's league rate,
  shrunk as (n x ratio + 4) / (n + 4), clipped to [0.5, 2]); 2026 uses the 2025 league rate; history is 2022-2025.
  The script copies these constants and a test checks they still equal `data/backtests/ftn_flags.json`.
- **Statistic:** mean of (adjusted - actual)^2 minus (proj - actual)^2 over the rows; week-clustered bootstrap (18 week clusters, 4,000 resamples,
  seed 7); two-sided percentile p-value.
- **Pass:** difference below 0 **and** p < 0.05. A single test, so no Holm. **Fail:** otherwise.
  **Inconclusive:** fewer than 400 rows or fewer than 15 weeks of rows; then it is reported as such and not counted as pass or fail.
- Direction is not re-tested against the idea; the wrong-way sign stays on record as an unexplained finding either way.
- Descriptive only: MAE both ways, the projection's mean (actual - projection), the difference in weeks 1-9 and 10-18, the correlation of log IW with the
  projection's residual (it was -0.102 on the 2022-2023 training seasons).

## Not before week 18
Run once, after 2026 week 18 is in nflverse player stats, play-by-play and FTN. Interim looks at weeks 1-17 would be descriptive at best and are not made.
`python scripts/ftn_flags_replicate.py --check` prints readiness (last week present in each source, FTN games per week; it reads counts only, no flag value
and no outcome). The real run refuses unless week 18 is in all three sources and every week 1-18 has at least 10 FTN games, and refuses to overwrite an
earlier result. Output: `data/backtests/ftn_flags_replication.json` and `docs/ftn_flags_replication_report.md`.

## Power (computed from the 2024-2025 interval, so optimistic)
The 2024-2025 difference was -0.0086 with 95% interval -0.0142 to -0.0030 (36 weeks), which implies a standard error of about 0.0028; one season of 18 weeks
is about 0.0040 (assuming equal weeks and rows per week). Power at the 0.05 two-sided level, by true size of the gain:

| True difference | -0.0086 (as found) | -0.0065 | -0.0043 (half) | -0.0022 (quarter) |
|---|---|---|---|---|
| Power | 0.57 | 0.36 | 0.19 | 0.08 |

A found effect is usually larger than the true one (selection), so the real power is probably lower than the first column. **A fail on one season is weak
evidence against the effect.** It is registered as one season because 2026 is the only unseen season; 2027
would be the next. If 2026 is inconclusive or fails, the finding stays "passed once, wrong sign, unreplicated", and no betting use follows.

## Data caveats
- nflverse and FTN files are revised after release; 2022-2025 flag history is read when the run happens, and the row count and FTN games per week are saved
  with the result. A material revision is reported, not corrected.
- 2026 lines, prices and schedules are not used. A pass means only that the process flag makes the projection more accurate; any betting use needs its own pre-registration.

## Known answers first (tests/test_ftn_flags_replicate.py)
Frozen constants equal the stored training result; planted signal (outcomes follow the adjusted projection) passes and pure noise fails; other seasons and
weeks after 18 are ignored; fewer than 400 rows is inconclusive; the guard refuses with data through week 12 or 17, accepts a full season, and refuses when a week has too few FTN games.

## Note (2026-12-10)
`docs/ftn_flags_t1_diagnosis.md` (exploratory, 2022-2023 only) finds the T1 pass is probably explained by a baseline that over-reacts to recent interceptions, not by flag information. This document's rules are unchanged; a proposed extra arm is awaiting Will.

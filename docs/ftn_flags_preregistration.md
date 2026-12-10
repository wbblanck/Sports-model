# FTN charting flags vs player-prop projections: Pre-registration (2026-12-04)

Requested by Will (2026-12-04), from the R-package data review (`/mnt/project-files/research/r_football_packages_data_review_2026-12-04.md`,
section 5.1). Committed with its code (`src/nflbet/props/ftn_flags.py`, `scripts/ftn_flags_eval.py`, `tests/test_ftn_flags.py`)
**before any FTN flag value or any outcome of the seasons below is read for this question**. Before this commit only the
nflverse FTN dictionary, column names and types (`Boolean` flags), and 2026 row counts and null counts (in the package review) were
looked at; no flag value of 2022-2025 was read. Tests use synthetic data only. Nothing here changes any live tracker or rule.

## Why
The current projection (`nflbet.props.player_proj`) sees past yards, receptions, completions and interceptions, but not *how*
they happened. FTN flags separate outcome from process: whether a quarterback's throws were interception-worthy or catchable,
whether a receiver's targets were dropped. If process carries information beyond past outcomes, adding it should make the
projection more accurate. Candidates left out on purpose: FantasyPros weekly ranks (terms of use unread) and injury practice
status (no timestamp, so no honest point-in-time history).

## Data
- nflverse `load_ftn_charting` (FTN Data via nflverse, CC-BY-SA 4.0; credit FTN Data via nflverse), 2022 on, joined to pbp on
  `(game_id, play_id)`.
- **Pass attempts:** pbp plays with `season_type == REG`, `pass == 1`, `pass_attempt == 1`, no spike, no kneel, and an FTN row.
  A play with no FTN row (or a null flag) is skipped on both sides of every rate.
- **Flags used (Boolean):** `is_interception_worthy`, `is_catchable_ball`, `is_drop`, `is_created_reception`. Nothing else from the file.
- Results graded from nflverse player stats as the repo does (`STAT` in `props/core.py`). Player stats and closing lines of 2021 are
  loaded for usage history only: no 2021 row is trained or confirmed on.

## Factors (pre-game only)
From a unit's strictly earlier regular-season games (any season from 2022), weighted with half-life 4 games (the projection's),
divided by the league rate (pooled numerator / denominator) of the **previous season**, shrunk toward 1 as
(n x ratio + 4) / (n + 4) with n = earlier games with data, clipped to [0.5, 2]. 2022 is burn-in for history (its league rate is its own).
- **IW (QB):** interception-worthy throws per attempt.
- **CB (team):** catchable balls per attempt, all of the team's passers.
- **DR (receiver):** drops per target.
- **CR (receiver):** created receptions per reception (descriptive only).

## Model
`adjusted = proj x F1^c x F2^d`. `proj` is the current projection with (a, b) fitted per market on the training seasons as now.
(c, d) per test from the grid {-1.5, -1.25, ..., 1.5}^2 minimizing squared error on the training seasons with (a, b) fixed
(ties: smaller |c| + |d|). c = d = 0 is the current model. A test with no second factor has F2 = 1, so d = 0.

## Tests (family of 4; Holm at 0.05)
| Test | Market | Rows | F1 | F2 |
|---|---|---|---|---|
| T1 | `pass_int` | QBs with pass_att usage >= 20 | IW | none |
| T2 | `pass_cmp` | same QBs | CB | none |
| T3 | `rec` | WR, TE, RB with rec usage >= 2 | CB (team) | DR |
| T4 | `rec_yds` | WR, TE, RB with rec_yds usage >= 20 | CB (team) | DR |
Usage is the projection's weighted mean over earlier games; minimum 3 earlier games as in the projection.
Metric: on confirm rows, mean of (adjusted - actual)^2 minus (current - actual)^2; week-clustered bootstrap (season-week clusters,
4,000 resamples, seed 7); p = two-sided percentile-bootstrap p-value; Holm step-down over the 4 tests at 0.05.
A test **passes** if (c, d) != (0, 0) on training, the mean difference is below 0, and Holm rejects. Squared error is the metric
because the projection is a mean.
Descriptive only: MAE both ways, the current projection's mean (actual - projection), the difference by confirm season,
the correlation of log F1, log F2 and log CR with the projection's residual on the **training** seasons (a factor with no
correlation to the residual cannot help), and whether signs match the idea (higher IW: more interceptions; higher CB or lower DR:
more receptions).

## Seasons (Will chose, 2026-12-04)
- **Burn-in and power analysis: 2022.** **Train (fit a, b, c, d): 2022, 2023** (2022 factors start with no history and shrink to 1).
  **Confirm once: 2024, 2025 pooled.** 2026 is not touched (kept for a later price test).
- Caveat stated plainly: 2024-2025 are the repo's explored seasons for other prop questions, though never used for FTN flags, and
  no engine is touched here (`docs/engine_preregistration.md` keeps its own 2024-2025 test; nothing from this test is carried into an engine).

## Power analysis (step 1, before training or confirm data are read)
`python scripts/ftn_flags_eval.py --power`, on 2022 weeks 5+ only (14 week clusters). For each test, factor (F1, and F2 where it exists)
and a range of true c: plant outcomes `proj x F^c + permuted 2022 residuals` (the permutation breaks any real link between the
factor and the outcome, so only the size of the residuals is read), take the squared-error gain of the true model, scale its
week-clustered standard error to the 36 confirm weeks. Power = P(z > 2.50), the Holm first-step level 0.05 / 4 two-sided. Optimistic:
it assumes c is known. Appended to this file as a dated addendum; it changes no rule. Low power is reported, and the test still runs once.

## Known answers first (tests/test_ftn_flags.py, run before real data)
- Hand case: with a league rate of 0.05, a QB with 2 interception-worthy throws on 40 attempts has ratio 1.0 and factor 1.0; with 4 on 40
  (0.10) the ratio is 2.0 and, with n = 1, the factor is (1 x 2.0 + 4) / (1 + 4) = 1.2. A unit's first game has factor 1, n = 0.
- Clipping at 2; a season's league rate comes from the previous season.
- Point in time: changing a game's own count leaves its factors unchanged.
- Spikes, postseason, non-pass plays and plays without an FTN row (or with a null flag) are dropped; per-unit counts match a hand case.
- A unit with no game record gets factor 1.
- Planted signal: outcomes = proj x F1^1 + noise, the fit picks c in [0.75, 1.25]. Pure noise: |c|, |d| <= 0.5.
- Row builder wiring on a synthetic league: the four tests get rows with factors, none before 2022, no second factor for QB tests.
- Holm and bootstrap p-value hand cases.

## Use
A pass only means FTN process flags make projections more accurate. Any betting use needs its own pre-registration against prices
on a season not yet seen (the remaining 2026 weeks or 2027). "Nothing passes" is a valid result. In-season use would also depend on
the FTN release landing before kickoff (it updates about every six hours; its release timestamp was 2026-12-02 01:00 EST on
2026-12-04; not checked against kickoff times). This adds no pick list.

## Addendum 1 (2026-12-04): power analysis on 2022 weeks 5+, before training or confirm data were read
`python scripts/ftn_flags_eval.py --power` -> `data/backtests/ftn_flags_power.json`. The first attempt stopped at the pbp-FTN join
(play id types differed: pbp float, FTN integer) before any flag value was used; fixed in the next commit, no rule changed.
14 week clusters (2022 weeks 5-18), z = 2.498 (Holm first step 0.05 / 4, two-sided), scaled to 36 confirm weeks. Power by true c:

| Test | Factor | Rows | sd of log factor | c = -1 | c = -0.5 | c = -0.25 | c = 0.25 | c = 0.5 | c = 1 |
|---|---|---|---|---|---|---|---|---|---|
| T1 `pass_int` | IW | 374 | 0.223 | 0.71 | 0.15 | 0.04 | 0.04 | 0.13 | 0.65 |
| T2 `pass_cmp` | CB | 374 | 0.043 | 0.45 | 0.08 | 0.03 | 0.03 | 0.10 | 0.49 |
| T3 `rec` | CB | 1,817 | 0.040 | 0.58 | 0.12 | 0.04 | 0.03 | 0.13 | 0.52 |
| T3 `rec` | DR | 1,817 | 0.459 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |
| T4 `rec_yds` | CB | 1,810 | 0.041 | 0.47 | 0.08 | 0.03 | 0.03 | 0.09 | 0.44 |
| T4 `rec_yds` | DR | 1,810 | 0.462 | 1.00 | 1.00 | 1.00 | 0.99 | 1.00 | 1.00 |

Reading: the CB tests can reliably detect only large effects (|c| of about 1.5, power 0.73 to 0.92); CB barely varies between teams (sd of log 0.04),
so a small c moves projections too little to detect. T1 is better placed (IW varies more). DR power of 1.00 comes from DR's wide spread
(receivers with few targets have noisy, clipped factors), so even c = 0.25 shifts projections noticeably; it says nothing about whether the real
effect is that large. Optimistic as stated above (c known, 2022 history shallower than later). This changes no rule; every test still runs once.

## Result (2026-12-04, confirm run once on 2024-2025)
`python scripts/ftn_flags_eval.py` -> `data/backtests/ftn_flags.json`, `docs/ftn_flags_report.md`. Verdicts by the rules above:
**T1 PASS, T2 FAIL, T3 FAIL, T4 FAIL.**
- **T1 `pass_int` (IW):** fitted c = -0.25; MSE 0.7272 -> 0.7186, difference -0.0086 (95% interval -0.0142 to -0.0030), p = 0.003, Holm rejects. Both seasons improve (-0.0080, -0.0092).
  **The sign is opposite to the idea:** a QB with a higher interception-worthy rate had *fewer* interceptions than projected (correlation of log IW with the training residual -0.102). The pass rule does not require the sign (it was descriptive), so this is a pass by the registered rules and a failure of the stated idea. The cause is not known.
- **T2 `pass_cmp` (CB):** c = +0.25, difference +0.330 (worse; +0.083 to +0.590), p = 0.008. Holm "rejects" that the difference is zero, but in the wrong direction, so FAIL.
- **T3 `rec`:** the training fit chose c = d = 0 (no adjustment), so FAIL by rule; confirm difference exactly 0.
- **T4 `rec_yds`:** c = +0.25, d = 0; difference +0.220 (-1.229 to +1.460), p = 0.74, FAIL.
Per the Use section, a pass only means the flag makes the projection more accurate; it is not a betting rule, and any betting use needs its own pre-registration on a season not yet seen.
The confirm seasons are spent for this question.

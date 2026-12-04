# Unused play-by-play columns vs player-prop projections: pre-registration (2026-12-04)

Requested by Will (2026-12-04): tests on the play-by-play column groups the repo does not use yet (tempo, pass/run detail, environment).
Will approved the draft on 2026-12-04 ("Yes to all"): the three groups, train 2019-2021 / confirm once on 2022-2023, and coach changes added.
Committed with its code (`src/nflbet/props/pbp_columns.py`, `scripts/pbp_columns_eval.py`, `tests/test_pbp_columns.py`) **before any
value of these columns or any outcome of the seasons below is read for this question.** Before this commit only column names (a 2025
listing) were looked at. Nothing here changes a live tracker or rule. Same design as `docs/pressure_preregistration.md`.

## Why
`nflbet.props.player_proj` projects from a player's past usage and a defense's past yards allowed. It does not see how fast a team
plays, how deep it throws, where it runs, what surface it plays on or whether the head coach is new. If any of these carries information
beyond what the projection already holds, adding it should make projections more accurate.

## What is tested: four groups, twelve tests
Rate factors (groups T and P) use the pressure recipe: team rate over strictly earlier games (any season), exponentially weighted with
half-life 4 games, divided by the league rate of the previous season (the first season in the frame uses its own), shrunk toward 1 as
(n x ratio + 4) / (n + 4), clipped to [0.5, 2]. Q is the player's own team on offense; D is the opponent's defense (how teams played
against it). Regular season only. A team-game with no qualifying rows is missing (factor 1).

| Group | Source columns | Factor | Tests (market) |
|---|---|---|---|
| T tempo | pbp `no_huddle`, `down`, `qtr`, `score_differential`, `play_type` | no-huddle share of neutral snaps (pass or run plays, downs 1-3, quarters 1-3, score within 8) | `pass_yds`, `rush_yds`, `rec_yds` |
| P pass/run detail | pbp `pass_length`, `run_location`, `qb_scramble`, `play_type` | deep share of passes with a recorded `pass_length`; outside share (`run_location` left or right) of non-scramble runs with a recorded location | `pass_yds` (deep), `rec_yds` (deep), `rush_yds` (outside) |
| E environment | schedule `surface` | turf indicator X = 1 if `surface` is recorded and is not grass (`grass`, `dessograss`); null surface counts as 0 and the count is reported | `pass_yds`, `rush_yds`, `rec_yds` |
| C coach | schedule `home_coach`, `away_coach` | X = 1 if the team's head coach had fewer than 8 earlier regular-season games with that team (counted from 2016, any season; interim coaches count as new), else 0 | `pass_yds`, `rush_yds`, `rec_yds` |

Will's "tenth test" is group C. It is tested on the same three markets, so the family is 12 tests (3 + 3 + 3 + 3), not 10.
Not tested, scope choice only: yards after catch, air yards, QB hits, shotgun, play clock, any coach statistic other than tenure.

## Model
T and P: `adjusted = proj x D^c x Q^d`. E and C: `adjusted = proj x exp(e x X)`. `proj` is the current projection with (a, b) fitted on the
training seasons for that market's rows. (c, d) per test on {-1.5, -1.25, ..., 1.5}^2, e on {-0.30, -0.25, ..., 0.30}, minimizing squared
error on the training seasons with (a, b) fixed (ties: smaller |c| + |d| or |e|, then smaller c, d). c = d = e = 0 is the current model.

## Rows
Regular season; projection's 3-game minimum. `pass_yds`: QBs with `pass_yds` usage >= 150; `rush_yds`: RBs (including FBs) with `rush_yds` usage >= 25;
`rec_yds`: WRs and TEs with `rec_yds` usage >= 25. Usage is the projection's weighted mean of the player's own earlier games. The floors
are my choice made before any data was read, set near the smallest yardage lines books post.

## Seasons
- **Power analysis only: 2018** (weeks 5+). Frame for rate factors: 2018-2023; coach counts use schedules from 2016.
- **Train (fit a, b, c, d, e): 2019, 2020, 2021.** **Confirm once: 2022, 2023.** Never used for this question. 2024-2026 are not touched
  (prop rules and engine test seasons; nothing tuned on them may be carried into an engine).
- No separate exploration stage: every (c, d, e) is fitted on training and judged once.

## Test (family of 12; Holm at 0.05)
On confirm rows: mean of (adjusted - actual)^2 minus (current - actual)^2, week-clustered bootstrap (season-week clusters, 4,000
resamples, seed 7); p = two-sided percentile-bootstrap p-value. Holm step-down over all 12 at 0.05 (`nflbet.props.pressure.holm`). A test
**passes** if the training fit is not all zero, the mean difference is below 0, and Holm rejects. Squared error because the projection is a mean.
Descriptive only: MAE both ways, the current projection's mean (actual - projection), spread of each factor (log D, log Q), results by confirm
season, rows with X = 1 (groups E and C), and whether signs match the idea (faster tempo, more deep passes, more outside runs, turf: more yards).

## Power analysis (step 1, before training or confirm data are read)
As in the pressure test, on 2018 weeks 5+ with outcomes `proj x factor^c + permuted residuals` (or `proj x exp(e x X)` + permuted residuals); power =
P(z > z for 0.05 / 12, two-sided), standard error scaled to the 36 confirm weeks. Planted c in {+-0.25, 0.5, 0.75, 1.0, 1.5}; planted e in
{+-0.05, 0.1, 0.2, 0.3}. Reported per test as a dated addendum. A test with power under 0.5 at every c (or e) up to 0.5 (0.1) is labeled
**underpowered** before the confirm data are read, and a FAIL there is read as "cannot tell". Group C has few coach-change rows each season, so
underpowered is likely and is not a reason to drop it.

## Known answers first (`tests/test_pbp_columns.py`, run before real data)
- Hand cases on a toy play-by-play for each team-game rate (tempo, deep, outside): 4 of 10 neutral snaps in no-huddle, 2 of 10 deep, 3 of 10 outside runs;
  sacks and scrambles excluded; non-neutral snaps excluded.
- Turf indicator hand cases (`fieldturf`, `grass`, null); coach tenure hand case (7 earlier games = new, 8 = not new; a coach change mid-season).
- Point in time: changing a game's own plays leaves its factors unchanged.
- Planted signal: outcomes = proj x D^-1 + noise, the fit picks c in [-1.25, -0.75]; outcomes = proj x exp(0.2 X) + noise, the fit picks e in [0.15, 0.25];
  noise: |c|, |d|, |e| small.
- Holm and bootstrap p-value hand cases (existing in the pressure tests).

## Use
A pass only means the column makes that projection more accurate. Any betting use needs its own pre-registration on an unseen season (remaining 2026
weeks or 2027), against prices. "Nothing passes" is a valid result. In-season use also needs the columns to arrive before kickoff (2026 schedule
roof/surface fields were not checked; wind, temperature and referee are null from week 5 per the package audit).

## Addendum 1 (2026-12-04): power analysis on 2018, before training or confirm data were read
`python scripts/pbp_columns_eval.py --power` -> `data/backtests/pbp_columns_power.json`. 2018 weeks 5+; power at the Holm first-step level (0.05 / 12, two-sided), scaled to the 36 confirm weeks. Sanity: 32 teams in the play-by-play, no null surface in 2018, turf share of team-games 41%. Power at |c| = 0.5 (rate factors) and |e| = 0.1 (indicators):

| Test | Rows | SD of factor (log D or X) | Power at -/+ effect | Label |
|---|---|---|---|---|
| T:pass_yds | 329 | 0.370 | {'-0.5': 1.0, '0.5': 1.0} | adequate |
| T:rush_yds | 531 | 0.369 | {'-0.5': 0.97, '0.5': 0.99} | adequate |
| T:rec_yds | 1201 | 0.372 | {'-0.5': 1.0, '0.5': 1.0} | adequate |
| P:pass_yds | 329 | 0.103 | {'-0.5': 0.51, '0.5': 0.46} | adequate |
| P:rec_yds | 1201 | 0.101 | {'-0.5': 0.41, '0.5': 0.36} | underpowered |
| P:rush_yds | 531 | 0.099 | {'-0.5': 0.17, '0.5': 0.12} | underpowered |
| E:pass_yds | 329 | 0.497 | {'-0.1': 0.54, '0.1': 0.81} | adequate |
| E:rush_yds | 531 | 0.497 | {'-0.1': 0.2, '0.1': 0.42} | underpowered |
| E:rec_yds | 1201 | 0.493 | {'-0.1': 0.6, '0.1': 0.69} | adequate |
| C:pass_yds | 329 | 0.304 | {'-0.1': 0.12, '0.1': 0.24} | underpowered |
| C:rush_yds | 531 | 0.279 | {'-0.1': 0.03, '0.1': 0.05} | underpowered |
| C:rec_yds | 1201 | 0.297 | {'-0.1': 0.09, '0.1': 0.12} | underpowered |

Reading: tempo and the turf indicator on passing and receiving yards can detect small effects; the deep-pass share on receiving yards, the outside-run share on rushing yards, turf on rushing yards and all three coach tests are labeled underpowered, so a FAIL there means "cannot tell". Coach changes flag about 8-10% of 2018 rows. Two mechanical fixes were made while running this step, neither changing a rule: the neutral-snap filter on `down` failed on the float column (polars `is_in` trap) and was rewritten as a range; the toy test now uses a float `down`.

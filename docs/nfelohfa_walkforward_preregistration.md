# nfelohfa replicated out of time: pre-registration (2026-12-17)

Requested by Will (2026-12-17: "All of them", "Each test should have its own thread"; this is nfelo candidate test 12).
**Status: written before any outcome data were read for this test. Nothing below has been run.** The test runs only after Will says so.
Analysis only: no pick list, no betting claim. The idea comes from the nfelohfa review (`audit/nfelo_repos_review_2026-12-16/nfelohfa.md`, in the project files, not in this repo). That review found the published weights were fit on random 60/40 splits of all 1999-2026 games, so the published lift is in-sample.

## Question
If nfelohfa's method is re-implemented and **every fitted number is refit using only earlier seasons**, does its home-field estimate predict the next season's margins better than (H1) the plug value 2.5 it compares itself to, and (H2) its own base-only path without the feature adjustments?

## Licence and files
nfelohfa and nfeloqb have no licence file. Methods may be read, code may not be copied. Everything here is re-implemented from the written description of the method (review sections 2 and 3), not copied. No nfelo file is committed. `qb_elos.csv` (greerreNFL/nfeloqb) and `estimated_hfa.csv` (greerreNFL/nfelohfa) are read at run time into scratch and only aggregates are saved. Team codes OAK/SD/STL/LAR are mapped to ours before joining.

## The method being replicated (as read in the review; every value below is fixed now)
Rating in points: `(qbelo_pre + qb_adj - 1505) / 25` for each team, from `qb_elos.csv` (duplicate game ids: keep the last). Projection = `rating_home - rating_away + HFA`. Error = result minus projection.

**Base HFA path (league-wide, one value per week).** Weekly mean of `result - rating difference`, regular season, non-neutral, 2020 dropped. Four parameters: `level`, `level_weeks`, `reg_weeks`, `kick_in`. Until week index `kick_in x reg_weeks` the path sits at `level`; after that, each week an OLS trend fit of the previous `reg_weeks` weekly means (current week excluded) is blended into an EMA with weight `a = 2/(level_weeks+1)` scaled by `min(i/reg_weeks, 1)`; the path used for a week is lagged one more week; 2020 is 0.25, playoffs carry forward.
**Base parameter refit:** brute-force grid kick_in {.25,.5,.75,1}, level 2.15-2.60 step .05, level_weeks 1-20, reg_weeks 225-299, objective = MAE of the rating-point projection against the result on the training frame.

**Six game flags:** `home_bye`, `away_bye` (1 if the week is more than one week after the team's previous game; week 1 = 0); `home_time_advantage` (round of |kickoff - away team's optimal hour| - |kickoff - home team's optimal hour| in hours, optimal = 14:00 ET + time-zone offset, offsets ET 0, CT 1, MT 2, PT 3); `dif_surface` (1 if home and away teams' usual surface differ and the game is on the home team's usual surface); `div_game`; `week_1`.
**Combiner (Bliss):** per game, flag contribution `c_i = flag_i x weight_i` (a factor on the base). Positive group: `F_pos = 2 x (1 - prod(1 - min(c_i/2, 1)))`; negative group: `F_neg = 1 x (1 - prod(1 - min(|c_i|, 1)))`. `HFA = base x (1 + F_pos - F_neg)`. c_pos 2.0 and c_neg 1.0 are the published constants, not refit (their origin is undocumented).
**Weight refit:** weights bounded to [-1, 1], objective RMSE of the projection on the training frame, SLSQP (ftol 1e-9, maxiter 500) started at all weights 0.

Choices I had to make where the repository is silent (fixed now, listed so they can be challenged):
1. **Reduction of many fits to one weight vector** (undocumented in the repo): 200 random 60/40 splits of the training games (seed 20261217), SLSQP on the 60% each, all six flags always in, weights = median over the 200. (The repo's random hold-out of one flag per run is a scouting device and is left out.)
2. **Fit and score frame:** regular season, non-neutral, played, 2020 dropped, ratings present. (The repo fit on an unfiltered frame including playoffs, neutral sites and 2020; reported as variant V2.)
3. **Time zones:** by franchise and season. Offsets: ET: BUF MIA NE NYJ NYG PHI WAS BAL PIT CLE CIN DET IND JAX TB CAR ATL. CT: CHI GB MIN KC DAL HOU TEN NO and the Rams through 2015 (STL). MT: DEN ARI. PT: SF SEA LV/OAK LAC/SD and the Rams from 2016. Kickoff `gametime` is read as Eastern time; this is verified before use (known answer 3).
4. **Surface:** natural = grass, dessograss; every other value of nflverse `surface` = artificial; missing surface = flag 0. A team's usual surface = its most-played home surface that season (a schedule fact known before the season); a team-season with no home games takes the previous season's value only, never a later one. Any surface value outside the list `grass, dessograss, fieldturf, astroturf, sportturf, a_turf, matrixturf, astroplay` stops the run and is reported.
5. Games, schedule fields (`gametime`, `surface`, `div_game`, `result`, `location`, `game_type`) come from the frozen snapshot `schedules.parquet` (`/mnt/project-files/data_snapshots/nflverse_cache_2026-12-10/`, hashes in `SHA256SUMS.txt`). Only rows with season 2025 or earlier are read.

## Walk-forward design
Scored season S: every fitted number (base grid, weights) uses games with season < S only; the base path for weeks inside S uses only earlier weeks, as the method does. Expanding window starting 1999 (2020 dropped). Features are known before kickoff. **Nothing is tuned on any scored season.**

| Role | Seasons | Use |
|---|---|---|
| Training start | 1999 | |
| Exploration (scored) | 2017-2021 | Descriptive only; also the dry run of the code. Changes nothing in the rules |
| Confirm (scored) | 2022-2025 | Holm family below. Repeat look: see Disclosures |
| 2026 | none | Not read at all |

A fresh look (2026 regular season, weights fit through 2025) is declared now as descriptive only, run once after week 18 and after the held-out simulator check (on or after 2027-01-13); it is not in the family.

## Tests (confirm seasons 2022-2025, Holm family of 2, family alpha 0.05)
Loss = squared error of the projection (points^2), per game, paired.
- **H1:** (walk-forward full model) minus (same ratings + HFA 2.5). Pass: interval upper bound below 0 at the Holm level.
- **H2:** (walk-forward full model) minus (walk-forward base only, no flags). Same pass rule. This is the repository's claim that "all the lift is created by the adjustments".

Interval: percentile bootstrap, 10,000 resamples of whole season-week clusters, seed 20261217, using `engine.scoring.paired_bootstrap` (checked in known answer 1). p-value = share of resamples on the wrong side of 0, two-sided. Holm via `quant.stats.holm_levels`. Interval above 0 = worse; otherwise "indistinguishable". "Nothing survives" is a valid result.

**Descriptive (reported, never selected on):** MAE and RMSE for all three projections by season; the same on 2017-2021; pooled 2017-2025; the published `estimated_hfa.csv` values scored on the same games (in-sample weights, to show the in-sample versus out-of-time gap); loss versus the training-mean constant instead of 2.5; leave-one-flag-out; variants V1 (one SLSQP on all training games instead of the median of 200 splits) and V2 (unfiltered fit frame, as the repo did); fitted weights per fold versus published weights; per-season and per-flag consistency.

## Known answers first (all before any real-data fit is used)
1. **Planted signal / noise:** synthetic seasons with rating difference, a true HFA 2.0 + 1.0 x flag, noise SD 13. The refit weights recover the flag effect's sign and size, and H2 passes at n about 1,000 when the effect is large. With the flag effect set to 0, H2 passes in no more than the nominal share of 200 replications (Holm 0.025 level). The bootstrap helper returns the known interval on a hand case.
2. **Hand cases:** Bliss combiner (away_bye alone gives HFA 0; two positive contributions of 1.0 give factor 2.5; cap at c_pos); bye flag on a three-team toy schedule.
3. **Data checks that read no outcomes:** the join of `qb_elos.csv` to the schedule is 100% of regular-season games 1999-2025 after code mapping (else stop and report); `gametime` is Eastern (known late-window games in the Pacific time zone show 16:05-16:25); surface values are all in the list in choice 4.
4. **Reproduction of the published file on seasons outside the confirm sample:** with the published parameters (level 2.45, level_weeks 3, reg_weeks 276, kick_in 1.0; weights 0.408 / -1.000 / 0.173 / 0.345 / -0.405 / -0.635; Bliss 2.0/1.0), my `hfa_base` and `hfa_adj` for 2015-2019 must match the published `estimated_hfa.csv` within 0.005. If not, stop and report; do not proceed on a pipeline that does not reproduce the published one.
If 1-4 fail, nothing is run and the failure is reported.

## Power (computed 2026-12-17; planted-effect arithmetic, not a forecast)
Paired loss difference d = 2 x e x delta + delta^2, so SD(d) is about 2 x sigma x RMS(delta), with sigma = 12.8 points (residual SD stand-in) and RMS(delta) = 0.98 for H1 (HFA minus 2.5) and 0.667 for H2 (adjusted minus base). Stand-ins come from the review's descriptive numbers on 2022-2025 (hfa_adj mean 1.79, SD 0.67; adjusted minus base mean 0.09, SD 0.66), not from a new data read. Two-sided alpha 0.025 (first Holm step); D is the true mean gain in points^2:

| D | H1, n = 1,064 | H1, n = 2,400 (pooled, descriptive) | H2, n = 1,064 | H2, n = 2,400 |
|---|---|---|---|---|
| 0.1 | 1.7% | 2.0% | 2.0% | 2.5% |
| 0.25 | 2.8% | 4.0% | 3.9% | 6.4% |
| 0.5 | 5.6% | 10.3% | 9.9% | 21.0% |
| 1.0 | 17.3% | 38.6% | 37.0% | 73.5% |
| 2.0 | 64.0% | 95.2% | 94.3% | 100% |

Smallest D at 80% power: H1 2.37, H2 1.61 (n = 1,064); H1 1.58, H2 1.07 (n = 2,400). For scale, D in RMSE terms is D / (2 x 12.8): 1.61 points^2 is about 0.063 RMSE points. The test cannot resolve a smaller gain than these; an "indistinguishable" reading below them is by design, not evidence of no effect. Will can choose to run H1 and H2 on pooled 2017-2025 for power (breaks the explore/confirm split; I recommend keeping the split).

## Disclosures
- **Seen before this pre-registration** (review, agent run on the published in-sample weights): RMSE on 2022-2025 of 12.7166 (adjusted), 12.7287 (base), 12.7215 (static 2.5), and the 2022-2025 on/off flag differences. The out-of-time refit has not been seen. Confirm seasons 2022-2025 are also a repeat look for the project (simulator confirm).
- Ratings: qbelo is fit by its author on 2009+ in one pass, and whether `qb_adj` is strictly pre-game is unknown. Ratings are therefore **not out of time**; only the HFA numbers are. All three projections share the ratings, so the paired comparisons are unaffected by the shared part, but the absolute errors are not out of time.
- The 2020 hard-coded value 0.25, the grid ranges and c_pos/c_neg come from the repository and may have been chosen with later data; they are left as published.
- A mismatch between my implementation and theirs (reduction rule, ties, initial values) is possible; known answer 4 is the check, and passing it on 2015-2019 does not prove the same on 2022-2025.
- Cost: base grid is 60,000 parameter sets, refit for each of 9 scored seasons (and V2); a few minutes per fold with vectorised code. 200 SLSQP fits per fold.
- Not in this test: Will's own simulator, nfelo's other repos, any betting claim.

## Order of work (after Will says go)
1. Known answers 1-4. 2. Exploration seasons 2017-2021: fit and score, report (changes no rule). 3. Fit folds for 2022-2025 (reads outcomes before 2025 only); write `data/backtests/nfelohfa_wf_frozen.json` (parameters, weights, seeds, snapshot hash) and commit it before scoring. 4. Score 2022-2025 once, write `docs/nfelohfa_walkforward_results.md`. Files to be added when run: `scripts/nfelohfa_walkforward.py`, `tests/test_nfelohfa_walkforward.py`. Any bug found after this commit gets a dated amendment here before the confirm run, with the effect shown.

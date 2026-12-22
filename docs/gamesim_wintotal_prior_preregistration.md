# Preseason win-total prior for the team factors: pre-registration (2026-12-17; written before any win-total or outcome data for this test was read)

Will approved all 18 candidate tests from the nfelo-family review (2026-12-17, "All of them", each in its own thread). This is test 17 of that list. **No outcome is predicted here.** Nothing is ranked or dismissed in advance. Per-piece results are reported whatever they are, and "nothing survives" is a valid result.

## What exists today (read from the repo's code, not from any outcome data)
- `src/nflbet/gamesim/teams.py`: the pre-game estimate of each of the 13 team factors (offense and defense of sack, scr, int, comp, ypc, ypr, plus offense proe; defense proe is 0 as built) is a recency-weighted average (half-life h games) of the team's earlier games in the season plus a prior worth k games. The prior is **last season's final factor times r**. Baseline h = 8, k = 8, r = 0.7 (`data/backtests/gamesim_constants.json`). The first season in a pass is history only with a zero prior. There are no win-total data anywhere in the repo (grep, 2026-12-16 review).
- Part A loss (`src/nflbet/gamesim/inputs_test.py` on branch `claude/project-thread-x3edr9`, not yet on `main`): a team-game is predicted as the offense factor of the team plus the defense factor of the opponent and scored per target (7 targets: sack, scr, int, comp, ypc, ypr, proe). The implementation for this test builds on that branch or on `main` after it merges; nothing there is changed.
- Fair margin (`scripts/gamesim_inputs_fair.py`, same branch): G2 configuration (team factors only), 1,000 simulations per game, seed 101.
- Method reference: nfelosrs (greerreNFL) turns a win total into a rating (`line_adj`, de-vigged over probability). That repo has no LICENSE file: its method is read, **none of its code is used, and no nfelo file is committed to this repo** (project rule). The win-total file is read at run time from a pinned upstream commit into an untracked cache; only derived numbers and the file's SHA-256 are committed.

## The idea being tested
Replace (or add to) "last season's final factor times 0.7" as each team's starting point with a number built from the team's preseason win total, then check, by Part A loss and by early-season margin error, whether the factors predict better.

## Win-total data (fixed here)
- **Source:** `Manual Data/win_totals.csv` in greerreNFL/nfelosrs at one commit SHA, recorded in Step 0 before any value is read. Columns: season, team, line, over_odds, under_odds, source, source_date.
- **Provenance, disclosed:** 2003-2024 rows carry `source = not_tracked` and a single `source_date` per season (August 30); the meaning of that date is not stated in the repo. 2025 and 2026 rows are DraftKings with timestamps. Where the 2023-2024 lines came from is unknown. Whether any line was updated after week 1 kicked off is unknown for 2017-2024; for 2025-2026 Step 0 compares `source_date` with the first kickoff in the schedule. The upstream file has dated versions in git history (10 of 32 lines changed between the first and last 2025 versions, per the 2026-12-16 review), so the pinned SHA is part of the definition.
- **Team codes:** mapped to the repo's franchise convention (`teams.FRANCHISE`: STL and LAR to LA, SD to LAC, OAK to LV, JAC to JAX, WSH to WAS). Each season must come out with exactly 32 distinct teams, equal to the schedule's teams, with no null line; otherwise the run stops.
- **Step 0 reads structure only:** row counts per season, team counts, null counts, source and source_date values, and the date check above. No line value is inspected and none is compared with any result. Structure checks only: per-season sum of lines and the share of lines at .5, a second-source spot check of the 2025 lines (all 32 teams, a published preseason table found by web search, mismatches listed), and a duplicate-row check. The scripts filter to 2017-2021 before any computation until the confirm step is authorized.

## Definitions (fixed here; none is tuned except the fitted coefficients, below)
- **Win-total value, two variants.** z(t, S): line(t, S) minus the league mean line in season S, times 16 / G(S), where G(S) = scheduled games per team: 16 through 2020, 17 from 2021 (a rule, not a count: the 2022 schedule file has 271 games because Bills-Bengals was cancelled). z'(t, S): the same with line replaced by line + 0.479942 x logit(de-vigged over probability), proportional de-vig, so the over/under prices count (the constant is taken from the nfelosrs config and is not verified by us). **Variant choice (fixed rule, explore seasons only):** leave-one-season-out over 2017-2021, each held-out season's Part A result is the mean over the 7 targets of the percent change in loss vs the baseline factors (weeks 2-18), with arm A coefficients fitted on the other four seasons and applied to the held-out season; the variant with the lower average of those five numbers is used everywhere below and frozen for the confirm (wording clarified 2026-12-17, before any win-total value or outcome was read). A tie goes to z. Both variants' explore losses are reported.
- **Season factor Fs(t, S, f):** the team's factor f from all of its season-S games (weeks 1-18), unweighted, with no prior (rates: logit of pooled successes over trials minus logit of the league value; yards: log of pooled yards per unit over the league value; proe: mean per-game proe). The league values are those the baseline uses (`gamesim_constants.json`).
- **Last-season factor F_last(t, f, S):** the final pre-prior-multiplication factor the baseline carries (the end-of-season estimate of season S-1, from the same walk-forward pass).
- **Arm A, replace:** prior(t, f, S) = alpha_f + beta_f * z(t, S). Per factor f, alpha and beta by ordinary least squares of Fs on z over the explore team-seasons. 2 coefficients per factor (13 factors), about 160 team-seasons each.
- **Arm B, combine:** prior(t, f, S) = gamma_f * F_last(t, f, S) + alpha_f + beta_f * z(t, S), OLS of Fs on F_last and z over the explore team-seasons. 3 coefficients per factor. (Baseline is the special case gamma = 0.7, alpha = beta = 0.)
- The prior then enters the existing estimator exactly where "last season's factor times r" enters now (weight k, same h). A team with no last-season factor gets F_last = 0 as in the baseline. Coefficients are fitted once on 2017-2021 and **frozen**, then applied unchanged to 2022-2025 and 2026.
- With the override set to r * F_last the code must reproduce `teams.factors` bit for bit (known answer 4).

## Arms and comparisons
Baseline for the primary tests: current factors, h = 8, k = 8, r = 0.7.
- **Primary, Part A:** PA-A (arm A) and PA-B (arm B) vs baseline, both at h = 8, k = 8.
- **Primary, early-season margin:** EM-A and EM-B. Fair margin of the G2 configuration (same script, seed, 1,000 simulations, hfa and league tables) rebuilt with each arm's factors, compared with the baseline fair margin on identical games.
- **Descriptive:**
  - D1: both arms against the Part A frozen per-target settings (`gamesim_partA_settings.json`, where r is replaced by the arm's prior).
  - D2: the variant not chosen, run through the same confirm code.
  - D6: arm B0, prior = 0.7 x F_last + beta_f x z (r fixed at the baseline value, one fitted coefficient per factor, so the baseline is exactly beta = 0).
  - D3: Part A loss restricted to week 1 (prior only, no in-season games) and to weeks 2-6; margin error split into week 1 and weeks 2-6; per season; per target.
  - D4: 2025 and 2026 only (DraftKings, timestamped rows), arm A and B.
  - D5: fitted coefficients (gamma, alpha, beta) with their standard errors, per factor.

## Seasons and roles (disclosed)
- **Explore: 2017-2021** (2015-2016 history; the 2016 end-of-season factor is the 2017 F_last). Coefficient fitting and the power calculation use only these seasons. Disclosure: the baseline h, k, r were chosen on 2021, and the fit uses same-season results, so explore diagnostics are in-sample by construction.
- **Confirm: 2022-2025**, regular season, run once with everything frozen. Part A weeks 2-18 (as `scripts/gamesim_inputs_a.py`). Early-season margin: weeks 1-6 (372 games in the schedule snapshot; 64 in week 1, 308 in weeks 2-6). If the simulator pipeline cannot produce week-1 fair margins unchanged, the margin test falls back to weeks 2-6 and Step 0 records that before any fair margin is read. These games have already been scored for the simulator's margin, closing-line and Part A tests, so this is a **repeat look**, not fresh data. The week-1 fair margin is also used by the week-1 term test (PR #45); the two tests are separate families and share no coefficient.
- **Descriptive only:** 2026 weeks 2-12 (not used for any choice).
- **Reserved:** 2026 weeks 14-18 are not read. Any use of a win-total prior in the frozen held-out check is a separate dated amendment before 2027-01-13.

## Statistics, intervals and Holm
- **Part A statistic:** mean over the 7 targets of the percent change in confirm loss (arm vs baseline; negative = arm predicts better), season-week cluster bootstrap, 4,000 resamples, seed 7 (`inputs_test.cluster_pct_interval`).
- **Margin statistic:** mean over games of |result - fair_baseline| minus |result - fair_arm| (positive = arm closer to the result), season-week cluster bootstrap, 4,000 resamples, seed 7 (`ftn_test.cluster_interval`).
- **Family:** the four primary tests PA-A, PA-B, EM-A, EM-B, **Holm at 0.05**. Intervals are two-sided with tail 0.05/4/2 = 0.00625 per side at step 1, then 0.05/3/2, 0.05/2/2, 0.05/1/2 per side, ordered by the share of resamples on the wrong side. A test passes only if its interval is entirely on the improvement side at its step. If the interval includes zero the result is "inconclusive"; entirely on the other side is "worse". Descriptive rows use 95% intervals and are not dropped for missing a bar.

## Power (before the confirm run)
- From the explore seasons: the standard deviation of per-week differences for PA-A and PA-B and of per-game differences for EM-A and EM-B, scaled to the confirm sample (4 seasons x 17 weeks; 372 games), and the smallest improvement detectable at step 1 with 80% power (about 3.34 standard errors: z 2.50 at tail 0.00625 plus z 0.84).
- Planning value only, before the explore SDs exist: batch 5's paired per-game SD was about 3 points (`docs/batch5_preregistration.md`), giving a standard error near 0.16 points at 372 games and a detectable change near 0.52 points. This is arithmetic on a different comparison and is replaced by the explore figure. If a primary test cannot detect a practically meaningful change, the report says so next to its result.

## Known answers first (written and passing before any real data is read)
1. Hand case: de-vig of a 9.5 line at -110/-110 gives over probability 0.5; z for a three-team league with lines 8.5, 9.5, 10.5 (16 games) is -1, 0, +1; the same lines in a 17-game season scale by 16/17; D2's z' equals z when prices are even.
2. Planted OLS: synthetic team-seasons with Fs = 0.3 + 0.5 z + noise are recovered (alpha, beta) within sampling error; with Fs = 0.4 F_last + 0.2 z + 0.1 + noise arm B recovers all three.
3. Planted signal in the pipeline: a synthetic league whose true strengths drive both the win totals and the games. Arm A and arm B lower Part A loss vs baseline when the totals carry strength information and persistence is weak; with win totals that are independent noise and no persistence, loss differences stay within sampling error across many simulated seasons.
4. Override equal to r x F_last reproduces `teams.factors` exactly.
5. Leak checks: changing season-S games or season-S win totals changes no factor in seasons before S; changing any 2022+ outcome or win total leaves the frozen coefficients unchanged; changing a team's results in game g or later leaves every factor used to predict game g unchanged.
6. Join check: the 32-team, no-null, code-mapping checks above fail loudly on a doctored file.

## Amendment before any data was read (2026-12-17, after Will asked how an expert of this repo and field would draft the test)
Changes made while still before any win-total fetch: (1) the win-total variant (line only vs price-adjusted) is chosen by a fixed leave-one-season-out rule on explore instead of my arbitrary pick; (2) added the fixed-r arm B0 and a week-1 Part A row as descriptive; (3) added structure checks and a second-source spot check to Step 0. Not added, listed neutrally for Will: an Elo start from the win total (Elo is a separate model; batch 5 R1 started it from the week-1 closing spread), and a comparison with the week-1 closing line (the week-1 term test, PR #45, covers week 1).

## Step 0 result (2026-12-17, structure only; `scripts/wintotal_step0.py`, `data/backtests/wintotal_step0.json`)
Upstream commit 8f0503703c6d199368352407acab974cf2d66d3b, file SHA-256 f8806756ab873564398c74b38006ec939d64372e803323c406e1dd5d707fa360. 768 rows, 24 seasons (2003-2026), 32 distinct teams per season equal to the schedule's teams, no nulls, no duplicate team-season. 2003-2024 `not_tracked` with one source_date per season (August 30), 2025-2026 `draftkings` timestamped 2025-09-01 and 2026-09-07, before the season's first game (2025-09-04, 2026-09-09). All 2024-2026 lines end in .5; per-season sums are in the JSON. Not done: the second-source spot check of 2025 (no published preseason table found in the first search); it stays open and is reported as such. One correction made here: the first draft of the script derived games per team from the schedule and got 16 for 2022; G(S) is now the rule above. No line was compared with any result.

## Explore results (2026-12-17; seasons 2017-2021 only; `scripts/wintotal_explore.py`, `data/backtests/wintotal_explore.json`)
Win-total rows after 2021 were dropped before any computation. These are hypotheses, not verdicts; the arm fits are in-sample.
- **Variant rule (leave-one-season-out, arm A, mean percent change in Part A loss vs baseline on the held-out season; positive = higher loss than baseline):** line only (z) +0.352, price-adjusted (zp) +0.346 (per season, z: +0.62, -0.53, +0.54, +1.20, -0.08). The rule picks **zp**; it is frozen for the confirm.
- **In-sample explore, mean percent change in Part A loss vs baseline (interval at the family's first Holm tail 0.00625 per side):** arm A +0.146 [-0.304, +0.580]; arm B -0.348 [-0.538, -0.162]; arm B0 -0.102 [-0.205, +0.002]. Week 1 only: A +0.07, B -0.99, B0 -0.10. Weeks 2-6: A +0.18, B -0.58, B0 -0.23.
- **In-sample explore fair-margin error, weeks 1-6 (mean improvement in points; positive = closer to the result):** arm A +0.100 [-0.176, +0.325]; arm B +0.140 [-0.049, +0.327]; 2017-2021 games, per-game SD of the paired difference 1.94 (A) and 1.42 (B).
- **Power at the confirm (planning from the explore SEs; first Holm step, 80%):** Part A smallest detectable mean percent change 0.66 (A) and 0.28 (B); margin 0.34 points (A) and 0.25 points (B) at 372 games.
- Coefficients (alpha, beta; gamma, alpha, beta) per factor are frozen in the JSON. No 2022+ win total or outcome was read.
- The planning SD of 3 points used in the power section above is superseded by these explore SDs.

## Dated amendment (2026-12-17): go and 2026 weeks
Will said "Go for all" and "Test weeks 1-14 not 14-18" in the joint-Holm thread (relayed by the coordinator), which releases this confirm run. The confirm statistics are unchanged: 2022-2025 as registered. The 2026 descriptive rows use only what the pinned data snapshot (2026-12-10) holds: regular-season weeks 1-12 (weeks 13 and 14 are not in it and are not fetched for this test). The one-sided p-values reported for the joint table are (resamples on the wrong side + 1) / 4,001 for each of the four primary tests, with the Holm pass rule above unchanged. Confirm script: `scripts/wintotal_confirm.py` (mechanics checked on 2017-2021 only with WT_DRYRUN=1, nothing from 2022 on was loaded).

## Order of work
1. Commit this pre-registration. 2. Step 0 (structure and counts only; needs Will's decision on how the upstream file is obtained, see disclosures). 3. Known-answer tests. 4. Explore fit and power. 5. **Confirm run only after Will says so**, once, with the output file refusing to be overwritten. 6. Results written without editorial beyond the criteria above. Nothing changes in the engine or the frozen held-out configuration.

## Disclosures
- Every definition above (z, scale 16/G, OLS targets, the two arms, the 7-target statistic, weeks 1-6 for the margin test, the family of four) is my choice, made before any win-total or outcome data for this test was read.
- Reading the upstream repo needs a read-only route outside `wbblanck/Sports-model`; I have not fetched it. Will's decision is needed on how to get the file (read-only repo attach, or an upload).
- Win-total provenance for 2003-2024 is unknown (above). The two files the review found (nfelosrs, nfl-win-total-data) hold the same lines for the 640 overlapping team-seasons, so they are not independent sources; a second, independent source for any season is not identified.
- The confirm games are a repeat look.
- The other 17 tests from the list are separate pre-registrations and are not in this family.

# Opponent-adjusted team factors: pre-registration (2026-12-17; written before any outcome data for this test was read)

Will approved all 18 candidate tests from the nfelo-family review (2026-12-17, "All of them", each in its own thread). This is test 4 of that list. **No outcome is predicted here.** Nothing is ranked or dismissed in advance. Per-piece results are reported whatever they are, and "nothing survives" is a valid result.

## What exists today (read from the repo's code, not from any outcome data)
- `src/nflbet/gamesim/teams.py` states that offense and defense factors "are estimated separately and not adjusted for opponents (disclosed)". For each team and each of the 13 factors, the pre-game estimate is a recency-weighted average (half-life h games) of that team's *raw* observed rate or yards per unit in its earlier games, plus a prior worth k games equal to last season's final factor times r. The offense factor of a team uses its own raw results; the defense factor uses the raw results of its opponents against it.
- The Part A loss (`src/nflbet/gamesim/inputs_test.py`, `docs/gamesim_inputs_preregistration.md`) predicts a team-game with `offense factor of the team + defense factor of the opponent` (logit scale for sack, scr, int, comp; log scale for ypc, ypr; offense-only for proe) and scores it against what happened in that game. Settings: baseline h = 8, k = 8, r = 0.7; the Part A settings confirmed once and frozen in `data/backtests/gamesim_partA_settings.json` (per-target h, k, r).
- Part A code and settings live on branch `claude/project-thread-x3edr9` (not yet on `main` when this was written). The implementation for this test builds on them and will be stacked on that branch or added after it merges. Nothing from that branch is changed.
- Method reference only: nfelounits (greerreNFL) subtracts the opponent's pre-game unit value from the expected EPA before each update. That repo has no LICENSE file, so its method is read and none of its code is used or copied. **No nfelo file or data is loaded, used or committed in this test.**

## The idea being tested
For each earlier game used in a team's estimate, remove what the opponent's pre-game factor in that game would have predicted, so that a team's offense factor reflects how it did *relative to the defenses it faced* (and a defense factor how it did relative to the offenses it faced). Then check, by the same Part A loss, whether the adjusted factors predict the team's *next* games better than the unadjusted factors.

## Definitions (fixed here; none is tuned except the adjustment strength lambda, below)
Notation for one team T in the history used for game g: earlier games i with weight w_i = 0.5^((n-1-i)/h) (as in the current code), observed successes s_i out of n_i trials (rates) or yards y_i over n_i units (yards), opponent O_i, and the opponent's **pre-game** factor in that game i, d_i (its factor computed before game i, that is, in the same walk-forward pass; this is the adjusted factor of the opponent at that time). Constants: lg = league value, c = logit(lg) for rates, kn = k x league mean trials per game, p0 / y0 = prior value from last season's carried factor times r.
- **Rates (sack, scr, int, comp), offense factor of T.** Solve for o (Newton, tolerance 1e-9, at most 30 steps):
  sum_i w_i [ s_i - n_i sigmoid(c + o + lambda d_i) ] + kn [ p0 - sigmoid(c + o) ] = 0.
  Factor = o. Defense factors are the same with the roles swapped (the opponent's offense pre-game factor). With lambda = 0, or with every d_i = 0, o is the existing closed form, bit for bit.
- **Yards (ypc, ypr), offense factor of T.** o = log( [ sum_i w_i y_i + kn lg e^{pr} ] / [ lg ( sum_i w_i n_i e^{lambda d_i} + kn ) ] ), where pr is the carried prior factor. With lambda = 0 this equals the existing form.
- **proe** has no defense factor in the current build (defense proe = 0), so there is nothing to subtract: its adjusted value equals the unadjusted one by construction. It is reported, and excluded from the primary mean (the primary mean is over the 6 adjustable targets: sack, scr, int, comp, ypc, ypr).
- **Same-week symmetry.** Both teams' pre-game values for a week are computed before either is updated (the existing loop does this); d_i is read from those stored pre-game values. This avoids the update-order asymmetry found in nfelounits (C1, difference 0.00285 on one synthetic game).
- **Offseason carry.** End-of-season adjusted factors times r become next season's prior, as the unadjusted ones do now. The first season in the pass (2015) is history only with a zero prior, as now.
- **Prediction side unchanged:** offense factor of the team plus defense factor of the opponent, the same loss functions, the same game set (regular season weeks 2-18 for scoring, same `game_stats`, same exclusions) as `scripts/gamesim_inputs_a.py`.
- **Adjustment strength lambda** in {0, 0.25, 0.5, 0.75, 1}: how much of the opponent's pre-game factor is removed. It is chosen per target on the explore seasons (lowest summed loss; ties go to the smaller lambda) and then frozen. lambda = 1 ("full adjustment") is also scored on its own as the plain version of the idea.

## Arms
- **P1** (primary 1): adjusted factors (per-target lambda from explore) with the baseline settings h = 8, k = 8, r = 0.7, against the current unadjusted factors at the same settings.
- **P2** (primary 2): adjusted factors (per-target lambda from explore, chosen with the Part A frozen per-target h, k, r held fixed) against the current unadjusted factors at the Part A frozen settings.
- **D1** (descriptive): lambda = 1 for every target, at baseline and at Part A settings.
- **D2** (descriptive): retrospective version. Instead of the opponent's pre-game value at game i, use the opponent's estimate as of the time of the game being predicted (built from the opponent's games before it), recomputed for 3 fixed-point passes. Same loss, same comparison.
- **D3** (descriptive): per-target results for P1 and P2, offense factors and defense factors scored separately where the loss allows, and per-season results.
All arms are compared on identical team-games.

## Seasons and roles (disclosed)
- **Explore: 2017-2021** (2015-2016 history). lambda selection and the power calculation use only these seasons. Disclosure: 2021 is where baseline h, k, r were originally chosen.
- **Confirm: 2022-2025**, regular season weeks 2-18, run once with everything frozen from explore. These games have already been scored once for the Part A loss with different settings (`docs/gamesim_inputs_confirm.md`) and for the margin and closing-line tests, so this is a **repeat look at the same games with a different construction**, not fresh data.
- **Descriptive only:** 2026 weeks 2-12 are reported next to the confirm result (not used for any choice).
- **Reserved:** 2026 weeks 14-18 are not read for this test. If P1 or P2 passes and Will wants the adjusted factors in the frozen held-out check, that is a separate dated amendment before 2027-01-13.

## Statistic, intervals and Holm
- **Primary statistic:** mean over the 6 adjustable targets of the percent change in confirm loss, adjusted vs unadjusted (negative = adjusted predicts better), computed as in `inputs_test.cluster_pct_interval` restricted to those 6 targets (season-week cluster bootstrap, 4,000 resamples, seed 7).
- **Family:** the two primary arms P1 and P2, **Holm at 0.05**. Step 1 interval: tail 0.05/2/2 = 0.0125 per side. If the first arm passes, the second is judged at tail 0.025 per side. An arm passes only if its interval is entirely below zero at its step. If the interval includes zero, the result is "inconclusive", not a pass or a fail; an interval entirely above zero is "worse".
- D1-D3 and per-target rows use 95% intervals and are descriptive; no piece is dropped from the report for missing a bar.

## Power (before the confirm run)
From the explore seasons: the standard deviation of the per-week differences for each primary statistic, the standard error scaled to the confirm sample (4 seasons x 17 weeks), and the smallest percent change detectable at the family's first Holm step with 80% power. The report states it next to the results. If a primary arm cannot detect a practically meaningful change, the result says so.

## Known answers first (tests written and passing before any real data is read)
1. Hand case: one team, two earlier games against opponents with different known pre-game factors; both the rate and the yard formula give the value computed by hand.
2. With lambda = 0, and with every opponent factor 0, the adjusted factors equal the current `teams.factors` output to numerical precision on a synthetic multi-season league.
3. Planted signal: a synthetic league with known true team strengths and an unbalanced schedule (strong offenses face weak defenses early). The adjusted factors are closer to the true strengths than the unadjusted factors (lower error), and on a balanced schedule both agree within noise.
4. Pure noise: with no team differences, the adjusted and unadjusted losses differ by no more than sampling error across many simulated seasons.
5. Order symmetry: swapping which team is listed as home or away in a game does not change any factor.
6. Leak check: changing a team's results in game g or later leaves every factor used to predict game g unchanged.

## Order of work
1. Commit this pre-registration. 2. Known-answer tests above. 3. Explore run (lambda selection, power). 4. **Confirm run only after Will says so**, once, with the output file refusing to be overwritten. 5. Results written without editorial beyond the criteria above. Nothing changes in the engine or the frozen held-out configuration.

## Disclosures
- Definitions above are my choices, made before any data for this test was read. The Newton tolerance, the lambda grid and "opponent pre-game value" (rather than the opponent's later value) are fixed here.
- The confirm games are a repeat look (see above).
- Other 17 tests from the same list are separate pre-registrations and are not in this family.

## Amendment 1 (2026-12-17; written after Will asked every idle thread "how would an expert of our repo and of the field draft this test?" and to follow that answer; before any code for this test was written and before any outcome data for it was read)
Will's instruction (2026-12-17): ask how an expert of this repo and of rating-system work would draft the test, then proceed on that recommendation. The answer, applied to this draft, changes five things. Everything not mentioned below stands.
1. **Two constructions, one chosen on explore (replaces D2).** The draft's sequential version (subtract the opponent's pre-game factor *as it stood at game i*, called **seq**) uses opponent values that were noisy early in a season. The usual alternative in rating work is a joint solve in which every team's offense and defense are estimated together from all games, so each opponent value uses everything known at prediction time (called **joint**). Joint: at each season-week, with all history before that week, start from the unadjusted factors and repeat "re-estimate every team's offense and defense using the opponents' current factors" until the largest change is under 1e-6 (at most 60 passes); the same weights, prior, carry and lambda as seq. Both are scored on explore; the one with the lower explore mean percent change (6 targets, per-target lambda chosen within each, at baseline settings) is **the** construction carried to confirm (ties go to seq). The unchosen construction is reported on confirm as descriptive only, so the primary family stays at 2 arms.
2. **Placebo control (new descriptive arm D4).** For the chosen construction, replace each game's opponent factor by that of a random *other* team playing in the same week (seeded permutation, seed 11, never the true opponent or the team itself), scored on explore and confirm with the same lambda. It separates "removing the actual opponent's strength helps" from "extra shrinkage toward the league helps". If the placebo's loss change is as large as the adjusted one's, that is stated next to the result; it is not a pass criterion.
3. **Schedule-strength context (new descriptive D5).** On explore and confirm, the spread (SD) across team-seasons of the average opponent factor faced (lambda = 1, in the factor's own units), per target, so the reader can see how much the schedules differ at all. Computed from factors only.
4. **Per-season consistency (reported, not a pass condition).** The confirm result for each of 2022, 2023, 2024 and 2025 separately, with the count of seasons whose mean change is below zero.
5. **Scope note.** Part A loss is a factor-level proxy. A game-level check (does the simulator's fair margin get closer to actual margins with adjusted factors) needs 1,000 simulations per game and is **not** in this test. If a primary arm passes, it gets its own pre-registration.

Unchanged: seasons and roles, loss and statistic, Holm family of 2 (P1 baseline settings, P2 Part A frozen settings) with the same intervals, lambda grid and per-target selection (now made within the chosen construction), proe handling, 2026 weeks 14-18 untouched, nothing in the engine changed. Data source for the run: the frozen nflverse snapshot `/mnt/project-files/data_snapshots/nflverse_cache_2026-12-10/` (SHA256SUMS checked before the run), so the run needs no fetch. Known-answer tests gain two: joint with lambda = 0 equals the unadjusted factors; on the planted-schedule league the joint solve recovers true strengths at least as well as seq. The confirm run still waits for a separate go from Will after the explore result and power are written.

## Amendment 2 (2026-12-17; Will said "go for all" for the nfelo tests and "Test weeks 1-14 not 14-18"; written before the confirm run; explore result is in docs/gamesim_oppadj_explore.md)
1. **Go for the confirm run.** Will's go (relayed 2026-12-17 from the joint-table thread) covers running the confirm once with everything frozen from explore (construction joint, lambda per target as in the explore doc). The run refuses to rerun.
2. **2026 weeks.** The descriptive 2026 look becomes **weeks 2-14** (was 2-12), per Will's instruction. 2026 weeks 15-18 are untouched. Weeks 2-12 of 2026 play-by-play come from the frozen snapshot; the snapshot stops at week 12, so 2026 play-by-play is read from a fresh nflverse file (play_by_play_2026.parquet from the nflverse-data pbp release, fetched 2026-12-17, sha256 9068677388927ecadd8c2096eee61b011acf2547bfec9c418d64f1eeffc2e2a7, not committed). Checked before use: its weeks 1-12 are identical to the snapshot's (31,236 rows each; sums of epa, yards_gained, pass, sack and complete_pass match), so no 2022-2025 or earlier result depends on the fresh file. The 2026 look stays descriptive and is not part of the family.
3. **p-values for the joint table.** Each primary arm also reports a two-sided bootstrap p-value: 2 x (min(# resamples with mean change >= 0, # with <= 0) + 1) / (4,000 + 1), capped at 1. The pass rule is unchanged (Holm on intervals as in the Statistic section); the p-values are the same bootstrap's summary for the joint Holm table.
4. The result file also records the largest 2026 week present. Nothing else changes.

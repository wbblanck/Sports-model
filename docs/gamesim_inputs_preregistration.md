# Simulator input construction: pre-registration (2026-12-10; written before any data for these tests was read)

Will, 2026-12-10, on the NoPunt review: "I want to try them all." This tests the six ideas taken from NoPunt's methodology page against how our simulator builds its team inputs. **No outcome is predicted here.** Nothing is ranked or dismissed in advance. Every piece is tried; per-piece results are reported whatever they are, and the combined version is judged as a bundle (Will, 2026-12-10: small gains add up).

## What exists today (read from the repo, `src/nflbet/gamesim/teams.py`, `data/backtests/gamesim_constants.json`, `docs/gamesim_preregistration.md`)
- One half-life h = 8 games for all 13 team factors; prior worth k = 8 games; last season's final factor carried at r = 0.7. Chosen on 2021 by margin MAE from the grid h in {4, 8, 16}, k in {4, 8, 16}, r in {0.5, 0.7}.
- One home-field constant (0.0452 on log yards, calibrated so the mean margin matches 2016-2020 home margin 1.506). Neutral sites get none.
- No rest, bye or divisional terms. No calibration of the simulator's win probability.
- A personnel layer already exists (step 3 / G3): the starting QB (EPA per dropback vs the team's recent QB play) and injuries (players listed Out or Doubtful on the last report, times their snap share in the previous 4 games, by group). So NoPunt's "injury-weighted availability" idea **is already built and was tested** in `docs/gamesim_confirm.md` (G3 margin MAE 9.983 vs G2 10.098, closing spread 9.537). I do not re-test it here. (Correction: earlier in this thread I wrote that injuries were not in the simulator. That was wrong.)

## Seasons and roles (disclosed)
- **Explore: 2017-2021** (2016 has no prior season). Exception to disclose: 2021 is where h, k, r were originally chosen by margin MAE.
- **Confirm: 2022-2025**, regular season weeks 2-18, run once. These games were already used once for the simulator's margin and closing-line tests (`docs/gamesim_confirm.md`), so this is a **second look at the same games with different statistics**, not fresh data.
- **Descriptive only:** 2026 weeks 2-12 are reported next to the confirm result (they were not used for any choice below). 2026 weeks 14-18 stay reserved for the held-out check on or after 2027-01-13 and are not touched.
- Step 0 reads only column names and non-null counts of the nflverse schedule fields needed (rest days, bye, divisional flag, stadium id), no outcomes.

## Baseline ("current")
h = 8, k = 8, r = 0.7 for every factor; one home-field constant; raw simulated win probability. All comparisons are on identical games and weeks.

## Part A: how team factors are built (factor-level, no simulator run)
**Statistic.** For each team-game and each of the 13 factors, the pre-game prediction is the engine's own combination: for rate factors, logit p = logit(league rate) + offense factor of the team + defense factor of the opponent; for yard factors, log scale = offense + defense. Loss per factor:
- rates (sack, scr, int, comp): binomial deviance of the observed successes out of observed trials in that game;
- yards (ypc, ypr): trials x (log observed yards per unit - predicted log yards per unit)^2;
- proe: squared error of the observed pass-rate-over-expected against the offense proe factor (defense proe is 0 as built).
**Pieces tried (all):**
- A1 half-life by factor: h in {2, 4, 8, 16, 32}; each factor gets the h with the lowest explore loss.
- A2 three windows: the average (on the factor scale) of the estimates at h = 4, 8 and 16.
- A3 offseason carry and prior weight: r in {0.3, 0.5, 0.7, 0.85, 1.0}, k in {4, 8, 16}; each factor gets its explore-best (r, k) at its A1 half-life.
- A4 the bundle: A1 + A3 per factor (A2 reported on its own, not stacked on A1).
**Primary Part A statistic:** the mean over the 13 factors of the percent change in confirm loss, A4 vs baseline. Interval: season-week cluster bootstrap (4,000 resamples, seed 7).

## Part B: game-level adjustments (needs the simulator's fair margin)
**Fair margin:** mean simulated home margin, 1,000 simulations per game, the original step-2 (G2) configuration: team factors only, `gamesim_league.json`, h = 8, k = 8, r = 0.7, hfa 0.0452, fixed seed. Computed for 2017-2025 (and 2026 weeks 2-12). Residual = actual home margin - fair.
**Terms (all fitted together by least squares on the explore residuals, then frozen):**
- B1 home-field by venue: venue effect = n/(n+32) x (mean residual of that venue's earlier games), walk-forward (only games before the one predicted), coefficient fixed at 1, K = 32 fixed and not tuned; venue = nflverse `stadium_id` if present (Step 0), else home team code; neutral sites 0.
- B2 rest: home rest days minus away rest days, capped at +/-7, linear.
- B3 bye: indicator that the home team and, separately, the away team is coming off a bye (rest >= 10 days).
- B4 divisional: indicator x fair margin (a scale term).
- B5 early season: indicator for weeks 2-4 x fair margin (a scale term).
**Primary Part B statistic:** confirm mean absolute error of (fair + fitted adjustments) minus MAE of fair, with the explore coefficients frozen and the venue term walk-forward. Interval as above.

## Part C: calibration from earlier seasons (NoPunt's per-season Platt, fit on prior seasons only)
- C1 win probability: P(home win) = share of simulated margins above 0 (half credit at 0), clipped to [0.02, 0.98]. For each season S, a logistic recalibration of outcome on logit(P) is fit on all earlier seasons in 2017-2025 and frozen within S. Starts predicting in 2019.
- C2 margin scale: for each season S, s = least-squares slope of actual margin on fair from earlier seasons, clamped to [0.8, 1.2], applied to S.
**Primary Part C statistic:** confirm log loss of C1 minus log loss of raw P. Interval as above. C2 is descriptive (MAE).

## Bundle and verdicts
- **Primary verdicts (family of 3, Holm at 0.05):** Part A bundle, Part B bundle, Part C1. A "pass" for a part means the interval is entirely on the improvement side after Holm.
- **Per-piece results** (A1, A2, A3, B1-B5 one at a time and dropped one at a time, C2) are reported with the same interval and are descriptive. A piece is not dropped from the report for missing a bar. Whether anything enters the engine is a separate decision for Will; none of this changes the frozen held-out configuration (step C / bundle check on 2026 weeks 14-18).
- **If the confirm interval includes zero** the result is reported as inconclusive, not as a pass or a fail.

## Known answers first (tests written before any data is read)
- A: team-games generated with a known true half-life are assigned that half-life by the A1 selection; with no persistence (pure noise) the loss differences stay inside noise.
- B: a planted +1.5 point effect for one venue is recovered by B1; a planted +0.3 per rest day is recovered by B2; with no planted effect all coefficients are within sampling error of 0.
- C: probabilities generated with a known miscalibration are corrected by the Platt fit; calibrated probabilities leave the fit near slope 1, intercept 0.
- With every piece off, the output equals the baseline exactly.

## Power (before the confirm run)
From the explore seasons: the standard deviation of per-week differences for each primary statistic and the smallest improvement the confirm sample (about 1,020 games, 68 weeks) could detect at Holm 0.05 with 80% power. If a part cannot detect an improvement of a practically meaningful size, the report says so next to its result.

## Order of work
1. Commit this. 2. Step 0 (columns and counts only). 3. Known-answer tests. 4. Explore fit and power. 5. **Confirm run only after Will says so** (seasons and definitions above are my choices; Will may change them before then). 6. Results written without editorial beyond the criteria above.

## Disclosures
- Definitions of the terms in B (rest cap, bye threshold, divisional and early-season as scale terms, K = 32, weeks 2-4) are my choices made before any data was read; they are not tuned.
- The confirm seasons were used once before (second look).
- NoPunt gives no formulas for its terms; these are our own versions of the ideas, not replications.

## Amendment 1 (2026-12-10, still before any outcome data for these tests was read; only schedule column names and counts were read in Step 0)
Writing the code showed four places where the text above was not precise enough. Fixed here, before any loss was computed:
1. **"13 factors" in Part A means 7 prediction targets.** The simulator has 13 team numbers (7 offense, 6 defense), but each prediction combines an offense number and the opponent's defense number, so the targets are: sack, scr, int, comp, ypc, ypr (each offense + opponent defense) and proe (offense only; the defense proe number is 0 as built). Each target gets one setting (h, then r and k), used for both its offense and defense numbers. The primary Part A statistic is the mean over these 7 targets.
2. **Yard-target floor.** The observed mean yards per unit in a game is floored at 0.5 before taking the log (a game's run yards per carry can be zero or negative). Loss weights are the number of units (completions or runs).
3. **A3 alone vs inside A4.** A3 as a single piece selects (r, k) at the baseline half-life h = 8. Inside A4 the (r, k) selection is made at each target's A1 half-life.
4. **Games for Part A:** every regular-season team-game in weeks 2-18 with at least one trial for the target (proe: at least one first-to-third-down pass-or-run snap in the expected-pass model).

## Amendment 2 (2026-12-10, before any residual, loss or fair-margin result for Parts B and C had been looked at; the fair-margin simulation for the explore seasons was running but not opened)
1. **Venue effect is centered.** B1 as written (the mean residual of the venue's earlier games) would also carry any league-wide bias in the simulator's margin and act like a constant home-field change. B1 is therefore: n/(n+32) x (the venue's mean residual over its earlier non-neutral games minus the mean residual over all earlier non-neutral games), so it measures how a venue differs from the league. "Earlier" means strictly earlier weeks (same-week games do not count).
2. **No intercept** in the B2-B5 least-squares fit: only the terms declared above (a league-wide constant is not one of the ideas being tried).
3. **Part C soft labels:** a tie counts as half a home win in the recalibration and in log loss. C2's slope is the through-the-origin least-squares slope of actual margin on fair.
4. **Kick pools** for the explore fair margins come from play-by-play through 2021 only (the registered 2022-2025 configuration used all seasons); the difference is a table of kickoff and extra-point yards and is disclosed, not tuned.

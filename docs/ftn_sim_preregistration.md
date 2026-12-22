# FTN charting inputs for the simulator: pre-registration (2026-12-10)

Will said "Yes test" (2026-12-10) after the exploratory scan `docs/ftn_for_simulator.md` (2022-23, descriptive). Committed with its code
(`src/nflbet/gamesim/ftn_test.py`, `scripts/ftn_sim_test.py`, `tests/test_ftn_sim_test.py`) **before any 2024 or 2025 FTN row or outcome is read for
this question**. It changes no engine, table or live record; a pass would only justify a separate engine change with its own pre-registration.

## Question
Do any of three FTN team rates, built the way the simulator builds its own team numbers, predict the next game's outcome better than the simulator's
existing offense and defense numbers alone? Ranks 1-3 of the scan; the screen split (rank 4) and box count (rank 5) need engine changes and are not tested here.

## Inputs
- **Pre-game FTN rates** (strictly earlier games of the same season; recency half-life 8 games, prior worth 8 games at league + 0.7 x (last season's final estimate - league);
  the simulator's own constants, not tuned): **blitz_def** (the defense's share of dropbacks faced with at least one blitzer), **pa_off** (the offense's play-action share of dropbacks),
  **catch_off** (the offense's catchable-ball share of targets; target = attempt, not sack, not scramble, not a throw-away). League means are the 2022-23 pooled rates, frozen.
- **Existing numbers:** the simulator's pre-game offense and defense factors (`teams.factors`, log-odds / log-yards relative to the 2022-23 league, built from 2021 onward so 2022 has a prior).
- Rows: regular-season team-games, penalty no-plays excluded as in `league.scrimmage`; each row is an offense against the opposing defense.

## Four tests (one FTN term each; baseline = intercept + offense factor + opposing defense factor)
| Test | Outcome | Baseline factors | FTN term added |
|---|---|---|---|
| T1 | sacks per dropback (binomial) | osack, opposing dsack | opposing defense's blitz_def |
| T2 | completions per non-intercepted attempt (binomial) | ocomp, opposing dcomp | opposing defense's blitz_def |
| T3 | yards per completion (weighted least squares, weight = completions) | oypc, opposing dypc | offense's pa_off |
| T4 | completions per non-intercepted attempt (binomial) | ocomp, opposing dcomp | offense's catch_off |

## Seasons and procedure
- **Fit: 2022 and 2023** pooled (coefficients of baseline and full model). The scan already looked at these seasons descriptively. Dry run first: fit 2022, evaluate 2023 (descriptive, to debug the pipeline; nothing is chosen from it).
- **Confirm once: 2024 and 2025** pooled, coefficients frozen. Disclosure: another thread read 2024-25 FTN flags for a *different* question (prop projections); none of these four team-rate tests has been run on them. 2026 is not used.
- **Statistic:** per-row improvement of the full model over the baseline (log-likelihood for T1, T2, T4; weighted squared error for T3), averaged per trial (dropback, attempt) or per completion, with a (season, week) cluster bootstrap, 4,000 resamples, seed 7.
- **Pass rule (each test):** the Bonferroni interval (two-sided 0.05 / 4) has a lower limit above 0 **and** the FTN coefficient has the same sign in the 2022-23 fit and in a refit on 2024-25 (descriptive check of the sign only; coefficients used for the improvement are the frozen 2022-23 ones).
- **Power:** a planted-signal known-answer test on synthetic outcomes (below) and the dry run's interval width on 2023; a test whose Bonferroni interval is wider than the improvement it would need to matter is called "underpowered", which is a valid result.
- "Nothing passes" is a valid result. No betting claim. Any pass changes nothing live; using it in the engine would need its own pre-registration with a new unseen season.

## Known answers first (`tests/test_ftn_sim_test.py`, before real data)
- Hand case: a team's pre-game rate after known games equals the hand-computed weighted value, and changing a game's counts leaves that game's own and earlier rows unchanged (point in time).
- Planted signal: synthetic binomial outcomes with a true FTN effect; the fit recovers the coefficient and the improvement interval is above 0. No signal: the interval contains 0 in at least 95% of plants.
- Logistic and weighted least squares fits recover known coefficients on noise-free data.

## Use
Reported either way in `docs/gamesim_rules_results.md` and `docs/ftn_sim_results.md`. Held-out check of the simulator itself (2027-01-13) is unchanged.

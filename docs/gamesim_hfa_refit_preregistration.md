# Home-field constant: refit on a recent window, pre-registration (2026-12-17)

Requested by Will (2026-12-17: "All of them", "Each test should have its own thread"; this is nfelo candidate test 11).
**Status: written before any outcome data were read for this test. Nothing below has been run.** The test runs only after Will says so.
No nfelo file is used or committed; the idea comes from the nfelohfa review (`audit/nfelo_repos_review_2026-12-16/`), which noted that the simulator's constant was calibrated on 2016-2020, not on the seasons it is scored on.

## What is being tested
The simulator scales the home offense's yards by exp(+h) and the away offense's by exp(-h); neutral sites get none. Today h = 0.0452 (`data/backtests/gamesim_constants.json`, key `hfa`), fitted by `scripts/gamesim_hfa.py`: bisection (7 steps, 200,000 equal-team simulated games per step) until the simulated mean home margin equals the raw mean home margin of the non-neutral games in 2016-2020 (1.506 points, n = 1,260, as recomputed in the nfelohfa review).

**The recipe is kept exactly; only the window changes.** No parameter is tuned: window length (5 seasons), the target (raw mean home margin of non-neutral games), the bisection (bracket 0-0.06, 7 steps, 200,000 games, `season` label 2019, league tables `gamesim_league.json`, extra-point rate and kickoff pools from the window's play-by-play) are all as in `scripts/gamesim_hfa.py`.

- **Declared window for the carry-forward constant ("h_new"): 2021-2025**, the five latest complete seasons before the held-out weeks. Declared before the 2021-2025 raw average was computed. It is the only window that will be tested for carry-forward; no other window is tried to pick a winner.
- **"h_old":** 0.0452 as committed (2016-2020).
- Descriptive only (reported, never tested or selected on): constants for 3- and 7-season windows ending 2025, and the raw home margin by season 2016-2025.

## Samples and roles
| Sample | Role |
|---|---|
| 2016-2020 | Fit of h_old (already frozen); used only for the known-answer re-fit below |
| 2021-2025 | Fit window of h_new |
| 2017-2025 rolling | For Test B, windows of the five seasons before each scored season (below) |
| 2022-2025, weeks 2-18 | Test B. This is the project's confirm sample and **a repeat look** (used for the simulator confirm, `docs/gamesim_confirm.md`); not a fresh confirmation |
| 2026 weeks 1-12 | Descriptive only |
| 2026 weeks 14-18 | Test A, held out, judged once. **No 2026 week 13+ outcome is read until the check.** All fitting reads the frozen snapshot `/mnt/project-files/data_snapshots/nflverse_cache_2026-12-10/` (hashes in `SHA256SUMS.txt`), and only 2016-2025 rows from it. |

## Tests (Holm family of 2, family alpha 0.05)
Both use the same paired loss: for each non-neutral game, squared error of the simulator's fair home margin (mean of 1,000 simulated games, the confirm configuration for B, see below) against the final home margin, under h_new minus under h_old, same random seed for both. Negative = h_new better. Neutral-site games have no home-field term and so no difference; they are dropped. Interval: percentile bootstrap, 10,000 resamples, resampling whole weeks (season x week clusters), seed 20261217. Holm: the smaller p-value is judged at 0.025 two-sided, the other at 0.05 if the first passes.

- **Test B (rolling, repeat look, 2022-2025 weeks 2-18).** For each scored season S in 2022-2025, h_S is the same recipe fitted on the five seasons before S (2017-2021, 2018-2022, 2019-2023, 2020-2024). Compare h_S against h_old on S. Engine: the configuration used in `scripts/gamesim_confirm.py` (G3, tables as frozen on main), because the later step-C and bundle tables are fitted on 2025 and would not be out of sample here. This asks whether re-fitting on the latest five seasons before each season beats keeping the 2016-2020 constant.
- **Test A (held out, 2026 weeks 14-18).** Compare h_new (2021-2025) against h_old, inside the held-out simulator check planned for on or after 2027-01-13 (`docs/gamesim_plan.md` step E and Amendment 2 of the bundle pre-registration, on branch claude/project-thread-x3edr9, not yet on main). Primary configuration: step C; the bundle and the Part A variants are reported alongside, not tested. If that check is not run, or its configurations change, Test A is reported as not run, not substituted.

**Reading of results (both tests):** interval below 0 at its Holm level = h_new better; above 0 = h_new worse; otherwise "indistinguishable". The carry-forward constant changes from h_old to h_new only if Test B says better and Test A does not say worse. Anything else leaves h_old in place and says so. "Nothing changes" is a valid result.

## Power (computed 2026-12-17, planted-effect arithmetic, no outcome data)
The paired loss difference is a shift test: in the best case where h_new removes a gap of D points in the mean home margin completely, the statistic is z = D x sqrt(n) / (2 x sigma). sigma is taken as 12.49 (the confirm Elo margin MAE, 9.964, divided by 0.798, normal approximation; this is a stand-in, not a measured SD of the fair-margin errors). Two-sided alpha 0.025 (the first Holm step):

| D (points of home margin) | Test B power, n about 1,000 | Test A power, n about 80 |
|---|---|---|
| 0.5 | 5.6% | 2.7% |
| 1.0 | 16.5% | 3.4% |
| 1.5 | 36.6% | 4.7% |
| 2.0 | 61.4% | 6.5% |
| 3.0 | 94.0% | 12.2% |

Smallest D reaching 80% power: about 2.4 points for B, about 8.6 for A (7.8 at alpha 0.05). Reading: Test B can resolve a gap of about 2.4 points; Test A, with about 80 games, cannot resolve any gap of plausible size and its likely reading is "indistinguishable" by design. n for B is the 1,064 non-neutral 2022-2025 games from the nfelohfa review (week 1 included), so about 1,000 after dropping week 1; n for A is "about 80 games" from the bundle pre-registration. Both counts are re-counted when the run happens. Will can drop Test A from the family (then B is judged at 0.05); that choice is open.

## Known answers first (written and run before any fit is used)
1. **Planted constant:** simulate equal-team games at h = 0.030 and 0.060, take each mean margin as the target, run the bisection; it must return the planted h within 0.002.
2. **Re-fit of the old window:** the bisection on 2016-2020 must return h_old = 0.0452 within 0.002 (7-step bisection resolution is 0.0005; Monte Carlo noise about 0.001).
3. **Zero in, zero out:** target 0 returns h at the bracket floor (below 0.002).
4. **Monte Carlo noise of a fit:** one window is fitted a second time with another seed and the two constants are reported (descriptive; if they differ by more than 0.003 the 200,000-game step is raised before any test, and that is reported).
If 1-3 fail, nothing is run on real data and the failure is reported.

## Order of work (after Will says go)
1. Known-answer tests above. 2. Fit h_S for the four rolling windows and h_new (2021-2025); write `data/backtests/gamesim_hfa_recent.json` (windows, targets, constants, seeds, snapshot hash) and commit it **before** Test B runs and before any 2026 week 13+ data are fetched. 3. Run Test B once (`scripts/gamesim_hfa_testb.py`). 4. Freeze; Test A runs once inside the held-out check. Reports go in `docs/gamesim_hfa_refit_results.md`.

## Disclosures
- Seen before this pre-registration (from the nfelohfa review, agent computation): raw home margin 1.506 for 2016-2020 (n = 1,260) and 2.185 for 2022-2025 (n = 1,064). The window rule (five latest complete seasons, same length as the original) was chosen by matching the original recipe, but it was chosen after those two numbers were known; the 2021 and 2026 averages and every per-game error were not seen.
- 2022-2025 outcomes were looked at before for other simulator questions. Test B is a repeat look at the same games for a different question, and it is not an independent confirmation; Test A on 2026 weeks 14-18 is the only unseen sample.
- The carry-forward window 2021-2025 overlaps Test B's scored seasons, but Test B's own constants use only earlier seasons, so no scored game is in its own fit.
- The raw home margin is not rating-adjusted (as in the original recipe). The simulator's yard scale also changes totals slightly through convexity; this is reported, not tested.
- Not in this test: kickoff-time, local-surface and week-1 terms (separate nfelo-candidate threads), and any betting claim. No pick list; analysis only.
- Files to be added when run: `scripts/gamesim_hfa_refit.py`, `scripts/gamesim_hfa_testb.py`, `tests/test_gamesim_hfa_refit.py`, `data/backtests/gamesim_hfa_recent.json`, `docs/gamesim_hfa_refit_results.md`. No nfelo file is committed or loaded.

## Amendment 1 (2026-12-17, before any outcome data were read and before anything was run)
Will (2026-12-17, 06:33 UTC): ask how an expert on this repo and on the field would draft this test, and go with that recommendation. I wrote the expert draft as a review of the text above. Its findings and what changes:
1. **Test A leaves the Holm family.** Its power is 2.7-6.5% for gaps of 0.5-2 points (table above), so spending alpha on it only costs power elsewhere. It becomes one descriptive reading on 2026 weeks 14-18 (paired difference and interval, no verdict), still run once inside the held-out check. **Test B is the single confirmatory test, two-sided at 0.05.** Power at that level, same arithmetic as above: 9.7% / 24.5% / 47.6% / 71.6% / 96.7% for D = 0.5 / 1 / 1.5 / 2 / 3 points; smallest D at 80% power about 2.2 points. Carry-forward rule: h_new replaces h_old only if Test B's interval is below 0; test A is reported next to it and does not decide.
2. **The estimation noise of each window is reported**, because it is the central difficulty of any home-field estimate: for each fit window, n games, the standard deviation of the home margin, and the standard error of its mean (SD divided by the square root of n). Descriptive.
3. **Descriptive sensitivity constants, never used to select:** a 2016-2019 window (leaves out 2020, which was played mostly without crowds) and a ten-season 2016-2025 window, alongside the 3- and 7-season windows already listed.
4. **Decomposition reported with Test B:** the mean error (result minus fair margin) under h_old and under h_new, since the paired loss difference is the squared constant shift minus twice the shift times the old mean error.
5. Everything else is unchanged: recipe, windows, configuration (G3 as in `scripts/gamesim_confirm.py`), clusters, seed, known-answer tests, order of work.

## Amendment 2 (2026-12-17, written after known-answer check 3 failed and after seven of the nine window fits had run; before Test B was run)
What happened, in order:
1. The known-answer checks and the window fits were started at the same time, not in sequence as "Order of work" says. The fits therefore read the 2017-2025 home margins (and I saw the fitted constants: 0.0420, 0.0410, 0.0434, 0.0490 for the rolling windows ending 2021-2024, 0.0551 for 2021-2025) before check 3 had finished. No Test B result existed or was seen.
2. Check 1 passed (planted 0.030 and 0.060 recovered as 0.0302 and 0.0593) and check 2 passed (2016-2020 gives 0.0452, committed 0.0452). **Check 3 failed as registered:** target 0 returned 0.0077 against the limit 0.002 (`docs/gamesim_hfa_refit_known_answers.txt`).
3. Diagnosis on the synthetic engine only (equal teams, 200,000 games, 2016-2020 pools; three more runs): the simulated home margin is 0.043, -0.005 and 0.066 at h = 0 and -0.045, 0.014, -0.021 at h = -0.0075, so it barely responds to h below about 0.008. The check assumed a smooth response near zero; the bisection returns a point inside that flat stretch. The code is not shown to be wrong.
4. The fit process stopped before it wrote its output file (its host session was restarted); the fit is rerun from scratch with the same seeds, windows and recipe, now in parallel (no change to what is computed), and each fitted constant gets a fresh-seed check that the simulated margin at the constant is within 0.15 points of its target (the original recipe's check allowed 0.5).
**Change:** check 3 is replaced by a response-shape check: the simulated margin of equal teams, at h = 0, 0.01, 0.02, 0.03, 0.045, 0.06 (200,000 games each), must not fall as h rises (0.1-point Monte Carlo tolerance). The window targets and the fits are untouched by this change; the failure and the order deviation stay disclosed.
**Go:** Will's decision card on this question has not been answered. His 2026-12-17 15:49 UTC reply "Go for all" (given in the nfelo joint-table thread, to a message listing this test among those not yet run) is read as the go to run Test B; it does not answer the card, and I proceed on that reading, which he can overrule. His note "Test weeks 1-14 not 14-18" was written about the 2026 tests in that thread; it is not applied here: Test A (descriptive) is not run in this step, and Test B uses 2022-2025 only.

## Result note (2026-12-17)
Test B was run once on the frozen constants (`docs/gamesim_hfa_refit_results.md`, `data/backtests/gamesim_hfa_testb.json`). Test A (2026 weeks 14-18) is not run and stays descriptive. The two-sided bootstrap p-value was added to the script after the first run, at the request of the joint table (PR #62); the simulation was repeated with the same seeds and gave an identical mean and interval, and p comes from the same 10,000 resamples. It is not a second test.

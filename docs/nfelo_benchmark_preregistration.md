# nfelo as an outside benchmark: Pre-registration (2026-12-17, revision 2)

Requested by Will (2026-12-17, approved test list for the nfelo repo review): put nfelo's published pre-game margin line
next to our frozen Elo and our simulator on the same games and compare margin error. Rules, samples and pass criteria
below are written before any nfelo ledger row, 2026 nfelo file, or 2026 game result is read for this test. No outcome is
predicted here. Revision 2 (Will, 2026-12-17, "Yes to all" to the expert-review additions, and "Do the history check") adds the encompassing tests, the win-probability test, a second-look sample, an as-of rule and an independent cross-check. The Step 0 audit was run after its rule was committed (d031a5c).

Background: `/mnt/project-files/audit/nfelo_repos_review_2026-12-16/` (nfelo_marketdata.md, 00_use_for_our_models.md).

## What is already seen (disclosure)
Taken from that review (agent computation, not recomputed here), on our 1,023 confirm games (2022-2025 weeks 2-18):
margin MAE of the ledger's `home_line_pre_regression` 9.8665; our Elo 9.964; paired difference (nfelo minus Elo)
-0.0975, week-clustered interval -0.289 to +0.086; nflverse close 9.537; `nfelo_home_line_close` 9.5816; by-season values.
**So 2022-2025 cannot confirm anything about nfelo against Elo: it is a second look and is reported as descriptive only.**
Not seen: any nfelo-versus-ours comparison on 2026 games.

## What the nfelo column is (verified by reading code at commit `e6cb0f0~1`, review addendum)
`home_line_pre_regression` = `nfelo_home_line_base`: nfelo's rating difference plus its home-field term (nfelohfa) plus
its QB adjustment (nfeloqb), converted to a spread. **It is not market-free**: ratings update using closing lines and
the offseason prior uses DVOA, win totals and its units model. Our Elo uses only past scores and has no QB, home-field
or market term. This is an outside benchmark, not a like-for-like comparison, and is reported that way. Which seasons
nfelo's parameters were fitted on is not recorded (unknown); the 2026 ledger rows are stamped 4.4.0 from a private config.

## Question
Does nfelo's published pre-game margin line have a different margin error from our frozen Elo, and from our frozen
simulator G3, on games where its row provably existed before kickoff? Two-sided: either direction is reported.

## Models compared (all frozen)
- **nfelo:** ledger column `home_line_pre_regression` (`historic_projected_spreads.csv`), predicted home margin = minus the
  line (lines are negative when home is favored; confirmed in the review for the 2022-2025 join and re-checked in code, see known answers).
- **Elo:** the frozen constants in `data/backtests/elo_constants.json` (K 25, H 35, c 1/2, NB score model); fair spread =
  NB μ_home − μ_away, run forward through 2026 with ratings from games strictly before each game.
- **Simulator G3:** frozen constants (`data/backtests/gamesim_constants.json`, fit 2016-2020), seed 101, 1,000 simulations
  per game. The `ext` rules, the 2025-26 refits and the held-out bundle configurations are **not** used: they were fitted
  on 2026 weeks 1-12, and 2026 weeks 14-18 are reserved for their own single held-out check (on or after 2027-01-13; its plan lives on the simulator branch and in the project files, not in this branch).
  Gate (as in docs/elo_preregistration.md): G3 must first reproduce 9.983 on 2022-2025 to three decimals, otherwise H2 is not run.
- Descriptive rows only, no test: nflverse `spread_line` close, nfelo's market-involved `nfelo_home_line_close`, and
  nfelomarket_data `lines.csv` `home_spread_last` (second close; loaded at run time).

## Step 0 result (run 2026-12-17 after its rule was committed; metadata only, no outcome, line or rating read)
Full history of `output_data/historic_projected_spreads.csv` in greerreNFL/nfelo (780 commits, 1,632 game_ids), first-appearance
commit time against nflverse kickoff, regular season weeks 2-18:

| season | first commit before kickoff | after or at kickoff | absent | median hours before kickoff |
|---|---|---|---|---|
| 2022 | 0 | 255 | 0 | n/a |
| 2023 | 0 | 256 | 0 | n/a |
| 2024 | 256 | 0 | 0 | 123.9 (minimum 25.9) |
| 2025 | 256 | 0 | 0 | 125.3 (minimum 52.0) |
| 2026 | 208 | 0 | 48 (weeks 16-18, not yet published) | 125.3 (minimum 35.3) |

Bulk commits adding more than 100 new game_ids at once: 2021-12-28 (224) and 2024-08-08 (570). The 2022 and 2023 rows first
appear in the 2024-08-08 bulk commit, so they were written after those games: they fail the point-in-time rule and are excluded
from every test. Script and counts: the audit ran in session scratch; the counts above are the committed record.

## Samples and the point-in-time rule
- **A, confirm (the only sample that can confirm):** 2026 regular season weeks 2-18. Never compared before. Judged once,
  after week 18 is complete and its results have loaded in nflverse (208 qualifying games exist today, 48 more are due).
- **B, second look (descriptive family, not confirmation):** 2024-2025 weeks 2-18, 512 games. Passes the rule, but the aggregate
  nfelo-versus-Elo comparison on 2022-2025 was already seen in the review, and nfelo's fitting seasons are unknown. Reported
  with its own Holm family and labeled "second look".
- **Rule:** a game counts only if the first commit containing its `game_id` is earlier than kickoff (nflverse `gameday` + `gametime`,
  Eastern, converted to UTC). **As-of time:** the value used is the row as first committed (a Tuesday-type snapshot, at least
  25.9 hours before kickoff in the audit). Our Elo uses only games before the week and no QB or injury input; G3 uses its frozen
  personnel layer (starting QB and injury inputs) as built, with the inputs it has at its own run time. nfelo's row at that time carries its QB and market-involved terms; that difference is stated, not corrected.
  Sensitivity (descriptive): the latest row committed before kickoff.
- Full nfelo history is fetched, never executed; if it is rewritten so first-appearance times cannot be re-established, the result
  is "not testable". The history is kept as a git bundle outside the public repo; its SHA-256 and that of the schedule snapshot go in the result file.
- Games with no Elo output (or, for H2, no G3 output) are dropped and counted; all tests use the intersection of games with every needed forecast.
- **Minimum size:** fewer than 100 games qualify in a sample -> no tests for that sample, descriptive table only.

## Hypotheses (two families of 5, one per sample; Holm 0.05 within each family)
m = home margin from the final score. Positive d = nfelo better.
- **H1:** MAE, d_g = |Elo_g - m_g| - |nfelo_g - m_g|; mean d differs from 0.
- **H2:** MAE, same with G3 in place of Elo.
- **H3 (encompassing, our Elo as base):** (m - Elo) = a + lambda (nfelo - Elo) + e; test lambda = 0 (nfelo adds no information beyond Elo).
- **H4 (encompassing, nfelo as base):** the same regression; test lambda = 1 (Elo adds no information beyond nfelo).
- **H5 (win probability, Brier):** paired Brier loss of Elo's logistic P(home win) against nfelo's published home win probability
  (ledger column `home_probability_nfelo`; the name is checked at load, and if absent H5 is not run and Holm uses 4 tests). Ties dropped.

**Tests:** H1, H2, H5: two-sided sign-flip permutation test (100,000 flips, seed 7). H3, H4: OLS with HC3 standard errors, normal
reference, two-sided. The p-values go to `nflbet.quant.stats.holm`. Labels: "nfelo better", "ours better" (for H3/H4: "nfelo adds
information" / "Elo adds information"), or "no difference shown". "Nothing rejected" is a valid result.
Reported alongside: mean d, game-level bootstrap interval (2,000 draws, seed 7), week-clustered interval (descriptive), sign counts,
lambda and its standard error.

**Descriptive only (no verdict):** RMSE and MAE for nfelo base, `nfelo_home_line_close`, Elo, G3, the nflverse close and the `lines.csv` close;
slope and bias of m on each forecast (a scale mismatch shows here); win-probability log loss; G3 encompassing against nfelo;
**nfelo against the close** ((m - close) on (nfelo - close)); latest-row sensitivity; MAE by ledger version label; counts dropped by each rule.

**External validation:** (1) an independent code path for H1 and H2, Diebold-Mariano with the Harvey-Leybourne-Newbold correction
(`paired.dm_hln`), whose p-value is reported next to the permutation p; (2) R's `forecast::dm.test` (R and the `forecast` package installed from the Ubuntu archive in the run session; `scripts/dm_check.R`). On a synthetic case R and `paired.dm_hln` gave the same statistic and p-value (2.3509; 0.0195086 vs 0.0195086) before any real data was used; the R values for H1 and H2 are reported next to the Python ones, and a disagreement beyond 1e-4 in p is reported as such; 
  (3) a public NFL forecast tracker carrying nfelo for the same games was not checked: its host is
not reachable from this sandbox, so Will would have to supply its numbers.

## Power (computed in this session; planning values only)
Planning SD of d_g = 3.06 points (half-width of the review's interval for 1,023 games / 1.96 x sqrt(1,023)); a rough number from a different
sample, not a forecast. Smallest true MAE difference detected with 80% power, two-sided:

| n games | alpha 0.05 | alpha 0.01 (first Holm step for 5 tests) |
|---|---|---|
| 100 | 0.857 | 1.046 |
| 208 (A today) | 0.594 | 0.725 |
| 256 (A complete) | 0.536 | 0.654 |
| 512 (B) | 0.379 | 0.462 |

For H3, H4 and H5 no planning SD exists without reading the forecasts, so their power is not stated in advance. A "no difference shown" is not evidence of equality.

## Known answers first (synthetic data and hand cases; before any real nfelo or 2026 outcome is read)
Done and passing (`tests/test_paired.py`, 10 tests): hand case and sign convention (nfelo line -3.0 -> +3 margin); exact sign-flip p on 4 games;
noise not found (1,000 runs, 3-7% at alpha 0.05); planted signal found (>=80% of 200 runs); Holm; power arithmetic; Brier hand case;
encompassing recovers a planted weight and has size 3-7.5% under both nulls (1,000 runs each); DM-HLN agrees with the permutation p on normal noise.
Still to be written with the loader and passing before any outcome is read: the OAK/LAR/LAC code map joins every game on 2024-2025 with zero unmatched;
the first-appearance rule on a synthetic git repository (correct classification, later edits ignored, rewritten history "not testable").

## Decisions (Will, 2026-12-17: "Yes to all")
Read as approving, as drafted: (1) the license reading, which is analysis of nfelo's published CSVs and git history, never running its code, no nfelo file or
per-game nfelo value committed (only our errors, aggregates and hashes); (2) sample A as the confirm sample and sample B as second look; (3) G3 run on 2026 games
under frozen constants, gate: G3 must reproduce 9.983 on 2022-2025 before H2 runs. If any of these was not meant, Will says so before anything is run.

## Files
`docs/nfelo_benchmark_preregistration.md`; `src/nflbet/quant/paired.py` and `tests/test_paired.py`. The loader and the run script are added after this commit and before
outcomes are read; the result file is written after week 18.

## Amendment 1 (2026-12-17, Will: "Run on the games so far"; committed before the run)
- **Interim run now.** Sample A is computed on the 2026 weeks 2-N games that pass the point-in-time rule and whose results have loaded in nflverse at run time. It is labeled
  **INTERIM, descriptive**: the same tables, tests and p-values are produced, but no pass/fail and no Holm verdict is declared (project rule: interim looks are descriptive).
- **The one judgment on sample A stays after week 18**, on the full sample; the interim games are part of it. Nothing in the rules, models or tests may change because of what
  the interim run shows, and the final report discloses the interim result.
- **Sample B (2024-2025) is run now** as its single second-look run (it is not held out, so waiting adds nothing).
- **G3** enters H2 only if it first reproduces 9.983 on 2022-2025 to three decimals (gate above). If the gate is not met or cannot be run today, H2 and the G3 rows read "not run" and the family has 4 tests.
- Inputs fixed now: nflverse schedule and results from a fresh load at run time (hash recorded), nfelo history cloned fresh (head commit recorded). Elo frozen constants as above.

## Amendment 2 (2026-12-17, Will: "Test weeks 1-14 not 14-18. Go for all."; committed before the run)
- **Judgment window changed.** The one judgment on sample A is made now on the 2026 games already played (weeks 2-14, the 192 qualifying games), not after week 18. Weeks 15-18 are
  not used and no second judgment follows. Reading of "weeks 1-14": week 1 stays excluded from the primary sample, as registered; week 1 is added as a **descriptive sensitivity** (same
  point-in-time rule, same tests, no verdict) so that the 1-14 window is also reported. If Will meant week 1 inside the primary sample, he says so and it is rerun and labeled.
- **Disclosure.** The 192 games and the Elo-versus-nfelo statistics on them were already computed in the interim run (Amendment 1) before this amendment. The verdict below uses the same rules,
  models, tests and Holm family as registered; nothing was changed after seeing results. The verdict is therefore not independent of the interim look.
- **H2 / G3:** the gate is unchanged and was not met (G3 MAE 9.980 against 9.983), so H2 is not run and the family has 4 tests. The gate is not relaxed in this amendment.
- **Sample B** is unchanged (second look, its own family of 4, already run).

## Amendment 3 (2026-12-17, Will "yes" to: diagnose the G3 gate miss, then amend the tolerance from measured noise if it is noise; committed before H2 is run)
**Diagnosis (saved files and G3 reruns only; no new outcome data; no nfelo data):**
- G3 on the 2022-2025 confirm games, frozen constants, same game order as the committed per-game file (`data/backtests/elo_confirm_games.csv`, MAE 9.9827). Today's runs, 1,000 simulations per game: seed 101 **9.9799** (a second run of seed 101 gives the identical value, so the code and inputs are deterministic here), seed 102 10.0036, seed 103 9.9961, seed 104 9.9819. Standard deviation across the four seeds 0.0114; across all five values 0.0104.
- Per-game fair margins, today's seed 101 against the committed file: mean absolute difference 0.463, standard deviation 0.580; the same measure between two different seeds today is 0.447 (seeds 102 and 103); independent draws of 1,000 simulations would give about 0.60 for the standard deviation. Mean shift of the fair margin today minus committed: +0.013 (standard error 0.018). Paired difference in margin error: -0.0028 (standard error 0.0179).
- So the committed run and today's runs differ by the amount two independent sets of draws differ, and the MAE gap (0.003) is 0.3 of one standard deviation of the seed-to-seed spread. **Not established:** why seed 101 gives different draws today than in the committed run (candidates not tested: library versions, revised nflverse inputs). Committed history of the code before 2026-11-25 is not in this repository, so a code diff was not possible.
**Amended gate for H2 (replaces "reproduce 9.983 to three decimals"):** the rerun's G3 margin MAE on 2022-2025 is within 2 seed standard deviations (0.023) of the committed 9.983, **and** the mean fair-margin shift is within 2 standard errors of 0. Both hold (0.003 against 0.023; 0.013 against 0.036), so H2 is run.
**G3 values used:** sample B (2024-2025): the committed per-game G3 values (the registered frozen output); sample A (2026 weeks 2-14): the G3 run of 2026-12-17 (seed 101, frozen constants, 1,000 simulations; its file was produced before this amendment and was not compared with any outcome before it). Sensitivity (descriptive): sample B with today's seed-101 values.
**Family:** H2 joins the family, so each sample's family is 5 tests (H1-H5); Holm levels are recomputed for the reference column. The 2026-12-17 judgment on H1, H3, H4, H5 stands as reported; H2 is added, run once, and any change of the Holm outcome is reported.

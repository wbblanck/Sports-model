# Simulator against a second closing line: pre-registration (2026-12-17; revised the same day after an expert-draft review, still before any data for this test was fetched or read)

Will approved this test on 2026-12-17 as test 1 of the nfelo candidate list (review in `audit/nfelo_repos_review_2026-12-16/`, Project Files). At 06:33 UTC he asked that each pending test be drafted as an expert of this repo and of the field would draft it, and that the expert's recommendation be followed; this revision applies that review. He also approved access the sandbox blocks (the `greerreNFL/nfelomarket_data` file). **No outcome is predicted here.** Nothing in this file says which close will make the simulator look better or worse.

## Question
The registered closing-line table (`docs/gamesim_close_compare.md` on branch `claude/project-thread-x3edr9`) scores the simulator against one close, the nflverse `spread_line` / `total_line`. The nfelomarket_data file `Data/lines.csv` holds a second close for the same games (`home_spread_last`, `total_line_last`). The review reports the two spread closes identical on 734 of 1,023 games and different on 289 (maximum gap 5.5 points). **Is the table sensitive to which close is used?** That is a measurement question, so the primary statistics are paired differences between the two closes, not new tests against zero.

## Data and roles
- **Simulator outputs: not re-simulated.** The saved per-game frames `data/backtests/gamesim_close_row1.parquet` to `row8.parquet` on `claude/project-thread-x3edr9` at commit `a00f287` (1,023 games, 2022-2025, weeks 2-18, 1,000 simulations per game, seed 101). Their sha256 is recorded. Actual margin (`result`) and total (`total`) come from the same frames, so both closes are scored against identical outcomes. A column missing from a frame is taken from the nflverse schedule snapshot in Project Files (`data_snapshots/nflverse_cache_2026-12-10/schedules.parquet`).
- **Second close:** `Data/lines.csv` of `greerreNFL/nfelomarket_data`. The head commit SHA of the default branch is resolved on the run day, the file is downloaded by that SHA (not by branch name, no clone), and the SHA and sha256 are recorded. Only that version is used. The author changed 2024 closes on 2024-12-27 ("fixing post kickoff leakage"; the review found 72 of 256 2024 spread closes differ between versions), so the pin matters.
- **2026 rows are dropped at load and never read or printed.** Only seasons 2022-2025 enter any table.
- **Not committed.** No license grant, public repo. The file lives in an empty scratch directory outside the repo; Python runs with `-I`; before any commit, `git status` and `git diff --cached` are checked so no per-game close column is staged. Results contain aggregates, SHAs and hashes only. The plausibility listing (precondition 5) gives game ids and gap buckets in session scratch only.
- **Season roles.** 2022-2025 were already used for the registered simulator confirm, the earlier totals test and the closing-line comparison. **This is a repeat look. No new simulator pass or fail is claimed.** 2026 weeks 14-18 stay untouched.
- **Disclosure of what was already seen.** The review computed, for these games, the margin MAE of the `lines.csv` spread close (9.5391) against the nflverse close (9.5367) and the agreement counts above. No bet result, cover rate, ROI or T1 coefficient against the `lines.csv` close has been computed.
- No exploration phase: nothing is tuned and every choice is fixed here.

## Preconditions (any failure stops the run and is reported to Will; the alternate-close results are not read until all hold)
1. **Join.** Map our `LV`->`OAK` and `LA`->`LAR` (`LAC` identical); all 1,023 games must match, none dropped silently.
2. **Sign.** `lines.csv` spreads are negative when home is favored; ours is positive: alternate spread close = `-home_spread_last`.
3. **File version.** At the pinned SHA, the review's figures reproduce: 734 of 1,023 identical spread closes, 289 different, maximum gap 5.5, `lines.csv` spread-close MAE 9.5391. If they differ the file has moved: report and stop.
4. **Identity.** Scoring the saved frames with their own nflverse closes, at quoted prices, reproduces `docs/gamesim_close_compare.md` for all eight rows: counts exact, MAE within 0.0005, rates and ROI within 0.05 percentage points. The flat -110 figures for the first close are new numbers, not reproductions.
5. **Plausibility.** Any game whose two spread closes, or two totals, differ by 3.0 points or more is listed (ids and gap buckets, scratch only). Nothing is excluded for this.
6. **Known answers** (below) pass.

## What is scored
Same definitions as `docs/gamesim_close_compare_preregistration.md`: MAE; T1 (coefficient b on (fair - close) in `result = a + c x close + b x (fair - close)`, total version likewise); T3 bets on the side the simulator prefers when |fair - close| >= t, t in {0.5, 1.0, 1.5, 2.0, 3.0} for spreads and {1.0, 1.5, 2.0, 3.0} for totals; pushes excluded and return 0. Season-week cluster bootstrap, 4,000 resamples, seed 7. **One set of resample indices is drawn once and reused for both closes and every statistic**, so paired differences are valid.

**Prices.** Primary ROI is at flat -110, both closes, so the comparison isolates the line number. The quoted-price table uses nflverse odds for the first close, and for `lines.csv` a price only where its price source label equals its line source label, -110 otherwise, with counts.

## Primary hypotheses (the only ones with a pass rule)
Row **G3** (the registered confirm configuration), threshold t = 1.5. For spreads 1.5 is the originally registered threshold; **for totals it is chosen here by analogy, before any data**. Four paired differences, alternate close minus first close, flat -110:

| | Statistic | H0 |
|---|---|---|
| H1 | change in spread T3 ROI at t = 1.5 | 0 |
| H2 | change in total T3 ROI at t = 1.5 | 0 |
| H3 | change in spread T1 coefficient b | 0 |
| H4 | change in total T1 coefficient b | 0 |

Two-sided cluster-bootstrap p = 2 x min(share of resamples <= 0, share >= 0), with (count + 1) / 4,001 smoothing. **Holm step-down at family alpha 0.05** (`nflbet.quant.stats.holm_levels`), with the side condition (through `ok`) of at least 30 bets and at least 20 bets in each season under each close for H1 and H2. Rejection means "the table is sensitive to the choice of close"; non-rejection means "no evidence of sensitivity", which is low-powered because only the games where the closes differ can move the answer (28% of spread games per the review, to be recomputed).

**Power.** The runner reports the standard error of each paired difference from the bootstrap and the smallest difference with 80% power at Holm's smallest level (0.0125). The absolute-ROI arithmetic (a bet at -110 breaks even at 52.38%, per-bet SD about 0.95; 80% power one-sided at 0.0125 needs about 11.4% ROI at 666 bets) applies to the descriptive absolute intervals below, not to the paired differences.

## Descriptive outputs (no pass rule, no Holm)
1. Rows 1-8, spread and total, every threshold, both closes side by side (MAE, T1, bets, rate, ROI) with 95% intervals, including the absolute ROI and T1 intervals for G3 at t = 1.5 against zero (the former H1-H4 form).
2. **Bet-set overlap and fixed-bet-set table:** bets chosen at the first close and graded at the second, and the reverse, because selection changes with the close and the paired ROI compares different bets.
3. Regression of `result` on close1 and (close2 - close1), pooled and on the games where they differ: which close carries the information.
4. Split by whether the two numbers are identical (defined by the closes, not by results); by season; by `lines.csv` source label (`legacy`, `action-hq-consensus`, `draftkings`, `fanduel`, `manual`), with `legacy` marked timing-unknown.
5. **Staleness.** Distribution of kickoff minus `lines.csv` last-set timestamp where a timestamp exists (nflverse `gametime`). The code takes the latest pre-kickoff row with no check on how close to kickoff, and all 2022-2023 rows are `legacy`. Sensitivity tables repeat the four primary differences (a) without games whose last timestamp is more than 6 hours before kickoff (6 hours fixed now), and (b) without `legacy` games. The nflverse close's own timing is also unknown, so neither close is called the true close.
6. Distribution of (alternate - first) gaps for spread and total.

## Known answers (hand-built, run first)
- Fair = close gives no bets; hand-computed pushes, wins and profits at -110 and +150.
- Sign: home -3.0 in `lines.csv` becomes +3.0; a `LV` game joins to `OAK`.
- Closes identical on every game: all differences exactly 0.
- Alternate close set equal to the nflverse close reproduces every registered figure (precondition 4).
- Planted sensitivity: first close makes every bet win and the alternate close makes every bet lose; all four hypotheses reject.
- Noise: alternate = first + random noise independent of results, 200 replicates; the family-wise rejection rate is near or under 0.05.

## 2026 weeks 14-18 (decision recorded here, Will's instruction to follow the expert recommendation)
The held-out check defined in `docs/gamesim_bundle_preregistration.md` (Amendment 2) compares engine statistics to real game statistics. It has no closing-line comparison today. **Amendment (2026-12-17, before any 2026 weeks 14-18 result exists and before any 2026 row of `lines.csv` was read):** if a closing-line table is ever added to that check, it names both closes, the nflverse close as primary and `lines.csv` as a descriptive second column, with no new pass rule and no change to the multiple-testing count. `lines.csv` is not made the primary close before this test's result is in, since that would be choosing the close after seeing results. Will has not asked for such a table, and none is added by this amendment.

## Not done here
No new simulation, no opening-line version (separate approved test), no nfelo ratings, no line shopping across the two closes. Any additional hypothesis needs a dated amendment before the data it uses is read.

## Output and branches
`docs/second_close_results.md` and `data/backtests/second_close.json` (aggregates, hashes, SHAs only). The scoring code lives only on `claude/project-thread-x3edr9`; PR #44 stays docs-only on `main`, and the runner is built on a new branch off `origin/claude/project-thread-x3edr9` with its PR based on that branch, to be retargeted to `main` after that branch merges.

## Amendment 1 (2026-12-17, written after preconditions 1-5 were run and before any alternate-close result table was read)
- **Preconditions run.** Join: all 1,023 games match (with the LV/LA mapping). `lines.csv` pinned at nfelomarket_data commit `6affd4f07f90670d1347eeaf1fb73444b80d9928` (committed 2026-12-17 08:11 UTC), file sha256 `139db62ffd0aacac9eb4f49129408269144106f1b5cf2a8fae0d256a09c50855`. Precondition 3 held: 734 identical and 289 different spread closes, maximum spread gap 5.5, `lines.csv` spread-close MAE 9.5391. Precondition 4 held: all eight registered rows reproduced from the saved frames within the stated tolerances. Also seen: 878 identical and 145 different total closes, maximum total gap 2.5; 3 games have a spread or total gap of 3.0 or more (listed by id in session scratch only).
- **Price rule.** The header shows one source column per market (`home_spread_last_source`, `total_line_last_source`), not one per price, so the "price source label equals line source label" condition cannot be tested. Replacement for the quoted-price table: a `lines.csv` price is used where it is non-null, -110 otherwise, with the fallback counts reported. The primary analysis (flat -110) is unaffected.
- **Known-answer definitions as implemented** (tests/test_second_close.py). Planted sensitivity: every bet wins at the first close and loses at the alternate close; H1 and H2 must reject (T1 is separately checked by planting an exact coefficient of 0.7 and recovering it, since a T1 difference cannot be forced by construction). Noise: the two closes are exchangeable noisy closes of the result (same noise law, independent draws), not "alternate = first + noise", because adding noise to a close makes it less informative and so is not a null for the T1 coefficient; 200 replicates, family-wise rejection rate at most 0.09 (alpha 0.05 plus sampling slack for 200 replicates).
- **Runner placement.** The saved frames and `closing.py` are copied unchanged from `claude/project-thread-x3edr9`, because that branch and `main` share no history (a merge is refused as unrelated histories), so stacking on it could not be merged into `main`. The runner PR is therefore based on `main`.

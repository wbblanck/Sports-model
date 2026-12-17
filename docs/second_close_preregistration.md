# Simulator against a second closing line: pre-registration (2026-12-17; written before any data for this test was fetched or read)

Will approved this test on 2026-12-17 as test 1 of the nfelo candidate list (review in `audit/nfelo_repos_review_2026-12-16/`, Project Files). **No outcome is predicted here.** Nothing in this file says which close will make the simulator look better or worse.

## Question
The registered closing-line table (`docs/gamesim_close_compare.md` on branch `claude/project-thread-x3edr9`) scores the simulator against one close, the nflverse `spread_line` / `total_line`. The nfelomarket_data file `Data/lines.csv` holds a second close for the same games (`home_spread_last`, `total_line_last`). The review reports the two spread closes are identical on 734 of 1,023 games and differ on 289 (maximum gap 5.5 points); the runner recomputes this before anything else. **Does the table change when the second close replaces the first?**

## Data and roles
- **Simulator outputs: not re-simulated.** The saved per-game outputs `data/backtests/gamesim_close_row1.parquet` to `row8.parquet` on branch `claude/project-thread-x3edr9` at commit `a00f287` (1,023 games, 2022-2025, weeks 2-18, 1,000 simulations per game, seed 101). The sha256 of each file is recorded in the results. Actual margin (`result`) and actual total (`total`) come from the same saved frames, so both closes are scored against identical outcomes. If a needed column is missing from a saved frame, it is taken from the pinned nflverse schedule snapshot (`data_snapshots/nflverse_cache_2026-12-10/schedules.parquet`, Project Files).
- **Second close:** `Data/lines.csv` of `greerreNFL/nfelomarket_data`, the version at the head of its default branch on the run day, recorded by commit SHA and sha256 in the results. Only that version is used. The review found that the author changed the file's 2024 closes on 2024-12-27 ("fixing post kickoff leakage"; 72 of 256 2024 spread closes and 83 totals differ between the versions), so a different version would give different numbers.
- **Not committed.** The file has no license grant and this repository is public. It is loaded at run time into session scratch; the results commit only aggregates, the SHA and the hashes, never per-game close numbers.
- **Season roles.** 2022-2025 were already used for the registered simulator confirm, the earlier totals test and the closing-line comparison. **This is a repeat look. No new pass or fail on the simulator is claimed from it; any result is a hypothesis for the held-out data.** The declared held-out data is 2026 weeks 14-18 (one frozen check, on or after 2027-01-13). It is not touched here. Using `lines.csv` as a second close in that check needs a dated amendment, committed before those weeks' results are read; this is Will's decision and is not made here (`lines.csv` already holds 2026 closes through week 15).
- **Disclosure of what was already seen.** The review computed, for these games, the margin MAE of the `lines.csv` spread close, 9.5391, against 9.5367 for the nflverse close, and the agreement counts above. No bet result, cover rate, ROI or T1 coefficient against the `lines.csv` close has been computed.
- No exploration phase: nothing is tuned and every choice below is fixed in advance.

## Preconditions (checked before any alternate-close result is read; any failure stops the run and is reported)
1. **Join.** Map our `LV`->`OAK` and `LA`->`LAR` (`LAC` is the same in both); join on game_id. All 1,023 games must match, with none dropped silently. The review found 126 games fail without the mapping.
2. **Sign.** `lines.csv` spreads are negative when the home team is favored; our `spread_line` is positive. Alternate close spread = `-home_spread_last`. Hand cases (below) test this.
3. **Identity.** Scoring the saved frames with their own nflverse closes reproduces the figures in `docs/gamesim_close_compare.md` for all eight rows (MAE, T1 coefficient, bets, cover/win rate, ROI at every threshold). Differences are reported; the alternate-close numbers are not read until this holds or the difference is explained.
4. **Plausibility.** Any game where the two spread closes differ by more than 7.0 points, or the two totals by more than 7.0, is listed and reported to Will before the run continues. No game is excluded for this.
5. **Known answers** (below) pass.

## What is scored (the alternate close replaces `spread_line` / `total_line` and nothing else)
Same definitions as `docs/gamesim_close_compare_preregistration.md`: fair margin and simulated total from the saved frames; MAE against actual; T1 (coefficient b on (fair - close) in `result = a + c x close + b x (fair - close)`; total version likewise); T3 bets on the side the simulator prefers when |fair - close| >= t, t in {0.5, 1.0, 1.5, 2.0, 3.0} for spreads and {1.0, 1.5, 2.0, 3.0} for totals; pushes excluded from rates and return 0. Season-week cluster bootstrap, 4,000 resamples, seed 7, 95% intervals.

**Prices.** Primary ROI is at flat -110 on both sides, for both closes, so the comparison isolates the line number and not the book's price. A secondary table uses the quoted prices: nflverse `home_spread_odds` / `away_spread_odds` / `over_odds` / `under_odds` for the first close, and the `lines.csv` last-set prices where both sides exist (columns read by header at run time, names recorded), -110 otherwise, with the count of games using the fallback.

## Primary hypotheses (the only ones with a pass rule)
Row **G3** (the registered confirm configuration), alternate close, threshold t = 1.5 (the originally registered one). Chosen by that rule, not by looking at which row or threshold scored best.

| | Statistic | H0 | Pass |
|---|---|---|---|
| H1 | Spread T3 ROI at t = 1.5, flat -110 | ROI <= 0 | one-sided cluster-bootstrap p |
| H2 | Total T3 ROI at t = 1.5, flat -110 | ROI <= 0 | same |
| H3 | Spread T1 coefficient b | b <= 0 | same |
| H4 | Total T1 coefficient b | b <= 0 | same |

One-sided p = (resamples with the statistic <= 0, plus 1) / 4,001. **Holm step-down at family alpha 0.05** over the four (`nflbet.quant.stats.holm_levels`); a hypothesis also needs 30+ bets (H1, H2) and bets in each of 4 seasons. Pass = rejected by Holm. Because 2022-2025 is a repeat look, a pass means "worth carrying to 2026 weeks 14-18", and a fail means "no support here"; either is a valid result.

**Power (arithmetic only, computed this session, not a forecast).** A bet at -110 breaks even at a 52.38% win rate; its per-bet profit has SD about 0.95. With the bet counts of the nflverse-close G3 rows at t = 1.5 (666 spread, 611 total; `docs/gamesim_close_compare.md`), the ROI that gives 80% power one-sided at Holm's smallest level (0.0125) is 11.4% (spread, win rate 58.4%) and 11.9% (total, 58.6%); at 0.05 it is 9.2% and 9.6%. For T1, using the registered G3 interval widths as a stand-in for the standard error (0.175 spread, 0.195 total), the coefficient with 80% power at 0.0125 is 0.54 and 0.60. The runner recomputes these from its own bet counts and standard errors. Because the two closes agree on most games, the two analyses are highly dependent and only the games where the closes differ can move the answer; the paired comparison below is limited to them.

## Descriptive outputs (no pass rule, no Holm)
1. Rows 1-8, spread and total, every threshold, both closes side by side (MAE, T1, bets, rate, ROI) as in the registered table.
2. Paired difference alternate minus first close: per-game |error| for spread and total (MAE difference with cluster interval), and per-threshold ROI difference.
3. Split by whether the two numbers are identical or differ (spread table split by the spread numbers, total table by the total numbers). The split is defined by the closes, not by results.
4. By season, and by `lines.csv` source label (`legacy`, `action-hq-consensus`, `draftkings`, `fanduel`, `manual`). `legacy` rows have no timestamp, so their timing is unknown and is labeled that way.
5. **Timing check.** For rows with a `lines.csv` last-set timestamp, whether it is after kickoff (nflverse `gametime`). A sensitivity table repeats the primary statistics without those games, and without all untimed (`legacy`) games. Reported, with no pass rule.
6. Distribution of the first-minus-alternate gap in the spread and total closes.

## Known answers (hand-built, run first)
- Fair = close gives no bets. Pushes, wins and profits hand-computed at -110 and at +150.
- Sign: home favored by 3 in `lines.csv` (-3.0) maps to +3.0; a hand-built game with `LV` joins to `OAK`.
- Identity: alternate close set equal to the nflverse close reproduces every registered figure exactly.
- Planted signal: simulated margin = actual margin, close = actual + 3 gives a 100% cover rate and T1 b near 1; all four hypotheses reject.
- Noise: fair = close + random noise independent of the result, 200 replicates, no hypothesis rejected more often than alpha allows (family-wise rate near or under 0.05).

## Not done here
No new simulation, no opening-line version (a separate approved test), no model fitting, no use of nfelo ratings, and no line shopping across the two closes. Any additional hypothesis needs a dated amendment before the data it uses is read.

## Output and next step
`docs/second_close_results.md` and `data/backtests/second_close.json` (aggregates, hashes and SHAs only). **Before running, Will decides:** (a) how the file reaches the session (he supplies it, or approves one download of `Data/lines.csv` from `greerreNFL/nfelomarket_data`, a repository outside this session's access scope); (b) the saved simulator outputs live on an unmerged branch, so the runner is built on a branch stacked on `claude/project-thread-x3edr9` or after it merges; (c) whether to add `lines.csv` as a named second close to the 2026 weeks 14-18 check by amendment.

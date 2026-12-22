# Simulator vs the opening line, 2024-2026: pre-registration (2026-12-17; written before any line or outcome data is fetched or read)

Requested by Will (2026-12-17, test 3 of the 18 approved nfelo-derived candidates). The question: **does the frozen game
simulator disagree with the Tuesday opening line in a way that is informative about the line's later movement, the final
result, or a bet at the opening number?** The simulator has only been compared with the close (`docs/gamesim_confirm.md`,
`docs/gamesim_close_compare.md` on the simulator branch) and with bet365 / ASB openers (T2, M2). This test uses a different opener:
the timestamped Tuesday pull in nfelomarket_data. **No outcome is predicted here.** "Nothing survives" is a valid result.

## What is already known (so the seasons below are labelled honestly)
- Simulator fair margins, results and closing lines for 2022-2025 were used in the registered confirm (spreads) and in the
  repeat-look closing comparison (spreads and totals); the 2024 and 2025 numbers are seen.
- bet365 / ASB openers were used for T2 (2022-2024) and for M2 on 2025 (`docs/gamesim_calibration.md`: 174 bets, 53.4% covers, ROI -0.8%, fail).
  The Tuesday-pull opener below is a different series for the same games, so 2024 and 2025 are **repeat looks, not fresh data**.
- From the audit report (read, not run, before this pre-registration): the file has 783 non-null opening totals and 783 timestamped opens
  (2023 week 21 through 2026 week 15), all on Tuesdays; the open equals the close on 30.9% of those rows; the file's open-line MAE vs result on
  1,010 of Will's 2022-2025 games is 9.7129. Those figures set the power assumptions in `docs/gamesim_open_power.md`; no game-level number was read.
- The same 2026 weeks 14-18 are also the held-out weeks of the simulator bundle check and of other threads from this batch. Each registered
  family is judged on its own, so the held-out weeks are looked at several times across the project; this is disclosed, not corrected for.

## Simulator (frozen, no refit)
**G3** as registered (`docs/gamesim_preregistration.md`, `data/backtests/gamesim_constants.json`, `gamesim_league.json`): team factors plus the QB and injury
layer, 1,000 simulations per game, seed 101, weeks 2-18, fair margin = mean simulated home margin, simulated total = mean simulated total.
Built exactly as in `scripts/gamesim_confirm.py`, extended to 2024-2026 with factors from earlier games only. **G2** (team factors only) is run alongside
and reported descriptively, not in the family. The step-C engine and the bundle configurations are not part of this test (they live on the simulator branch;
adding them would be a dated amendment before any outcome is read).
Disclosures that carry over: injury statuses are nflverse's weekly final report (a Friday-night view may differ); starting QBs are the recorded starters;
key-number behaviour is simplified (K2 failure); the simulator's mean total is below the close and actual in the earlier comparison.
Play-by-play, schedules, injuries, snaps and players come from the pinned cache `/mnt/project-files/data_snapshots/nflverse_cache_2026-12-10/` (SHA256SUMS) for 2015-2025
and 2026 weeks 1-12 (cache pbp 2026 runs through about week 13). 2026 weeks 14-18 need a fresh fetch after week 18; if nflverse's announced rebuild has reached the
load path by then, the data version difference is recorded and the simulator tables are not refit.

## Market data
- **Source:** `Data/lines.csv` of the public repository greerreNFL/nfelomarket_data, **loaded at run time from the pinned commit and never committed** (no license file; Will's rule against committing nfelo files).
  Only aggregated results and the file's SHA256 and commit id are committed. Pin = the repository's latest commit on the day of the data audit, recorded in a dated amendment before any result is joined.
  Must be after the 2024-12-27 "post kickoff leakage" fix (72 of 256 2024 closes differ across that fix).
- **Opening line:** `home_spread_open` and `total_line_open`: "Tuesday-morning pull" (the code's `define_open_set`), not the first number any book posted. The spread, total and price in one row can come from different books (`*_source` columns).
- **Closing line:** `home_spread_last`, `total_line_last` (last row within 15 minutes of the latest pre-kickoff row; kickoff proximity not checked by the file's code).
- **Eligible game:** season 2024-2026 regular season, week >= 2, with an open timestamp that is not null (stream era) and non-null open and close values for the market being tested. A game missing the needed value for one market stays in the other.
- **Joining:** game_id by (season, week, home, away) after mapping OAK to LV, SD to LAC, STL to LA, and LAR to LA. A game that does not join is listed, never guessed; if more than 2% of eligible games fail to join the run stops and is reported.
- **Sign check (no outcomes):** the sign convention of `home_spread_*` is fixed by requiring `home_spread_last` to equal the nflverse `spread_line` (home favored positive) exactly on a majority of joined games; if it matches only after negation, negate. Recorded in the audit.
- **Prices:** `lines.csv` carries a home-side open price for only some games and none for the away side or totals, so every bet is priced at **-110** at the opening number (primary). Sensitivity with the listed home price where present is descriptive only.
- **Outcomes:** nflverse schedule `result` (home margin) and `total`. Pushes return 0 and are excluded from cover rates.

## Order of work (each step committed before the next)
0. This document, the power script, committed first (done before any fetch).
1. **Runner and known-answer tests** (`scripts/gamesim_open_compare.py`, `tests/test_gamesim_open.py`) committed before the file is fetched: hand cases for push, win and loss at -110; a planted simulator equal to the actual margin gives O1 near 1 and a 100% cover rate; a simulator equal to the open gives no bets; a planted open-to-close drift toward the simulator is recovered by O2 and noise gives a coefficient near 0.
2. **Data audit (no outcomes):** fetch, record commit and SHA256, report coverage, join failures, timestamp days, sign check, source mix, missing-value counts by season. Dated amendment with the pin.
3. **Simulate** G2 and G3 for 2024, 2025 and 2026 weeks 2-12 (fair margins and totals only; no outcome join yet).
4. **Outcome join and descriptive runs** on 2024, 2025 and 2026 weeks 2-12.
5. **Held-out run, once**, on 2026 weeks 14-18, on or after 2027-01-13 and after confirming week 18 is complete in the schedule file.

## Seasons and roles
| Sample | Role | What may change after seeing it |
|---|---|---|
| 2024 weeks 2-18 | Exploration (repeat look) | Bugs in the runner and data-quality screens only, each written down as an amendment. No rule, threshold or pass criterion. |
| 2025 weeks 2-18 | Second look (repeat look; M2 saw 2025 bet365 openers) | Nothing. |
| 2026 weeks 2-12 | Descriptive, not seen with this opener | Nothing. |
| 2026 weeks 14-18 | **Held-out; the only verdict sample**, judged once | Nothing. Week 13 is in no sample. |
Nothing is tuned on any sample: the rules, thresholds and criteria below are fixed here. Results on 2024, 2025 and 2026 weeks 2-12 are reported with the same tables and carry no pass or fail.

## Tests (family of 6, Holm at 0.05 on the held-out sample)
Cluster = season-week; 10,000 bootstrap resamples, seed 7. One-sided p = (1 + number of resampled statistics <= 0) / (10,000 + 1) for O1 and O2, and (1 + number of resampled mean profits <= 0) / (10,000 + 1) for O3. Holm via `nflbet.quant.stats.holm`.
- **O1-spread, information beyond the open:** `result = a + c*open + b*(fair - open)`; statistic b.
- **O1-total:** `actual total = a + c*open total + b*(sim total - open total)`; statistic b.
- **O2-spread, line movement:** `(close - open) = a + b*(fair - open)`; statistic b (bet365 2022-2024 analogue gave 0.295 for G3; that is context, not a target).
- **O2-total:** `(close total - open total) = a + b*(sim total - open total)`; statistic b.
- **O3-spread, betting at the open:** where |fair - open| >= 1.5, bet the simulator's side at the opening spread at -110; mean profit per bet.
- **O3-total:** where |sim total - open total| >= 1.5, bet over if the simulator's total is higher, otherwise under, at the opening total at -110; mean profit per bet.
**Pass for a test:** its Holm-adjusted result is significant at 0.05 on the held-out sample **and** (for O3) there are at least 30 bets in total and at least one bet in each of the 5 held-out weeks (the 10-week rule used for full seasons cannot be met in 5 weeks, so it is replaced by this). A test with no bet or a missing market is reported as untestable.
**Family verdict:** each test passes or fails on its own; the report lists all six. Passing O2 says the line moved toward the simulator, not that a bet at the open wins; only O1 and O3 speak to the result.

## Descriptive items (same report, every sample, no pass/fail)
- MAE vs result of G2, G3, the open and the close on identical games (spread and total), by season; mean simulated, open, close and actual totals.
- Cover rate and ROI of O3 rules at thresholds 0.5, 1.0, 1.5, 2.0, 3.0; closing-line value (close minus open toward the bet side, in points) of every O3 bet.
- Sensitivity: listed home price where present; excluding games whose open and close come from different sources.
- Agreement of the file's open and close with ASB / nflverse numbers on the same games (counts only).

## Power (no game data; `docs/gamesim_open_power.md`, `scripts/gamesim_open_power.py`)
On about 80 held-out games and the assumptions listed in that document, the coefficient tests (O1) can only detect large true coefficients, and O3 with 30-80 bets can only detect cover rates far above break-even.
O2 has the most power of the six. **A fail on the held-out sample therefore means "cannot tell" for O1 and O3**, and the 2025 and 2026 weeks 2-12 tables are the larger descriptive samples beside it.
Assumptions that could be wrong (declared, not verified): sd of (sim - open) of 3.5-4.5 points, derived from the share of games with |fair - close| >= 1.5 in the confirm; the O2 residual ratio taken from the bet365 T2 interval; week clustering ignored.

## After
If anything passes, the rule is frozen as written and tracked forward before any use, labeled unvalidated; a betting rule needs its own tracker exception from Will. No betting claim is made by this document.

## Amendments

### Amendment 1 (2026-12-17, before any line or outcome data was fetched or read): expert-style review of this draft
Will asked (2026-12-17) that this test be drafted as an expert in both this repo and the field would draft it, and that the recommendation be followed. The review of the draft above (by me, against the repo's standing rules and what a market-modelling practitioner checks first) gave four changes. No rule, threshold, sample or pass criterion of the six tests changes.
1. **Information timing.** G3's QB and injury inputs are the recorded starters and the final weekly report, which are known by Sunday; the Tuesday pull may not have had them. Against the open, G3 therefore has information the open may not have had. **G2 (team factors only, no personnel input) is the information-matched comparison** and is promoted from "alongside" to a full second row: the same six statistics are computed for G2, reported next to G3, outside the Holm family (the family stays the six G3 tests).
2. **Paired control.** On the same eligible games, O1 and O3 are also computed against the **closing** line (the earlier T1 and T3 definitions), so the report says whether any open-line result is specific to the open rather than a property of these games. Descriptive.
3. **Pooled estimate.** Because the held-out sample cannot support the information and betting tests (see Power), the report adds one pooled estimate with interval for each of the six statistics over 2024, 2025 and 2026 weeks 2-12 combined. It is descriptive and carries no pass or fail; the verdict stays held-out only.
4. **Dispatch.** The held-out run uses a frozen runner: `scripts/gamesim_open_compare.py` and its settings are committed and tagged before the first held-out outcome is joined, and the held-out stage refuses to run before 2027-01-13 or if week 18 is incomplete in the schedule file.
Sources read for this amendment: this repository's documents only. Network and repository access: Will approved access that the sandbox blocks (2026-12-17); the nfelomarket_data repository is added read-only for the file.

### Amendment 2 (2026-12-17, after the data audit; no outcome column was read)
`docs/gamesim_open_audit.md`, `scripts/gamesim_open_compare.py audit`. Pin: greerreNFL/nfelomarket_data commit `6affd4f07f90670d1347eeaf1fb73444b80d9928` (2026-12-17 08:11 UTC), `Data/lines.csv` sha256 `139db62ffd0aacac9eb4f49129408269144106f1b5cf2a8fae0d256a09c50855`; the 2024-12-27 leakage fix is in its history. Findings that change wording, not rules:
- **Sign:** `home_spread_last` equals the nflverse `spread_line` on 0.4% of games and its negative on 79.4%, so the file is home-favored-negative. By the sign rule above, `home_spread_open` and `home_spread_last` are **negated** before use. Totals need no change.
- **Prices:** the file does have away spread prices and open over/under prices (the Market data section said otherwise, from the audit report). The primary rule stays **-110 at the opening number**; listed prices are used only in the registered sensitivity.
- **Coverage:** all 675 schedule games in the registered samples join (0 failures). Open spread and total are present for 243 of 256 games in 2024 (the 13 without are skipped for spread and total tests) and for all games in 2025 and 2026 weeks 2-12; every open timestamp is a Tuesday.

### Amendment 3 (2026-12-17, recorded with the first descriptive run; the held-out weeks have not been simulated or joined)
Frozen runner `scripts/gamesim_open_compare.py` and `src/nflbet/gamesim/open_compare.py` (10 known-answer tests pass). Results: `docs/gamesim_open_results_descriptive.md`, `data/backtests/gamesim_open_descriptive.json` (aggregates only).
- **Order disclosure.** The first descriptive run (commit ffb1c67) did not include the registered sensitivities (listed prices; open and close from the same source). They were added to the runner after I had seen that run's main tables, and the run was repeated; the main tables did not change. The sensitivities carry no verdict.
- **Reproduction.** G3 simulator MAE vs result on all 256 games was 10.143 (2024) and 10.423 (2025) against the registered confirm's 10.169 and 10.381; G2 10.396 and 10.500 against 10.424 and 10.503. The simulator constants are the same files. The differences are not explained (nflverse data revisions are one candidate, untested). The pinned cache is the 2026-12-10 snapshot.
- **Not yet done:** the agreement counts of the file's open and close with ASB / nflverse numbers, and the 2026 weeks 14-18 simulation and verdict.
- The CLV figures in the results file are in points toward the O3 bet side, unrounded.

### Amendment 4 (2026-12-17, at Will's request; committed before any new outcome is read)
Will (2026-12-17, in the thread about the joint table of waiting statistics): "Test weeks 1-14 not 14-18. Go for all." This replaces the held-out sample.
- **What had already been read.** The 2026 weeks 2-12 outcomes were read in the first descriptive run (Amendment 3, `docs/gamesim_open_results_descriptive.md`: all six tests, both simulators, closing-line controls). 2026 weeks 13 and 14 outcomes have not been read; the pinned 2026-12-10 snapshot's schedule file holds some week-13 results, but no week-13 outcome was joined. This change to the test sample is made after those looks, at Will's request, not before them. **The weeks 2-12 part of the new sample is therefore not unseen data**; only weeks 13 and 14 are.
- **New test sample:** 2026 regular-season weeks **2-14**. Week 1 is not included: this test's rule since the first version is week >= 2 for every sample (the simulator's inputs for a team's first game of the season are last season's numbers, which none of the registered samples use). Weeks 15-18 are not read by this test.
- **Rules unchanged:** same G3 simulator, same six tests (O1, O2, O3 for spread and total), same one-sided p rule, Holm at 0.05 over the six, run **once**. The O3 side condition becomes "at least 30 bets in at least 10 weeks" (the full-season rule; the sample now spans 13 weeks), replacing the 5-week wording written for weeks 14-18.
- **Reported alongside, descriptive:** weeks 13-14 alone (the unseen part), weeks 2-12 alone (as already reported), G2, the closing-line controls and sensitivities, as before. A change from the weeks 2-12 table to the weeks 2-14 table because of weeks 13-14 is shown by the weeks 13-14 row.
- **Data:** a fresh fetch of nflverse 2026 play-by-play, schedules, injuries, snaps and players and the latest `lines.csv` (new sha256 and commit recorded). Weeks 2-12 simulator outputs are reused from the pinned snapshot run; only weeks 13 and 14 are simulated from the fresh data. Differences between the fresh and pinned files for earlier games are counted and reported before any outcome is joined.
- **Power** at about 190 games: `docs/gamesim_open_power_n190.md` (computed from assumptions only, before the run).
- The earlier plan (2026 weeks 14-18 on or after 2027-01-13) is withdrawn for this test.

### Amendment 5 (2026-12-17, before any 2026 week 13 or 14 outcome is read; after the data fetch described in Amendment 4 showed an input gap)
- **What I found (inputs only, no outcome).** The pinned 2026-12-10 snapshot's injury and snap-count files end at season 2025 (checked: season 2015-2025). The descriptive run in Amendment 3 therefore simulated 2026 weeks 2-12 with the QB layer but **no injury layer** (every 2026 injury input was zero). Fresh nflverse files have 2026 injuries for weeks 1-15 and snap counts for weeks 1-14; their 2025 rows equal the snapshot's (row counts 6,068 injuries and 26,613 snaps).
- **Change (data completeness, not a rule change):** the single run on 2026 weeks 2-14 simulates **all thirteen weeks** with the fresh 2026 injuries and snap counts, so that G3 has its registered QB-plus-injury inputs for every game in the sample. Seasons through 2025 keep the pinned files. I made this decision after seeing the weeks 2-12 results of the first run; the first run's weeks 2-12 tables stay in the repository, and the final report shows how many weeks 2-12 fair margins changed and by how much. Injury statuses remain nflverse's weekly final report (disclosure unchanged).
- **Fresh versus pinned for earlier rows, before any outcome:** schedules for seasons before 2026 differ in id and odds-related columns and in temperature, wind and surface fields (columns the simulator does not read; the starting-QB id columns are identical); for 2026, 193 games had results in the snapshot and 208 now. The simulator therefore uses the pinned schedule rows for seasons before 2026 and the fresh rows for 2026. The 2026 nflverse closing `spread_line` differs from the snapshot on 35 games and `total_line` on 39; these columns feed only the sign check, not the tests.
- Everything else in Amendment 4 stands: sample weeks 2-14, six G3 tests, Holm 0.05, one run, O3 side condition at least 30 bets in at least 10 weeks.

### Amendment 6 (2026-12-17, before any 2026 week 13 or 14 outcome is read): data pin for the single run
`docs/gamesim_open_audit_final.md` (no outcome column read). nfelomarket_data commit `7f3175da5b6846da27d00637850a2e08f5f0f17e` (2026-12-17 14:36 UTC), `Data/lines.csv` sha256 `1a5c85c902287d3b411aa30b74d529f24923dc00218da93ff8738364be0daeae` (replaces the Amendment 2 pin for the run on 2026 weeks 2-14; seasons 2024 and 2025 are not part of the single run). All 192 schedule games in weeks 2-14 join; every game has open and close spread and total; every open timestamp is a Tuesday; sign rule applies (file equals the negative of nflverse `spread_line` on 81.8% of games). Fresh nflverse 2026 files are stored in a scratch cache; pre-2026 rows are the pinned snapshot. Single run command: `simulate /tmp/cache2 ... --heldout` then `analyze ... --heldout`.

### Result record (2026-12-17): single run on 2026 weeks 2-14 done
`docs/gamesim_open_results_heldout.md`, `data/backtests/gamesim_open_heldout.json`. Holm at 0.05 over the six G3 tests (192 games): O2-spread passes (p 0.0003, level 0.0083); O1-spread (p 0.325), O1-total (0.535), O2-total (0.602), O3-spread (0.701, 129 bets in 13 weeks) and O3-total (0.793, 120 bets in 13 weeks) do not pass. Weeks 2-12 of this sample were read before (Amendment 4). The weeks 13-14 sub-row has two clusters, so its bootstrap intervals are not meaningful. Weeks 2-12 fair margins in this run differ from the first descriptive run because 2026 injuries are now included and because a different game set changes the random draws (G2, which has no injury input, moved by 0.41 points on average in absolute value, which is the size of simulation noise at 1,000 runs); G3 moved by 0.69 on average. The run was made once; nothing was changed after seeing it.

# nfelo as an outside benchmark: Pre-registration (2026-12-17, awaiting Will's go)

Requested by Will (2026-12-17, approved test list for the nfelo repo review): put nfelo's published pre-game margin line
next to our frozen Elo and our simulator on the same games and compare margin error. Rules, samples and pass criteria
below are written before any nfelo ledger row, 2026 nfelo file, or 2026 game result is read for this test. No outcome is
predicted here. **Nothing is fetched or run until Will says go** (decision 1 below).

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

## Sample and the point-in-time rule
- **Confirm sample:** 2026 regular season weeks 2-18 (week 1 excluded, as in every earlier sample).
- **A game counts only if its ledger row provably pre-dates kickoff:** the first commit in the public nfelo git history that
  contains that `game_id` in `historic_projected_spreads.csv` has a commit time earlier than the nflverse kickoff
  (`gameday` + `gametime`, Eastern, converted to UTC). The value used is the row **as first committed**. Rows first
  appearing later, or whose history cannot be read, are dropped and counted. Sensitivity (descriptive): the latest row.
- The nfelo repo's history is fetched in full (the review showed a depth-1 clone hides it). If the history has been
  rewritten so that first-appearance times cannot be established, the test is reported "not testable" and nothing else is claimed.
- Games with no Elo output (or, for H2, no G3 output) are dropped and counted. Both tests use the same game set (the
  intersection) so that H1 and H2 are paired on identical games.
- **Minimum size:** if fewer than 100 games qualify, no test is run; the descriptive table only is reported.
- **Judged once**, after 2026 week 18 is complete and its results have loaded in nflverse. No interim run.

## Hypotheses (family of 2; Holm at 0.05)
Metric per game g: d_g = |Elo_g − m_g| − |nfelo_g − m_g| (H1) and d_g = |G3_g − m_g| − |nfelo_g − m_g| (H2), m = home
margin from the final score (ties and zero margins included). Positive d means nfelo has the smaller error.
- **H1:** mean d (Elo minus nfelo) differs from 0.
- **H2:** mean d (G3 minus nfelo) differs from 0.

**Test:** two-sided sign-flip permutation test on d_g (100,000 random sign vectors, seed 7); p-values go to the Holm helper
`nflbet.quant.stats.holm` (alpha 0.05). Reported with each: mean d, game-level bootstrap interval (2,000 draws, seed 7),
week-clustered bootstrap interval (descriptive; ~17 clusters), and the sign counts (games nfelo closer, games ours closer).
**Result labels:** "nfelo smaller error" (rejected, mean d > 0), "ours smaller error" (rejected, mean d < 0), "no difference
shown" (not rejected). "Nothing rejected" is a valid result. The permutation test, not a cluster bootstrap, carries the
verdict: the earlier batch-2 note shows the cluster bootstrap failed its null check at few clusters.

## Power (computed in this session, planning value only)
Planning SD of d_g = 3.06 points, from the review's 1,023-game interval (half-width of (-0.289, +0.086) ÷ 1.96 × √1,023).
That is a rough planning number from a different sample, not a forecast. Smallest true MAE difference detected with
80% power, two-sided:

| n games | alpha 0.05 | alpha 0.025 (Holm, first step) |
|---|---|---|
| 100 | 0.857 | 0.943 |
| 150 | 0.700 | 0.770 |
| 200 | 0.606 | 0.667 |
| 250 | 0.542 | 0.597 |

Differences smaller than these are not reliably detectable on a single season; a "no difference shown" is therefore not evidence of equality.

## Known answers first (synthetic data and hand cases; before any real nfelo or 2026 data)
1. Hand case: nfelo line −3.0 for the home team, final home margin +10, Elo fair +1: errors 7 and 9 (d = +2), sign and
   sign convention fixed by test; a home underdog line +2.5 gives predicted margin −2.5.
2. Team-code map: OAK→LV, LAR→LA, LAC→LAC and every other code in the nfelo files joins to our 32 codes with zero
   unmatched games on the 2022-2025 sample (join test written as a failing-loudly check).
3. First-appearance rule: on a synthetic git repository with known commit times, rows first committed before and after
   kickoff are classified correctly, a later edit of an included row does not change the value used, and a rewritten
   history is reported "not testable".
4. Planted signal: two synthetic forecasters, true error SDs differing by an amount whose MAE gap is 1.0, n = 250,
   permutation test rejects in ≥ 80% of 200 runs (planted SDs 10 and 7, correlated forecasters); identical-quality forecasters reject in 3-7% of 1,000 runs (alpha 0.05).
5. Holm helper: same cases as `tests/` for `nflbet.quant.stats`.

## Step 0: history audit (metadata only; Will, 2026-12-17: "Do the history check")
Before the revisions in the next commit, one audit is run to see which seasons the point-in-time rule can cover. It reads
**only** `game_id` and git commit times from the public nfelo history (`historic_projected_spreads.csv`, full history, no
nfelo code executed) and `season`, `week`, `gameday`, `gametime` from the nflverse schedule snapshot
(`data_snapshots/nflverse_cache_2026-12-10/schedules.parquet`); no score, margin, line or rating value is read or printed.
Output: per season and week, the number of games whose first-appearance commit is before kickoff, after kickoff, or absent;
the gap in hours between first commit and kickoff; the dates of any bulk commits that add many past games at once
(a backfill signature: more than 100 new game_ids in one commit). Rule for what it decides: a season counts as point-in-time
for the second-look sample only for the games the audit classifies as "before kickoff"; no other use of the audit.

## Decisions needed from Will before anything is fetched
1. **License.** nfelo's custom license allows reading, analysing and republishing outputs, and forbids running or
   modifying the code. This test loads its published CSVs and git history and never runs its code. Committed results
   contain only our own errors and aggregate statistics plus SHA-256 hashes of the inputs; the raw files stay in
   session scratch and an uncommitted bundle outside the public repo. Is that acceptable?
2. **Confirm sample.** 2026 weeks 2-18 under the point-in-time rule, judged once after week 18, as above. Alternatives
   (not the registered plan): a forward-only sample from week 16, or adding 2027.
3. **H2 sample.** G3 is run on 2026 games under frozen constants; it uses the same pbp snapshots as the simulator held-out
   check but is a separate run and does not touch that check's reserved weeks' results.

## Descriptive outputs (no pass/fail)
2022-2025 and 2026 tables of margin MAE and RMSE by season for nfelo (base and market-involved), Elo, G3, the nflverse
close and the `lines.csv` close; counts dropped by each rule; sensitivity with latest-row values; MAE by ledger version
label. Held-out reading of 2026 weeks 14-18 for the simulator bundle is not read or changed by this test.

## Files
- `docs/nfelo_benchmark_preregistration.md` (this file), committed first.
- `src/nflbet/quant/paired.py` and `tests/test_paired.py`: the paired permutation test and known-answer checks (synthetic only).
- Data loader and run script are written after Will's go and are not part of this commit.

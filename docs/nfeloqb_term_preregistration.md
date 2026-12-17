# nfeloqb's QB term against ours inside Elo + QB: Pre-registration (2026-12-17)

Requested by Will (2026-12-17, approved all 18 candidate tests from the nfelo-family repo review; this is test 13,
"nfeloqb's QB term against ours", one thread per test). Committed before any nfeloqb quarterback value, any
nfeloqb-based forecast, or any margin result for this test exists. No outcome data and no nfeloqb data file was read to
write this file. The only numbers quoted below come from committed files of earlier tests (batch 1, batch 3) or from the
agent review in the project folder, each named where used.

Idea source: the public greerreNFL/nfeloqb repository publishes a pre-game rating per quarterback (columns
`value_pre`, `current_value` in its `weekly_qb_states.csv`) fit on 2009 onward in one pass against quarterback game value
(a counting-stat score), not against margins. **No nfelo code or parameter value is used, copied or committed here, and no
nfelo file is committed.** The repository has no licence file, so its code is not copied; its published rating file is read
at run time into scratch space only (see "Data handling"). Whether that reading is acceptable is Will's decision, asked
before the run.

## Question
Inside the frozen batch 1 Elo + QB model, does swapping our quarterback rating (shrunk EPA per dropback from nflverse
play-by-play) for nfeloqb's published quarterback rating change the margin forecast, with everything else held fixed?

## What changes, and nothing else
Everything is the frozen batch 1 Elo + QB (`src/nflbet/ats/elo.py`, `scripts/batch1.py`, `qb_delta` in
`src/nflbet/gamesim/personnel.py`): K 25, home field 35, regression toward the mean, score model, recorded starter from
nflverse schedules (disclosed hindsight), the 4-game baseline window, and the same `qb_delta` construction (starter's
rating minus the dropback-weighted rating of the QBs who took the team's dropbacks in its previous 4 games, ratings as
of the game day). The single change is the function that turns a quarterback and a day into a rating:

- **Ours (frozen):** `QBRater.rating(qb, day)`: recency-weighted EPA per dropback, half-life 365 days, shrunk by 200
  dropbacks to the replacement level. Committed constants: q 400 Elo points per EPA/dropback, c 1/2, b 0.0868
  (`data/backtests/batch1_constants.json`).
- **nfeloqb arm:** rating(qb, day) = `current_value` (state after the game) of that quarterback's last row in nfeloqb's
  `weekly_qb_states.csv` whose game date is strictly before `day`. One rule for the starter and for the baseline
  quarterbacks, so both come from the same pre-game information. Unit: nfeloqb's value points. A quarterback with no
  earlier row gets the **debut level** = mean `value_pre` over the first row of each quarterback whose first row falls in
  2016-2020 (the analogue of our replacement level, fixed on the fit seasons only). A game where the starter id is
  missing gets delta 0 in both arms, as in ours.

Elo difference gets `+ q' · (delta_home − delta_away)` where `q'` is Elo points per nfeloqb value point.

Disclosed limits of this construction (not fixes to be tried): (1) nfeloqb's own pre-game forecast subtracts its team
offence value (`qb_adj`); that value is not in the published state file, so this arm uses nfeloqb's rating of the
quarterback with **our** 4-game-baseline delta instead. That isolates "which quarterback rating", not "nfeloqb's whole
forecast". (2) The offseason regression that nfeloqb applies at a quarterback's first game of a season is not reflected
by the carry-forward rule for quarterbacks returning from a different season. (3) The published file holds values from the
current model and configuration for all past seasons, so old rows are a recomputation, not what was published then; the
run records the git commit and SHA-256 of the file used. (4) nfeloqb's parameters were fit on seasons 2009 onward in one
pass with no holdout, against quarterback game value, not margin; which seasons the committed values saw is not recorded
in the repository (agent review, item 12 and UNKNOWN 2).

## Samples and seasons
- **Fit (parameters only): 2016-2020**, win-probability log loss, the same procedure as batch 1 (`fit()` in
  `scripts/batch1.py`): grid over `c ∈ {1/4, 1/3, 1/2, 2/3, 3/4, 1}` and the scale, then b by Poisson ML at the chosen
  values. Ours: scale q ∈ {0, 50, …, 1000} Elo per EPA/dropback; it should return the committed q 400, c 1/2, and if
  not, the refit values are used and the difference reported. nfeloqb arm: q' ∈ {0, 0.5, 1, 1.5, 2, 2.5, 3, 3.3, 4, 5,
  6, 8, 10, 12, 16, 20} Elo per value point (3.3 is the conversion nfeloqb publishes for its own value). Both arms get
  their own c from the same grid. 2021 is reported descriptively as the explore season (batch 1 convention). Grids are
  fixed here; nothing is added after any result.
- **Confirm sample A: 2005-2008**, regular season weeks 2-17 (about 960 games: 4 seasons at 240, from batch 1's 2,640 over
  11 seasons). These seasons are outside the window nfeloqb's optimizer scored (2009 onward), though they feed the
  quarterback states that 2009 starts from. Our term was already scored on them as part of batch 1 H4 (2005-2015).
- **Confirm sample B: 2022-2025**, regular season weeks 2-18 (n 1,023, as batch 3). Our term was scored here
  before (batch 3); nfeloqb's has not been. Its parameters may have seen these seasons' quarterback values.
- **Descriptive only (not in the family):** 2009-2015 weeks 2-17 (n 1,680, inside nfeloqb's fit window; a pooled
  look at all of 2005-2015 is also printed), and 2021.
- **2026 weeks 2-18 is the only held-out season for both terms.** Run once after week 18 is final (not before 2027-01-13)
  with the frozen constants and the same statistic, using a fresh nfeloqb file whose 2026 rows are pre-game by
  construction, labelled forward check and descriptive. It does not change a verdict, and nothing from 2026 outcomes is
  read before then.
- Ratings run forward from 1999 using only games before each forecast. Games with no nfeloqb row for a starter-day
  pair are handled by the debut-level rule above. A game that cannot be joined between nflverse and the nfeloqb file
  (team codes are mapped through the repo's `FRANCHISE` canon on both sides) is **dropped from every arm of that
  comparison**, and the count is reported; more than 2% dropped in a sample is flagged in the report.
- Playoffs update ratings but are not scored.

## Tests (family of 4, Holm at 0.05 family-wise; week-clustered bootstrap, 2,000 draws)
Statistic for each: paired per-game difference in absolute margin error; the forecast is the model's fair home margin as
in batch 1. With `EloQB_ours` and `EloQB_nfelo` the two arms, `Elo` plain Elo:
- **N1 nfeloqb term vs ours, sample A:** d = |EloQB_ours − margin| − |EloQB_nfelo − margin|. **Two-sided** p
  (twice the smaller tail share of the bootstrap draws).
- **N2 nfeloqb term vs ours, sample B:** same on 2022-2025, two-sided.
- **N3 nfeloqb term vs no QB term, sample A:** d = |Elo − margin| − |EloQB_nfelo − margin|, one-sided (pass: interval
  above 0).
- **N4 nfeloqb term vs no QB term, sample B:** same.
Holm: order the four p-values, compare the smallest with 0.05/4, the next with 0.05/3, and so on, stopping at the first
that fails. Intervals are reported at each test's own Holm level.

**Verdict rule (fixed now).** "The two terms differ" requires **N1 and N2 both to pass with the same sign**; the sign
says which term is lower in margin error. One sample passing and the other not is reported as "did not replicate".
N3 and N4 answer a separate question (does nfeloqb's term beat having none) and are reported whatever N1 and N2 do.
"Nothing passes" is a valid result.

## Secondary, descriptive only (no pass rule)
Margin MAE and win-probability log loss by season for Elo, ours and nfeloqb's; the fitted (q', c, b) and how far the
log loss moves across the q' grid; the correlation between the two arms' per-game deltas; the games where the two
forecasts differ most; counts of starters falling to the debut level and of dropped games. One further descriptive line:
on 2023-2025 weeks 2-18 only, the margin error of the full nfeloqb forecast as published (its quarterback adjustment
including team offence, from `qb_elos.csv`, converted at 25 Elo per point as its own code implies for home field),
beside the two arms. That conversion is a reading of its code, not a stated rule, so the line carries no verdict. Not
tested here: starter probabilities, rookie priors, weather or opponent adjustment of either term, combining the two
terms. Any of these would need its own registration.

## Power, stated in advance
- Reference from a committed file: batch 1 H4 (Elo + QB vs Elo, n 2,640) reports an interval of −0.0146 to +0.0466 at
  Holm level 0.025, implying a standard error of about 0.0156 points, SD per game about 0.80. The SD of the difference
  between two different quarterback terms is **not known** in advance; 0.80 is a planning reference only.
- At the strictest Holm level here (0.05/4 = 0.0125; z about 2.50 for the two-sided N1/N2, 2.24 one-sided for N3/N4) and
  80% power (z 0.84), the smallest difference reliably detected is about 3.34 × SE for N1/N2. With SD 0.80: sample B
  (n 1,023) has SE about 0.025 and a detectable difference of about 0.084 points; sample A (about 960 games) has SE about
  0.026 and about 0.086. For N3/N4 the factor is 3.08, about 0.077 and 0.080.
- Before either confirm sample is scored, the code computes the actual SD of the paired difference on the fit seasons
  2016-2020 and prints the revised detectable size; the registered tests do not change.
- Reading a fail: differences smaller than about 0.08 to 0.09 points of margin MAE would usually be missed. A fail means
  "no evidence at this size", not "no difference".

## Known answers first (synthetic data, before any real nfeloqb file or outcome is read)
1. **Hand case:** starter value 60; previous four games' quarterbacks 50 over 30 dropbacks and 40 over 10 dropbacks; the
   baseline is (50·30 + 40·10)/40 = 47.5 and delta 12.5. With q' = 2 and the away delta 0 the Elo difference gains 25.
2. **No look-ahead:** the rating on a given day uses only rows with a game date strictly before it; deleting a row and
   every later row leaves earlier ratings and forecasts unchanged, and a row dated the same day is never used.
3. **Debut and missing-id rules:** a quarterback with no earlier row receives the debut level computed from 2016-2020
   first rows only; a missing starter id gives delta 0 in both arms.
4. **Join:** a synthetic case with OAK/LV and LAR/LA codes joins on the franchise canon; an unjoinable game is dropped from
   all arms of the comparison and counted.
5. **Planted signal found:** a synthetic league where team margins depend on a known quarterback skill; one rating equals
   skill plus small noise, the other skill plus large noise. The head-to-head interval excludes 0 in the right direction in
   at least 90% of 200 synthetic runs, and the less noisy term beats plain Elo in at least 90%.
6. **Noise not found:** two ratings with the same signal and independent noise of the same size, or one rating used twice:
   the head-to-head interval contains 0 in at least 90% of 200 runs, and is exactly 0 for the same rating used twice.
7. **Reproduction:** the ours-arm refit on 2016-2020 reproduces the committed batch 1 constants (q 400, c 1/2) or the
   difference is printed before anything else runs.

## Data handling
- The nfeloqb `weekly_qb_states.csv` (and, for the one descriptive line, `qb_elos.csv`) are fetched from the public
  repository at run time into session scratch space, from a recorded commit; their git commit and SHA-256 are written to
  the report. They are never added to this repository. Committed outputs are aggregates only (counts, MAEs, intervals,
  fitted constants), not per-game nfeloqb-derived values.
- Our repo is public and nfeloqb has no licence file; Will decides before the run whether this reading is acceptable. If
  not, the test is not run.
- No schedule, cron or poller is added. The run is one manual dispatch.

## Run plan
1. This file is committed and a pull request opened (no merge until Will says so).
2. Code and the synthetic tests above go in a second commit (`scripts/nfeloqb_term.py`, `tests/test_nfeloqb_term.py`),
   still before any real nfeloqb file or margin is read for this test.
3. Will is asked before the real run. The fit, both confirm samples and the report are produced in one run, scored once;
   results go to `docs/nfeloqb_term_report.md` and `data/backtests/nfeloqb_term.json`.
4. The 2026 forward check follows after week 18 as a separate single run.

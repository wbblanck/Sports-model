# nfeloqb's QB term against ours inside Elo + QB: Pre-registration (2026-12-17, revised same day)

Requested by Will (2026-12-17, approved all 18 candidate tests from the nfelo-family repo review; this is test 13,
"nfeloqb's QB term against ours", one thread per test). Committed before any nfeloqb quarterback value, any
nfeloqb-based forecast, or any margin result for this test exists. No nfeloqb data file and no outcome data was read to
write this file. Numbers quoted below come from committed files of earlier tests (batch 1, batch 3,
`data/backtests/elo_confirm_games.csv`), from the agent review in the project folder, or from the nfeloqb git history
(commit dates, file names and one small diff only), each named where used.

**Revision note.** The first version (commit 0cb68f3) compared the two terms by paired margin MAE. Its own power
numbers showed it could only flag a difference of about 0.084 points, larger than the whole quarterback term's measured
gain over plain Elo (0.062 points on 2022-2025, batch 3; 0.016 on 2005-2015, batch 1 H4). Will asked how an expert of
this repo and of the field would draft the test; this version replaces the MAE head-to-head by forecast encompassing
regressions, fixes which seasons are outside nfeloqb's parameters from its git history, and uses point-in-time data for
the clean sample. Nothing was run in between.

Idea source: the public greerreNFL/nfeloqb repository publishes a pre-game rating per quarterback (`current_value`,
`value_pre` in `weekly_qb_states.csv`), fit in one pass on 2009 onward against quarterback game value (a counting-stat
score), not against margins. **No nfelo code or parameter value is used, copied or committed, and no nfelo file is
committed.** The repository has no licence file; its published rating file is read at run time into scratch space only
(see "Data handling"), after Will's decision.

## Question
Inside the frozen batch 1 Elo + QB model, does nfeloqb's published quarterback rating carry information about the
margin beyond our quarterback rating, does ours carry information beyond theirs, and does theirs add to having no
quarterback term?

## What changes, and nothing else
Everything is the frozen batch 1 Elo + QB (`src/nflbet/ats/elo.py`, `scripts/batch1.py`, `qb_delta` in
`src/nflbet/gamesim/personnel.py`): K 25, home field 35, season regression c = 1/2, score model, recorded starter from
nflverse schedules (disclosed hindsight), the 4-game baseline window, and the same `qb_delta` construction (starter's
rating minus the dropback-weighted rating of the QBs who took the team's dropbacks in its previous 4 games, ratings as of
the game day). Only the function that turns a quarterback and a day into a rating changes:

- **Ours (frozen):** `QBRater.rating(qb, day)`, recency-weighted EPA per dropback (half-life 365 days, shrunk by 200
  dropbacks to the replacement level). Committed constants q 400 Elo per EPA/dropback, c 1/2, b 0.0868
  (`data/backtests/batch1_constants.json`).
- **nfeloqb arm:** rating(qb, day) = `current_value` (state after the game) from that quarterback's last row in
  nfeloqb's `weekly_qb_states.csv` with a game date strictly before `day`; one rule for the starter and the baseline
  quarterbacks. A quarterback with no earlier row gets the **debut level**, the mean `value_pre` over each quarterback's
  first row where that row falls in 2016-2020 (analogue of our replacement level, fixed on the fit seasons only). A game
  with a missing starter id gets delta 0 in both arms. Player ids in the file are nflverse gsis ids (checked on its
  first data row).
- c is held at the frozen 1/2 for both arms; **only the scale q'** (Elo points per nfeloqb value point) is fit.

Disclosed limits (not fixes to be tried): (1) nfeloqb's own forecast also subtracts a team offence value (`qb_adj`) that
is not in the published state file, so this tests "which quarterback rating", with our baseline delta. (2) nfeloqb's
offseason regression at a quarterback's first game of a season is not reflected by the carry-forward rule for
quarterbacks returning from another season. (3) Rows for past seasons in the latest file are recomputed by the current
model; the point-in-time versions below address this for the clean sample. (4) Recorded starters are hindsight.

## Which seasons are outside nfeloqb's parameters (checked in its git history, 2026-12-17)
- `model_config.json` was committed three times: 28e4399 (2023-08-09), 8853aa5 (2024-12-05) and 71f4493 (2024-12-29),
  the last also restructuring the model ("object oriented model with additions for weather"). No later commit touches it.
- Since 2024-12-29 the commits to Python files changed only metadata, the Airtable starter entry, the Elo win-probability
  code and, in `data_loader.py`, one `.copy()` (b76fd54, 2025-04-11). `DataModels/`, `qb_model.py` (the rating state)
  and the value formula were not touched.
- So no committed parameter can have seen games after 2024-12-29: **the 2025 and 2026 seasons are outside its fit.** Which
  seasons up to 2024 the fit used is not recorded (its optimizer scores 2009 onward). It stores a dated copy of
  `weekly_qb_states.csv` at each update (68 commits since 2024-12-29; 31 between September and December 2025).

## Samples and seasons
- **Fit (parameters only): 2016-2020**, win-probability log loss, same procedure as batch 1 `fit()`: scale grid
  q' ∈ {0, 0.5, 1, 1.5, 2, 2.5, 3, 3.3, 4, 5, 6, 8, 10, 12, 16, 20} Elo per value point (3.3 is the conversion nfeloqb
  publishes), b by Poisson ML at the chosen scale. Ours is re-checked on its batch 1 grid and should return the
  committed q 400; if not, the refit value is used and the difference reported. 2021 is reported descriptively
  (batch 1 explore convention). Grids are fixed here.
- **Confirm sample A: 2005-2008**, regular season weeks 2-17 (about 960 games, 4 × 240 from batch 1's 2,640 over 11
  seasons). Outside the window its optimizer scored (2009 onward) but not outside its parameters' era; our term was
  already scored on these games in batch 1 H4.
- **Confirm sample B: 2025**, regular season weeks 2-18 (256 games, from `elo_confirm_games.csv`). Outside every nfeloqb
  parameter, and **point in time**: for each game the rating comes from the dated copy of `weekly_qb_states.csv` that was
  the newest commit before 00:00 UTC on the game's day, so only rows that existed then enter. The state rows hold state
  after each game, so this version matches rule R above exactly. The latest file is also scored and the two are compared
  (rows that differ are counted; no change to the verdict). If a game has no copy newer than its previous week, it is
  dropped from every arm and counted.
- **Descriptive only:** 2009-2015, 2021 and 2022-2024 (inside the years its fit may have seen), and 2005-2025 pooled.
- **2026 weeks 2-18** is the forward check: run once after week 18 is final (not before 2027-01-13) with the frozen q',
  using dated copies from before each kickoff; descriptive, no verdict. Pooled with 2025 it is the largest clean sample;
  the pooled 2025 + 2026 statistics are reported once then.
- Ratings run forward from 1999 using only games before each forecast. A game that cannot be joined between nflverse and
  the nfeloqb file (team codes mapped through the repo's `FRANCHISE` canon on both sides) is dropped from every arm of
  that comparison and counted; more than 2% dropped in a sample is flagged. Playoffs update ratings, not scored.

## Tests (family of 6, Holm at 0.05 family-wise, one-sided; week-clustered bootstrap, 2,000 draws)
The primary statistic is **forecast encompassing** (Fair-Shiller; Harvey-Leybourne-Newbold), on fair margins in points,
squared-error loss. Write `O` = EloQB with our term, `N` = EloQB with nfeloqb's, `E` = plain Elo (same constants).
- **E1(A), E1(B): does nfeloqb add to ours?** Regress `margin − O` on `(N − O)`; slope λ; pass: interval of λ above 0.
- **E2(A), E2(B): does ours add to nfeloqb's?** Regress `margin − N` on `(O − N)`; slope; pass: interval above 0.
- **E3(A), E3(B): does nfeloqb's term add to no term?** Regress `margin − E` on `(N − E)`; slope; pass: interval above 0.
Slopes are fitted by least squares with week-clustered resampling (no intercept; fair margins already carry home field).
Holm: order the six one-sided p-values (share of draws ≤ 0), compare the smallest with 0.05/6, the next with 0.05/5, and
so on, stopping at the first that fails. Intervals at each test's own Holm level.

**Verdict rule (fixed now).** Reported as a table of E1/E2 outcomes per sample: "nfeloqb adds" (E1 only), "ours adds"
(E2 only), "both add", "neither adds". A statement about the two terms needs the **same cell in A and B**; different
cells are reported as "did not replicate". E3 answers a separate question and is reported whatever E1 and E2 do.
"Nothing passes" is a valid result.

## Secondary, descriptive only
Reported next to every test, with intervals: paired margin MAE difference, paired squared-error difference
(Diebold-Mariano with the same clustering), win-probability log loss, by season, for E, O, N. The fitted q' and the log
loss across the grid; the correlation of the two deltas; games where O and N differ most; counts of debut-level starters
and dropped games. On 2025 and 2026 with dated copies: (a) the nfeloqb forecast as published (its win probability
`qbelo_prob1` from the dated `qb_elos.csv`) beside ours, log loss only; (b) the starter version: nfeloqb's listed expected
starter in the last copy before kickoff against the recorded starter, as the pre-game variant of both arms. Not tested
here: starter probabilities (`starter_certainty`), rookie priors, weather or opponent adjustment, combining the terms into
one. Each would need its own registration.

## Power, stated in advance
- Reference: residual SD of plain Elo's margin error on 2022-2025 is 12.886 points (recomputed from
  `elo_confirm_games.csv`, 1,023 games, MAE 9.964 as in batch 3). For an encompassing slope on a regressor Z the
  standard error is about σ/(SD(Z)·√n). **SD(Z) is not known before the fit**; the code prints it on 2016-2020 first.
- At Holm level 0.05/6 (one-sided z about 2.39) and 80% power (z 0.84) the smallest slope reliably detected is about
  3.23 × SE. In margin points per SD of Z: sample A (n about 960) SE 0.416, detectable about 1.34; sample B (n 256) SE
  0.805, detectable about 2.60. A slope is on a 0-to-1 scale (1 = the other term adds nothing), so a detectable value
  above 1 means the test cannot separate the terms in that sample: with SD(Z) of 1 point that would be 1.34 (A) and
  2.60 (B). For scale only: the review's descriptive SD of nfeloqb's published home-minus-away adjustment was 1.5 points
  (a different construction), which would give about 0.9 (A) and 1.7 (B). The revised detectable slopes are computed with
  the real SD(Z) and printed before any confirm sample is scored; the registered tests do not change.
- Sample B is small. Reading a fail: it says "no evidence at this size", especially for B; the pooled 2025 + 2026
  statistics after week 18 are the larger clean sample.

## Known answers first (synthetic data, before any real nfeloqb file or outcome is read)
1. **Hand case:** starter value 60; previous four games' quarterbacks 50 over 30 dropbacks and 40 over 10; the baseline is
   (50·30 + 40·10)/40 = 47.5, delta 12.5; with q' = 2 and the away delta 0 the Elo difference gains 25.
2. **No look-ahead:** the rating on a day uses only rows with a game date strictly before it, and in sample B only rows
   from copies committed before 00:00 UTC that day; deleting a row and every later row leaves earlier ratings and
   forecasts unchanged.
3. **Debut and missing-id rules:** a quarterback with no earlier row receives the debut level from 2016-2020 first rows
   only; a missing starter id gives delta 0 in both arms.
4. **Join:** a synthetic case with OAK/LV and LAR/LA codes joins on the franchise canon; an unjoinable game is dropped from
   all arms of the comparison and counted.
5. **Encompassing, planted signal:** margins built from a known mix, true quarterback effect = 0.7·A + 0.3·B + noise with
   A, B two noisy ratings. The slope in E1 is recovered within 0.15 of its true value in at least 90% of 200 runs,
   E1 and E2 both exceed 0 in at least 90% when each adds information, and only E2 does when B is pure noise.
6. **Noise not found:** one rating used twice gives Z = 0 and slope undefined (reported as such, no error); two ratings
   with independent noise and no signal give intervals containing 0 in at least 90% of 200 runs.
7. **Reproduction:** the ours-arm check on 2016-2020 reproduces the committed batch 1 constants, or the difference is
   printed before anything else runs.

## Data handling
- `weekly_qb_states.csv` and `qb_elos.csv` (and their dated copies) are fetched from the public repository at run time
  into session scratch space; the commit and SHA-256 of each file used are written to the report. They are never added to
  this repository. Committed outputs are aggregates only (counts, errors, slopes, intervals, fitted constants), not
  per-game nfeloqb-derived values.
- nfeloqb has no licence file and this repository is public; Will decides before the run whether this reading is
  acceptable. If not, the test is not run. (Reading the repository's commit dates, file names and one diff to fix the
  seasons above was done in session scratch; nothing was kept in the repo.)
- No schedule, cron or poller is added. The run is one manual dispatch.

## Run plan
1. This file is committed and a pull request opened (no merge until Will says so).
2. Code and the synthetic tests above go in a second commit (`scripts/nfeloqb_term.py`, `tests/test_nfeloqb_term.py`),
   before any real nfeloqb file or margin is read for this test.
3. Will is asked before the real run. The fit, both confirm samples and the report are produced in one run, scored once;
   results go to `docs/nfeloqb_term_report.md` and `data/backtests/nfeloqb_term.json`.
4. The 2026 forward check and the pooled 2025 + 2026 statistics follow after week 18 as a separate single run.

## Amendment 1 (2026-12-17, before any nfeloqb value, nflverse 2026 refresh or margin is read for this test)
Will said "Go for all" and "Test weeks 1-14 not 14-18" (2026-12-17 15:49 UTC, in the joint-Holm thread; relayed by the
coordinator). Consequences, fixed here:
1. **Timing.** The run happens now, not after week 18. The 2026 forward check uses regular-season **weeks 2-14** (week 1
   reported separately, descriptive), with dated copies from before each kickoff, descriptive, no verdict. 2026 weeks 15-18
   are not read. The pooled 2025 + 2026 weeks 2-14 statistics are reported with it, descriptive. Verdict samples stay A
   (2005-2008) and B (2025). The earlier "not before 2027-01-13" sentence is superseded; the later 2026 weeks 15-18 can
   be added in one further run after week 18.
2. **Data handling.** The earlier question to Will on licence is read as covered by "go for all"; the plan is unchanged
   (scratch read, no nfelo file committed, aggregates only). If Will objects the run result is deleted from the thread.
3. **Fixed implementation choices** (so none is made after seeing results): week-clustered bootstrap with cluster =
   season × week, 2,000 draws, seed 7, slopes through the origin; "newest copy before 00:00 UTC of the game's day" uses
   the commit time of `Other Data/weekly_qb_states.csv` in the public history; copies are read from a local blobless clone
   in scratch; 1999-2014 play-by-play and the 2026 refresh come from nflreadpy; team keys through the repo `FRANCHISE`.
4. **Descriptive item (b) of "Secondary"** (starter version from the dated `qb_elos.csv` expected starter) needs a name-to-id
   mapping that is not part of this registration; it is **not produced in this run** and stays a possible follow-up. Item (a)
   (published win probability, log loss only) is produced only if its columns join without a new rule; otherwise it is
   reported as not produced.
5. **Vintage age rule, fixed before any data is read:** a game uses the newest dated copy committed before 00:00 UTC of
   its day, and only if that copy is at most 8 days older than that moment; otherwise the game is dropped from every arm
   of the 2025 and 2026 samples and counted (its rating still updates Elo from the latest file).
6. **Known-answer item 6, clarified:** the literal wording ("independent noise, no signal") shares the term −O between
   the left side `margin − O` and the regressor `N − O`, so it is not a null. The null built is "truth is O, N is noise
   unrelated to the margin": the E1 interval contains 0 in at least 90% of 200 runs. Item 4's team-code join is not
   needed: nfeloqb rows are joined by gsis player id and date only. The tests are in `tests/test_nfeloqb_term.py`
   (8 pass), committed before any nfeloqb value or margin was read.

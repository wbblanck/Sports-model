# Starting value for first-time starting quarterbacks: Pre-registration (2026-12-17, amendment 1 same day)

Requested by Will (2026-12-17, approved all 18 candidate tests from the nfelo-family repo review; this is test 15,
"Rookie QB starting value", one thread per test). Committed before any quarterback outcome, draft-pick row or
play-by-play is read for this test. No outcome data was read to write this file or its amendment. The only number quoted
below is the repo's existing replacement level (-0.0665, `src/nflbet/gamesim/personnel.py` docstring), disclosed where used.

**Amendment 1 (2026-12-17, after Will asked how an expert of the repo and the field would draft this test and answered
"Yes" to seven fixes; still before any data is read).** Changes from the first commit: (1) benched quarterbacks are kept,
with weights; (2) outcome and team level are centred on the league mean of their season; (3) a combined draft-plus-team arm
joins and the family is rebuilt around "does one add to the other"; (4) a noise ceiling is printed before scoring; (5) the
p-values are exact-style sign-flip tests, with the bootstrap as the interval; (6) data is fetched into a checksummed snapshot
and the starter is cross-checked; (7) two outside sources are cited, to be read in full before the run. "First-year starter"
keeps the reading chosen in the first commit (see Definitions).

Idea source: the public nfeloqb repository starts a rookie quarterback from a log-linear function of his draft number and
his team's previous-season level. **No nfelo file, code, parameter value or output is used, copied or committed here.** The
constructions below are our own, built from nflverse play-by-play, schedules and draft picks (nfelo licences do not allow
running or copying their code).

## Question
Before a quarterback's first career start, which of these starting values predicts how he plays his first 100 dropbacks as a
starter best?
- **R, debut level:** one constant, the weighted mean outcome of past first-time starters (our current rule's idea).
- **D, draft slot:** a straight line in the natural log of his overall draft pick number.
- **T, team level:** a straight line in his team's previous-season EPA per dropback (all quarterbacks combined), relative to
  the league.
- **DT, both:** a plane in ln(pick) and team level (nfeloqb combines the two; here it answers whether each adds to the other).

Only quarterback outcomes are used. No spread, total or price data is read, so no betting season is consumed.

## Definitions (fixed now)
- **Dropback and EPA:** as `qb_games` in `src/nflbet/gamesim/personnel.py`: regular-season plays with `qb_dropback == 1`
  and non-null `qb_epa`; the quarterback is `passer_player_id`, else `rusher_player_id`; plays ordered by `game_id`, `play_id`.
- **League centring:** every dropback's `qb_epa` has the league mean `qb_epa` per dropback of its own regular season
  subtracted. "Centred EPA" below always means this. It removes the drift in passing efficiency between seasons, so a
  predictor fitted on 2000-2015 is not penalised for the level of 2016-2025.
- **Starter:** the recorded starter in nflverse schedules (`home_qb_id`, `away_qb_id`), the repo's convention (disclosed
  hindsight: the population is defined by who started). If a season has these ids null in more than 2% of regular-season
  games, the code reports the seasons and, for those seasons only, takes the quarterback with the most dropbacks in that
  team-game (the only fallback, fixed now). **Cross-check:** the schedule starter is compared with the quarterback who takes the team's
  first dropback of the game; the disagreement rate is reported by sample, and above 5% the verdict is labelled "starter
  source unsettled". The primary analysis uses the schedule starter either way.
- **First-time starter (the population):** a quarterback who (1) appears in nflverse draft picks (position QB, drafted
  1999 or later, so his whole career is inside the play-by-play that begins 1999), (2) has a first career regular-season
  start in a season within the sample below, and (3) takes at least **20** dropbacks in games he started, counting from
  his first start. Dropbacks as a reliever before that start are excluded from the outcome. Undrafted quarterbacks are
  excluded from the primary test (no draft slot exists) and appear only in the descriptive table below.
- **Reading of "first-year starter" used for the primary test:** the quarterback's first season as a starter, whether
  or not it is the season he was drafted. Rookie-season starters are a pre-declared subgroup, reported descriptively
  because the count may be too small to test alone.
- **Outcome y and weight w:** y is the mean centred EPA over his first up to 100 dropbacks in games he started (the 100th
  dropback may fall mid-game; plays are taken in order and the rest of that game is dropped); n is the number of
  dropbacks used, and **w = n** (so w is at most 100). Quarterbacks who were benched before 100 dropbacks stay in with
  their smaller n and weight. The count of those with n < 100 is reported.
- **Team level for T:** dropback-weighted mean centred EPA of all regular-season dropbacks by his team (franchise codes as
  `FRANCHISE` in `src/nflbet/gamesim/teams.py`) in the season before his first start; the team is the one he starts for.
  Nothing from the starter's own season enters it.
- **Draft pick number for D:** the overall pick number in nflverse draft picks; D uses ln(pick).
- **Matching:** draft picks to play-by-play by `gsis_id`. A first-time starter with no draft row (undrafted, or not
  matched; the two cannot be told apart by id) is excluded from the primary test and counted as a share of all first-time
  starters in the sample, with the first 20 names listed for hand inspection. A team with no previous season (an expansion
  team, or no dropbacks) gets team level 0 (league average) and is counted. If more than 25% of first-time starters in a
  sample have no draft row, the code reports it before scoring and the verdict is labelled "partial coverage".

## Data freeze (new)
nflverse announced rebuilt play-by-play models (EPA, win probability) on 2026-12-16, and the repo's frozen cache
(`data_snapshots/nflverse_cache_2026-12-10`, with SHA256SUMS) holds play-by-play only from 2015. Before any analysis:
1. Play-by-play for 1999-2014, draft picks and schedules for 1999-2025 are fetched once into a local snapshot, with SHA-256 of
   each file written to `data/backtests/rookie_qb_data_sha256.txt` and committed. Fetching is not reading: no row is
   inspected at that step.
2. The 2015-2025 play-by-play comes from the existing snapshot, its hashes checked against its SHA256SUMS.
3. The analysis loads only from these files; a hash mismatch stops the run. The snapshot is not committed (size); the hashes
   and the fetch script are, so an independent person can rebuild and verify it.

## Seasons
- **Fit and explore: first starts in 2000-2015.** Used only to fit the four predictors and for descriptive
  leave-one-season-out checks. Nothing else is chosen from it: the predictor forms below are fixed now.
- **Confirm (held out): first starts in 2016-2025.** Scored once, after the fitted constants are written to
  `data/backtests/rookie_qb_frozen.json` and committed.
- **Disclosure that the held-out sample is not fresh.** The repo's replacement level (-0.0665) was an aggregate mean over
  debuts in 2016-2020, so its authors saw an average of this kind of outcome there, but never per-quarterback values
  against a draft slot or team level. That constant is **not** used here: R is recomputed on 2000-2015 under the
  definition above. The frozen -0.0665 is shown only as a descriptive extra row (it is not league-centred, so it is
  shown on the uncentred outcome as well).
- **2026 is reserved.** First starts in 2026 are not in any verdict. After week 18 the frozen constants are applied once
  to 2026 first-time starters, reported as a descriptive forward check.
- Playoff games are excluded from dropbacks, team level and starts.

## Predictors (fitted on 2000-2015 only, then frozen)
All four by weighted least squares with weights w, one row per quarterback:
- **R:** y-hat = weighted mean of y.
- **D:** y-hat = a + b·ln(pick).
- **T:** y-hat = a + b·t, with t the team level.
- **DT:** y-hat = a + b·ln(pick) + c·t.
D and T have two fitted numbers, DT three and R one; this favours the larger models in the fit sample, which is why every
score is on the held-out sample. The correlation between ln(pick) and t on the fit sample is printed (high-drafted
quarterbacks tend to join weaker teams) so a reader can see how much the two overlap.

## Tests (family of 4, Holm at 0.05 family-wise, one-sided)
Statistic: the weighted mean over held-out quarterbacks of the paired difference in squared prediction error, weights w.
**p-value: a sign-flip permutation test** (under no difference, each quarterback's paired difference is equally likely to
have either sign): exact by enumeration when n ≤ 20, otherwise 100,000 random sign flips with a fixed seed; p is the share of
flips with a weighted mean at least as large as the observed one. A quarterback-level bootstrap (10,000 draws, fixed seed)
gives the reported interval; the pass decision uses Holm on the sign-flip p-values.
- **H1 D beats R:** d = (y − R)² − (y − D)².
- **H2 T beats R:** d = (y − R)² − (y − T)².
- **H3 draft slot adds to team level, DT beats T:** d = (y − T)² − (y − DT)².
- **H4 team level adds to draft slot, DT beats D:** d = (y − D)² − (y − DT)².
Holm: order the four p-values, compare the smallest with 0.05/4, the next with 0.05/3, then 0.05/2, then 0.05, stopping at the
first that fails. Intervals are reported at each test's own Holm level.

**D against T is descriptive**, not a test: the paired interval and sign-flip p-value for (y − T)² − (y − D)² are reported,
with no pass rule.

**Minimum sample (fixed now).** A verdict needs at least 30 held-out quarterbacks. With fewer, the run reports the numbers
and the verdict is "not evaluable". This count is printed before any prediction error is computed.

**Verdict rule (fixed now).** Each arm is judged by the tests above and nothing else. "Nothing passes" and "the held-out
sample was too small" are valid results. D or T is reported as better than the debut level only if its test against R
passes after Holm; DT is reported as adding to one input only if the matching H3 or H4 passes.

## Noise ceiling and power, stated in advance
- **Noise ceiling (printed on the fit sample before any held-out error is computed):** the within-quarterback standard deviation
  σ of centred EPA per dropback (pooled), the mean sampling variance σ²/n of y, the variance of y, and the share of the
  variance of y that is sampling noise. A predictor cannot explain that share, so a fail is read against it.
- **Power:** from leave-one-season-out paired differences on the fit sample the code prints the weighted standard
  deviation `sd` of the paired differences. The smallest difference reliably detected at the strictest Holm level
  (0.05/4 = 0.0125, z about 2.24) with 80% power (z 0.84) is about 3.08 × sd / √n_eff, with n_eff the held-out effective
  sample size (sum of w)² / (sum of w²). It is reported next to each interval; the registered tests do not change if it is
  large.
- A fail means "no evidence at this size", not "no effect".

## Secondary, descriptive only (no pass rule)
- Root mean squared error, mean absolute error, and weighted Spearman correlation of each predictor with y, held-out.
- The same table for the fit sample under leave-one-season-out, and the fitted coefficients with standard errors.
- Rookie-season starters only; first starts after a year or more on a roster; the same tests at 300 starter dropbacks
  (≥ 100 required for inclusion at that horizon).
- Undrafted first-time starters (R and T only; D has no value).
- How many eligible quarterbacks had n < 100, and their D and T predictions against those with n = 100, because
  quarterbacks who play badly are benched; the direction and size is reported, not corrected.
- The frozen -0.0665 constant as an extra row.
- The schedule-versus-first-dropback starter disagreement list.

## References (disclosure: not yet read in full)
- Wolfson, Addona and Schmicker (2011), "The Quarterback Prediction Problem: Forecasting the Performance of College
  Quarterbacks Selected in the NFL Draft", Journal of Quantitative Analysis in Sports 7(3). Only its abstract line was seen
  (quarterbacks drafted since 1997; outcomes games played and net points).
- Kevin Cole, "Preseason Bayesian Quarterback Rankings" (Unexpected Points, 2026-08-10). Only its free methodology section was
  read: prior from historical averages by draft position, updated with per-play evidence.
Both are read in full before the real run and a short note of what they report is added to the results. Any design change
they suggest is a dated amendment before the run, never after it.

## Known answers first (synthetic data, before any real data is touched)
1. **Hand case, first dropbacks:** a quarterback with starts of 40, 40, 40 dropbacks uses all of the first two and 20 of
   the third and ignores 10 relief dropbacks before the first start; one with 15 starter dropbacks is excluded; one with 50
   total has weight 50.
2. **Hand case, weighted fit:** five quarterbacks with y exactly on a line in ln(pick) are fit with b recovered exactly and
   error zero for D; R's error is the weighted sample variance; weights change a fit as a hand calculation says.
3. **League centring:** a synthetic league whose mean EPA per dropback drifts by season gives centred values with mean zero
   in every season.
4. **No look-ahead:** team level uses only the season before the first start; deleting every later game leaves earlier team
   levels and fitted constants unchanged.
5. **Planted signal found:** y = slope × ln(pick) + noise (noise sd 0.12 per quarterback at 100 dropbacks, larger with fewer),
   fit on 160 synthetic quarterbacks and held out on 60, slope -0.25: H1 passes in at least 80% of 200 synthetic runs and H2
   passes in no more than 10%. The same with a planted team-level slope of 4.0 (t has sd 0.1): H2 passes in at least 80%, H1 in
   no more than 10%. With both planted: H3 and H4 each pass in at least 80%. The sizes are large on purpose, because this
   checks the machinery, not the size of a real effect; rates at smaller slopes are printed in the report as a power curve.
6. **Noise not found:** y independent of pick and team level: no test passes in at least 90% of 200 runs.
7. **Sign-flip test:** exact enumeration matches a hand count on a four-quarterback case; under a symmetric null the p-value is
   at or below 0.05 in no more than about 5% of runs (checked at ≤ 8% over 500 runs).
8. **Selection case:** a synthetic league where weak quarterbacks are benched early keeps them in with smaller weights, and the
   report's n < 100 comparison finds them.

## Run plan
1. This file is committed first (pull request; no merge until Will says so).
2. Code and the synthetic tests above are written in a second commit, still before any real data is read for this test.
3. Will is asked before the real run. Stage zero fetches the snapshot and writes the hashes. Stage one fits on 2000-2015,
   prints the held-out count, noise ceiling and power line, and writes the frozen constants, which are committed before
   stage two scores 2016-2025 once. Results go to `docs/rookie_qb_report.md` and `data/backtests/rookie_qb.json`.

## Amendment 2 (2026-12-17, after stage 1, before stage 2 scores anything)
- **Stage 1 has run** (fit on 2000-2015, `data/backtests/rookie_qb_frozen.json`, hashes in `data/backtests/rookie_qb_data_sha256.txt`).
  A loader bug (hash-file key parsing) was fixed in `scripts/rookie_qb.py` first; no definition or test changed.
- **Partial-coverage rule triggered on the fit sample:** 44 of 171 first-time starters in 2000-2015 have no draft row (25.7%, above the 25% line).
  Per the rule above the verdict will carry the label "partial coverage". Part of this share is quarterbacks drafted in 1998 or
  earlier whose first start came after 1999 (the draft-year filter keeps 1999 and later only); the code does not separate them
  from undrafted players, as registered.
- **References could not be read in full:** the Wolfson et al. paper is behind a publisher restriction (abstract only was
  available) and the Cole PFF article is behind a paywall (first paragraphs only). The registered "read in full before the run"
  step cannot be met. This is disclosed rather than waived silently: the abstract's conclusion (draft position carries most of what
  teams know; pre-draft statistics add little) is recorded in the report as context, and no design change follows from it.

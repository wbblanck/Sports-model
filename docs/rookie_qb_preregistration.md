# Starting value for first-time starting quarterbacks: Pre-registration (2026-12-17)

Requested by Will (2026-12-17, approved all 18 candidate tests from the nfelo-family repo review; this is test 15,
"Rookie QB starting value", one thread per test). Committed before any quarterback outcome, draft-pick row or
play-by-play is read for this test. No outcome data was read to write this file. The only number quoted below is the
repo's existing replacement level (-0.0665, `src/nflbet/gamesim/personnel.py` docstring and committed constants), which
is disclosed where used.

Idea source: the public nfeloqb repository starts a rookie quarterback from a log-linear function of his draft number and
his team's previous-season level. **No nfelo file, code, parameter value or output is used, copied or committed here.** The
constructions below are our own, built from nflverse play-by-play, schedules and draft picks (nfelo licences do not allow
running or copying their code).

## Question
Before a quarterback's first career start, which of three starting values predicts how he plays his first 100 dropbacks as a
starter best?
- **R, debut level:** one constant, the mean EPA per dropback of past quarterbacks' first 100 dropbacks (our current rule).
- **D, draft slot:** a straight line in the natural log of his overall draft pick number.
- **T, team level:** a straight line in his team's previous-season EPA per dropback (all quarterbacks combined).

Only quarterback outcomes are used. No spread, total or price data is read, so no betting season is consumed.

## Definitions (fixed now)
- **Dropback and EPA:** as `qb_games` in `src/nflbet/gamesim/personnel.py`: regular-season plays with `qb_dropback == 1`
  and non-null `qb_epa`; the quarterback is `passer_player_id`, else `rusher_player_id`; plays ordered by `game_id`, `play_id`.
- **Starter:** the recorded starter in nflverse schedules (`home_qb_id`, `away_qb_id`), the repo's convention (disclosed
  hindsight: the population is defined by who started). If a season has these ids null in more than 2% of regular-season
  games, the code stops and reports the seasons; the only fallback, fixed now, is the quarterback with the most
  dropbacks in that team-game.
- **First-time starter (the population):** a quarterback who (1) appears in nflverse draft picks (position QB, drafted
  1999 or later, so his whole career is inside the play-by-play that begins 1999), (2) has a first career regular-season
  start in a season within the sample below, and (3) takes at least 100 dropbacks in games he started, counting from
  his first start. Dropbacks as a reliever before that start are excluded from the outcome. Undrafted quarterbacks are
  excluded from the primary test (no draft slot exists) and appear only in the descriptive table below.
- **Reading of "first-year starter" used for the primary test:** the quarterback's first season as a starter, whether
  or not it is the season he was drafted. Rookie-season starters are a pre-declared subgroup, reported descriptively
  because the count may be too small to test alone.
- **Outcome y:** mean `qb_epa` over his first 100 dropbacks in games he started (the 100th dropback may fall mid-game; plays
  are taken in order and the rest of that game is dropped).
- **Team level for T:** dropback-weighted mean `qb_epa` of all regular-season dropbacks by his team (franchise codes as
  `FRANCHISE` in `src/nflbet/gamesim/teams.py`) in the season before his first start; the team is the one he starts for.
  Nothing from the starter's own season enters it.
- **Draft pick number for D:** the overall pick number in nflverse draft picks; D uses ln(pick).
- **Matching:** draft picks to play-by-play by `gsis_id`. Quarterbacks who cannot be matched are excluded and counted;
  if more than 10% of otherwise eligible first-time starters are unmatched in either sample, the code reports it before
  scoring and the verdict is labelled "partial coverage".

## Seasons
- **Fit and explore: first starts in 2000-2015.** Used only to fit the three predictors and for descriptive
  leave-one-season-out checks. Nothing else is chosen from it: the predictor forms below are fixed now.
- **Confirm (held out): first starts in 2016-2025.** Scored once, after the fitted constants are written to
  `data/backtests/rookie_qb_frozen.json` and committed.
- **Disclosure that the held-out sample is not fresh.** The repo's replacement level (-0.0665) was an aggregate mean over
  debuts in 2016-2020, so its authors saw an average of this kind of outcome there, but never per-quarterback values
  against a draft slot or team level. That constant is **not** used here: R is recomputed on 2000-2015 under the
  definition above. The frozen -0.0665 is shown only as a descriptive extra row.
- **2026 is reserved.** First starts in 2026 are not in any verdict. After week 18 the frozen constants are applied once
  to 2026 first-time starters with 100 starter dropbacks, reported as a descriptive forward check.
- Playoff games are excluded from dropbacks, team level and starts.

## Predictors (fitted on 2000-2015 only, then frozen)
- **R:** y-hat = mean of y over the fit sample.
- **D:** y-hat = a + b·ln(pick), ordinary least squares, one row per quarterback.
- **T:** y-hat = a + b·(team prior-season EPA per dropback), ordinary least squares.
Same loss, same rows, same freeze for all three. D and T have two fitted numbers and R one; this is disclosed because it
favours D and T in the fit sample, which is why every score is on the held-out sample. A combined D + T model is a
descriptive extra only (see below) and is not part of the tests.

## Tests (family of 4, Holm at 0.05 family-wise, one-sided)
Statistic: the paired difference in squared prediction error per quarterback on the held-out sample, with a
quarterback-level bootstrap (10,000 draws, seed fixed in code; each quarterback appears once, so a draw is a
resample of quarterbacks).
- **H1 D beats R:** d = (y − R)² − (y − D)². Pass: the interval is above 0.
- **H2 T beats R:** d = (y − R)² − (y − T)².
- **H3 D beats T:** d = (y − T)² − (y − D)².
- **H4 T beats D:** d = (y − D)² − (y − T)².
Holm: order the four bootstrap p-values (share of draws ≤ 0), compare the smallest with 0.05/4, the next with 0.05/3, then
0.05/2, then 0.05, stopping at the first that fails. Intervals are reported at each test's own Holm level. H3 and H4
cannot both pass.

**Minimum sample (fixed now).** A verdict needs at least 30 held-out quarterbacks. With fewer, the run reports the numbers
and the verdict is "not evaluable". This count is printed before any prediction error is computed.

**Verdict rule (fixed now).** Each predictor is judged by the tests above and nothing else. "Nothing passes" and "the
held-out sample was too small" are valid results. A predictor is reported as better than the debut level only if its test
against R passes after Holm; a pass of H3 or H4 is the only evidence that D and T differ.

## Secondary, descriptive only (no pass rule)
- Root mean squared error, and Spearman correlation of each predictor with y, on the held-out sample.
- The same table for the fit sample under leave-one-season-out, and the fitted a, b of D and T with their standard errors.
- Rookie-season starters only; first starts after a year or more on a roster; the same tests at 300 starter
  dropbacks (≥ 300 required).
- Undrafted first-time starters (R and T only; D has no value), and the share of eligible quarterbacks dropped by the
  100-dropback rule with their D and T predictions, because quarterbacks who play badly are benched and so leave the
  sample; the direction and size of that selection is reported, not corrected.
- The combined model y-hat = a + b·ln(pick) + c·(team level), fitted on 2000-2015.
- The frozen -0.0665 constant as a fourth row.

## Power, stated in advance
- The size of the held-out sample is not known until the run. The minimum is 30 (above). Before any held-out error is
  computed, the code prints from the fit sample (leave-one-season-out paired differences): the standard deviation `sd` of
  the paired squared-error differences, and the smallest difference reliably detected at the strictest Holm level
  (0.05/4 = 0.0125, z about 2.24) with 80% power (z 0.84), which is about 3.08 × sd / √n with n the held-out count. That
  number is reported in the results next to each interval; the registered tests do not change if it is large.
- A fail means "no evidence at this size", not "no effect". With about 30-60 quarterbacks and one noisy outcome each, only
  large differences in squared error can pass; this is stated here rather than assumed.

## Known answers first (synthetic data, before any real data is touched)
1. **Hand case, first 100 dropbacks:** a quarterback with starts of 40, 40, 40 dropbacks uses all of the first two and 20 of
   the third, and ignores his 10 relief dropbacks before the first start; one with 90 starter dropbacks is excluded.
2. **Hand case, fit:** five quarterbacks with y exactly on a line in ln(pick) are fit with b recovered exactly and
   prediction error zero for D; R's error is the sample variance.
3. **No look-ahead:** team level uses only the season before the first start; deleting every later game leaves earlier team
   levels and fitted constants unchanged.
4. **Planted signal found:** y generated from a known slope on ln(pick) plus noise; H1 passes in at least 80% of 200
   synthetic runs at a sample size of 60, and H2 does not pass in more than 10%.
5. **Noise not found:** y independent of pick and team level; no test passes in at least 90% of 200 runs.
6. **Same for team level:** a planted slope on team level makes H2 pass in at least 80% of runs.

## Run plan
1. This file is committed first (pull request; no merge until Will says so).
2. Code and the synthetic tests above are written in a second commit, still before any real data is read for this test.
3. Will is asked before the real run. Stage one fits on 2000-2015, prints the held-out count and power line, and writes the
   frozen constants, which are committed before stage two scores 2016-2025 once. Results go to
   `docs/rookie_qb_report.md` and `data/backtests/rookie_qb.json`.

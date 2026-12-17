# Opponent-defense adjustment of QB ratings: Pre-registration (2026-12-17)

Requested by Will (2026-12-17, approved all 18 candidate tests from the nfelo-family repo review; this is test 16,
"Opponent defense on QB ratings", one thread per test). Committed before any adjusted QB rating, defense rating or
adjusted Elo + QB forecast exists, and before any play-by-play is read for this test. No outcome data was read to write
this file. The only numbers quoted below come from committed files of earlier tests (batch 1, batch 3), each named where used.

Idea source: the public nfeloqb repository adjusts a quarterback's game for the defense he faced before updating his
value. **No nfelo file, code, parameter value or output is used, copied or committed here.** The construction below is
our own, built from nflverse play-by-play and the frozen Elo + QB code already in this repo (nfelo licences do not
allow running or copying their code).

## Question
Does rating a quarterback on EPA per dropback *adjusted for the pass defenses he faced* improve the margin forecast of
the frozen Elo + QB model, compared with the same model using unadjusted ratings?

## What changes, and nothing else
Everything is the frozen batch 1 Elo + QB (`src/nflbet/ats/elo.py`, `scripts/batch1.py`, `qb_delta` in
`src/nflbet/gamesim/personnel.py`): K, home field, score model, starter source, shrinkage constants D (365 days) and KQ
(200 dropbacks), the 4-game baseline window, and the replacement level (taken from the existing frozen
`gamesim_constants.json`, not recomputed). The single change is the per-game quantity fed to `QBRater`: each QB-game's
EPA sum `s` over `n` dropbacks is replaced by `s_adj = s − λ · n · Def(opponent, game day)`.

**Defense rating, built only from games strictly before the QB's game day.** For team T on day d, over all
regular-season dropbacks against T before d (any QB), weights `w = 0.5^((d − day) / Dd)`:
`Def_T(d) = Σ_T w·(s − L·n) / (Σ_T w·n + Kd)`, where `L = Σ_all w·s / Σ_all w·n` is the league mean EPA per dropback
under the same weights. Positive = weaker pass defense than average. Shrunk toward 0 (league average) by `Kd` dropbacks.
The same adjusted values feed both the starter's rating and the dropback-weighted baseline of the team's previous 4 games.

Known limitation, disclosed: `Def` is one pass over unadjusted allowed EPA. It is not solved jointly with the QB
ratings, so a defense that faced strong quarterbacks is credited slightly as weak. Joint estimation is a different
construction and is not part of this test.

## Samples and seasons
- **Fit (parameters only): 2016-2020**, by win-probability log loss, the same procedure as batch 1. 2021 is reported
  descriptively as the explore season (batch 1 convention). Exploration is only for choosing the parameters below.
- **Baseline (unadjusted) refit** on 2016-2020 with batch 1's grid (q ∈ {0, 50, …, 1000} × c ∈ {1/4, 1/3, 1/2, 2/3, 3/4, 1},
  b by Poisson ML). It should return the committed q 400, c 1/2 (`data/backtests/batch1_constants.json`); if it does
  not, the refit values are used and the difference is reported.
- **Adjusted:** with c fixed at the baseline's value, search q over the same grid and (Dd, Kd, λ) over
  Dd ∈ {180, 365, 730} days × Kd ∈ {200, 600, 1800} dropbacks × λ ∈ {0.5, 1.0}; b refit by Poisson ML at the chosen
  values. The 18 settings and the grid are fixed here; nothing is added after any result.
- **Confirm sample A: 2005-2015**, regular season weeks 2-17 (n 2,640 games, as batch 1 H4).
- **Confirm sample B: 2022-2025**, regular season weeks 2-18 (n 1,023 games, as batch 3).
- Ratings run forward from 1999 using only games before each forecast, so fitting on later seasons leaks nothing into
  pre-game ratings. Risk disclosed: parameters fit on 2016-2020 may suit 2005-2015 worse (rules and scoring changed).
- **Disclosure that these seasons are not fresh.** The unadjusted Elo + QB forecasts were already scored on both
  samples (batch 1 H4 on 2005-2015, batch 3 on 2022-2025). The *adjusted* forecasts have never been computed on either,
  so the paired comparison is new, but neither sample is untouched. Starting QB is the recorded starter (disclosed
  hindsight, as in earlier tests).
- **2026 weeks 2-18 is the only clean held-out season.** Not used in any verdict. After week 18, run once with the
  frozen constants, same statistic, reported as descriptive and labelled forward check.
- Playoffs update ratings but are not scored.

## Tests (family of 4, Holm at 0.05 family-wise, one-sided; week-clustered bootstrap, 2,000 draws)
Statistic for each: paired per-game difference in absolute margin error. Margin forecast = the model's fair home
margin, as in batch 1.
- **C1 adjusted vs unadjusted Elo + QB, sample A:** d = |EloQB − margin| − |EloQBadj − margin|. Pass: interval above 0.
- **C2 adjusted vs unadjusted Elo + QB, sample B:** same on 2022-2025.
- **C3 adjusted Elo + QB vs plain Elo, sample A:** d = |Elo − margin| − |EloQBadj − margin|.
- **C4 adjusted Elo + QB vs plain Elo, sample B.**
Holm as in batch 1: order the four one-sided bootstrap p-values (share of draws ≤ 0), compare the smallest with 0.05/4,
the next with 0.05/3, and so on, stopping at the first that fails. Intervals are reported at each test's own Holm level.

**Verdict rule (fixed now).** "The adjustment helps" requires **both C1 and C2 to pass**. C3 and C4 answer a separate
question (does the adjusted QB term beat having none) and are reported whatever C1 and C2 do. "Nothing passes" is a valid
result; one sample passing and the other not is reported as "did not replicate".

## Secondary, descriptive only (no pass rule)
Win-probability log loss, margin MAE by season, the fitted (Dd, Kd, λ, q) and how much the log loss moved across the 18
settings, the spread of adjusted vs unadjusted starter ratings, the games where the adjusted and unadjusted forecasts
differ most. Not tested here: the current game's opponent as a matchup term, receiver or offensive-line adjustments,
other pass-defense rating methods. Any of these would need its own registration.

## Power, stated in advance
- The comparison pairs two near-identical models, so the per-game spread of differences should be smaller than for
  models that differ more. Reference from a committed file: batch 1 H4 (Elo + QB vs Elo, n 2,640) reports an interval of
  −0.0146 to +0.0466 at Holm level 0.025, which implies a standard error of about 0.0156 points (SD per game about 0.80).
- At the strictest Holm level here (0.05/4 = 0.0125, z about 2.24) with 80% power (z 0.84), the smallest difference
  reliably detected is about 3.08 × SE. Using 0.0156 as an upper reference for the SE, that is about 0.048 points of
  margin MAE on sample A. Sample B has 1,023 games, so its SE is larger by about the square root of 2,640 / 1,023, about
  1.6, and its detectable difference is about 0.077. Before the confirm samples are scored, the code will compute the
  actual paired SE on the fit seasons and print it; if it is far from 0.0156, the revised detectable size is reported in
  the results, with the registered tests unchanged.
- Consequence for reading a fail: differences smaller than about 0.05 (sample A) and 0.08 (sample B) points would
  usually be missed. A fail means "no evidence at this size", not "no effect".

## Known answers first (synthetic data, before any real play-by-play is touched)
1. **Hand case, no decay or shrink:** one defense allows +0.20 EPA per dropback above the league over 1,000 dropbacks;
   a QB game of s = 10 over n = 40 with λ = 1 gives s_adj = 10 − 40 × 0.20 = 2.0.
2. **No look-ahead:** deleting a game and every later game leaves all earlier defense ratings and adjusted QB ratings
   unchanged; a game's own dropbacks never enter its own defense rating.
3. **Planted signal found:** a synthetic league with known QB skills where some QBs face systematically soft schedules.
   The adjusted ratings should correlate with true skill better than unadjusted in ≥ 90% of 200 seasons.
4. **Noise not found:** with every defense equal, adjusted and unadjusted ratings agree within rounding, and the paired
   MAE difference's interval contains 0 in ≥ 90% of 200 synthetic runs.
5. **Defense rating recovery:** a planted defense effect of 0.15 EPA per dropback is recovered within 25% on a
   synthetic league.

## Run plan
1. This file is committed and merged-ready first (a pull request, no merge until Will says so).
2. The code and its synthetic tests (items above) are written after that, in a second commit, still before any real
   play-by-play is read for this test.
3. Will is asked before the real run. The fit, both confirm samples and the report are produced in one run; results go
   to `docs/qb_opp_defense_report.md` and `data/backtests/qb_opp_defense.json`. The confirm samples are scored once.

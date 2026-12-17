# Opponent-defense adjustment of QB ratings: Pre-registration (v2.1, 2026-12-17)

Requested by Will (2026-12-17, approved all 18 candidate tests from the nfelo-family repo review; this is test 16,
"Opponent defense on QB ratings", one thread per test). **v2 (same day, before any data was read):** Will chose to add
a joint-estimation arm and a QB-level test to v1 (decision card, 2026-12-17 06:24 UTC). **v2.1 (same day):** item 6 of the known answers reworded after the first synthetic run (see the amendment note before "Run plan"); no real data involved. Committed before any real adjusted QB
rating, defense rating or adjusted Elo + QB forecast exists, and before any real play-by-play is read for this test. No outcome
data was read to write this file. The only numbers quoted below come from committed files of earlier tests (batch 1,
batch 3), each named where used.

Idea source: the public nfeloqb repository adjusts a quarterback's game for the defense he faced before updating his
value. **No nfelo file, code, parameter value or output is used, copied or committed here.** The constructions below are
our own, built from nflverse play-by-play and the frozen Elo + QB code already in this repo (nfelo licences do not
allow running or copying their code). Published methods consulted for design only (abstract or post read, no code
used): a ridge-regularized Bradley-Terry model that estimates blockers and rushers jointly (arXiv 2604.01491), and
Goldberg 2020 (Open Source Football), which adjusts team EPA in one pass with the opponent's lagged rating and names joint
estimation as further work. The Pelechrinis paper that Goldberg cites was not read.

## Question
Does rating a quarterback on EPA per dropback *adjusted for the pass defenses he faced* (a) improve the margin forecast of
the frozen Elo + QB model, and (b) predict that quarterback's own next-game EPA per dropback better than the unadjusted
rating? Two ways of adjusting are tested.

## Arms (the only thing that varies; everything else is the frozen batch 1 Elo + QB)
Frozen from batch 1 (`src/nflbet/ats/elo.py`, `scripts/batch1.py`, `qb_delta` in `src/nflbet/gamesim/personnel.py`): K,
home field, score model, starter source, shrinkage constants D (365 days) and KQ (200 dropbacks) of the unadjusted
rating, the 4-game baseline window in `qb_delta`, and the replacement level r0 (from `gamesim_constants.json`, not
recomputed). All arms rate quarterbacks on EPA per dropback (`qb_epa`, regular season) and feed `qb_delta` the same way.

- **U (unadjusted):** the frozen batch 1 rating.
- **P (one pass).** Each QB-game's EPA sum `s` over `n` dropbacks becomes `s_adj = s − λ · n · Def(opponent, game day)`.
  For team T on day d, over all regular-season dropbacks against T before d (any QB), weights
  `w = 0.5^((d − day) / Dd)`: `Def_T(d) = Σ_T w·(s − L·n) / (Σ_T w·n + Kd)`, where `L = Σ_all w·s / Σ_all w·n`. Positive =
  weaker pass defense than average; shrunk to 0 by `Kd` dropbacks. `QBRater` then uses `s_adj` in place of `s`
  (same 365-day decay, KQ 200, prior r0), for the starter and for the dropback-weighted baseline of the previous 4 games.
  Known limitation, disclosed: `Def` uses unadjusted allowed EPA, so a defense that faced strong quarterbacks is credited
  slightly as weak.
- **J (joint ridge).** Defenses and quarterbacks are estimated together. At each (season, week), fit on all QB-games dated
  before the first game of that week, weighted by `n · 0.5^((d0 − day)/DJ)` (d0 = that first day), rows older than four
  years given zero weight: `y_g − r0 = a_QB(g) + b_DEF(g) + e`, with `y_g` the game's EPA per dropback, weighted least
  squares, ridge penalties `λq Σ a²` with `λq = 200` (the unadjusted rating's KQ, not tuned) and `λd Σ b²`, and the defense
  effects constrained to average 0 (dropback-weighted) by an added constraint row so the league level cannot sit on the
  defenses. A quarterback's rating is `r0 + a_QB` (a quarterback with no rows in the window is rated r0), used for the
  starter and the 4-game baseline exactly as in U. Positive `b` = weaker defense. Same-game rows are never in the fit.

## Samples and seasons
- **Fit (parameters only): 2016-2020**, by win-probability log loss, the same procedure as batch 1; 2021 is reported
  descriptively as the explore season (batch 1 convention).
- **U refit** on 2016-2020 with batch 1's grid (q ∈ {0, 50, …, 1000} × c ∈ {1/4, 1/3, 1/2, 2/3, 3/4, 1}, b by Poisson ML).
  It should return the committed q 400, c 1/2 (`data/backtests/batch1_constants.json`); if not, the refit values are
  used and the difference reported.
- **P:** c fixed at U's value; q over the same grid; (Dd, Kd, λ) over Dd ∈ {180, 365, 730} days × Kd ∈ {200, 600, 1800}
  dropbacks × λ ∈ {0.5, 1.0} (18 settings). **J:** c fixed; q over the same grid; (DJ, λd) over DJ ∈ {180, 365, 730} ×
  λd ∈ {200, 600, 1800} (9 settings). b refit by Poisson ML at the chosen values. Grids are fixed here; nothing is added
  after any result. The settings are chosen by win log loss only; the QB-level tests below use the same chosen settings
  and are never tuned.
- **Confirm sample A: 2005-2015**, regular season weeks 2-17 (n 2,640 games, as batch 1 H4).
- **Confirm sample B: 2022-2025**, regular season weeks 2-18 (n 1,023 games, as batch 3).
- Ratings run forward from 1999 using only games before each forecast, so fitting on later seasons leaks nothing into
  pre-game ratings. Risk disclosed: parameters fit on 2016-2020 may suit 2005-2015 worse (rules and scoring changed).
- **Disclosure that these seasons are not fresh.** The unadjusted Elo + QB forecasts were already scored on both samples
  (batch 1 H4 on 2005-2015, batch 3 on 2022-2025). The P and J forecasts and ratings have never been computed on either,
  so the paired comparisons are new, but neither sample is untouched. Starting QB is the recorded starter (disclosed
  hindsight, as in earlier tests).
- **2026 weeks 2-18 is the only clean held-out season.** Not used in any verdict. After week 18, run once with the frozen
  constants, same statistics, reported as descriptive and labelled forward check.
- Playoffs update ratings but are not scored.

## Tests (family of 8, Holm at 0.05 family-wise, one-sided; week-clustered bootstrap, 2,000 draws)
Margin tests (statistic: paired per-game difference in absolute margin error of the fair home margin, as batch 1):
- **M1 P vs U, sample A:** d = |EloQB_U − margin| − |EloQB_P − margin|. Pass: interval above 0.
- **M2 P vs U, sample B.**
- **M3 J vs U, sample A.**
- **M4 J vs U, sample B.**

QB-level tests (the component on its own). Sample: every regular-season game of a quarterback with at least 15 dropbacks,
weeks 2 onward, in the same seasons as samples A and B. Target `y_g`: that game's raw EPA per dropback. Prediction: the
quarterback's pre-game rating from the arm (U, P or J; for U, P the rating `QBRater` returns for the starter on that day;
for J the fit at that week), no other input. Statistic: weight `n_g` times the paired drop in squared error,
`d_g = n_g · [(y_g − R_U)² − (y_g − R_X)²]`, averaged over games and divided by the mean `n_g`.
- **Q1 P vs U, sample A seasons; Q2 P vs U, sample B seasons; Q3 J vs U, sample A seasons; Q4 J vs U, sample B seasons.**
  Pass: interval above 0. The next opponent's quality is not in the rating; it adds noise to both arms alike.

Holm as in batch 1: order the eight one-sided bootstrap p-values (share of draws ≤ 0), compare the smallest with 0.05/8,
the next with 0.05/7, and so on, stopping at the first that fails. Intervals are reported at each test's own Holm level.

**Verdict rules (fixed now).** For each arm X ∈ {P, J}, separately:
- "X helps the margin forecast" requires both of its margin tests (P: M1 and M2; J: M3 and M4) to pass.
- "X improves the quarterback rating" requires both of its QB-level tests (P: Q1 and Q2; J: Q3 and Q4) to pass.
One sample passing and the other not is reported as "did not replicate". "Nothing passes" is a valid result. P and J are not
tested against each other; their results are reported side by side.

## Secondary, descriptive only (no pass rule, not in the Holm family)
Each arm's Elo + QB against plain Elo on both samples (the earlier C3/C4 idea, moved here to keep the family at 8);
win-probability log loss; margin MAE by season; the chosen (Dd, Kd, λ) or (DJ, λd) and q, and how far win log loss moved
across settings; spread of adjusted vs unadjusted starter ratings; the games where the arms differ most; the correlation
of P's defense ratings with J's `b` effects. Not tested here and needing their own registration: the current game's
opponent as a matchup term; adjusting at play level with game-situation filters; receiver and line adjustments; testing
information beyond the closing line.

## Power, stated in advance
- Margin tests. Reference from a committed file: batch 1 H4 (Elo + QB vs Elo, n 2,640) reports an interval of −0.0146 to
  +0.0466 at Holm level 0.025, which implies a standard error of about 0.0156 points. The arms differ less from U than U
  differs from plain Elo, so this is used as an upper reference for the SE. At the strictest Holm level here
  (0.05/8 = 0.00625, z about 2.50) with 80% power (z 0.84), the smallest difference reliably detected is about 3.34 × SE:
  about 0.052 points of margin MAE on sample A. Sample B has 1,023 games, so its SE is about 1.61 times larger and its
  detectable difference about 0.084.
- QB-level tests. No committed reference exists for the SD of these paired differences. Before any confirm sample is
  scored, the code computes the paired SE of Q1-Q4 on the fit seasons 2016-2020 and prints the detectable size at 0.05/8
  and 80% power; those numbers are written into the report as the registered power statement. The same is done for
  M1-M4 on 2016-2020 and compared with 0.0156; if far apart, the revised detectable sizes are reported with the registered
  tests unchanged.
- Consequence for reading a fail: smaller differences than the stated sizes would usually be missed. A fail means "no
  evidence at this size", not "no effect".

## Known answers first (synthetic data, before any real play-by-play is touched)
1. **P hand case, no decay or shrink:** one defense allows +0.20 EPA per dropback above the league over 1,000 dropbacks; a
   QB game of s = 10 over n = 40 with λ = 1 gives s_adj = 10 − 40 × 0.20 = 2.0.
2. **J hand case:** one QB-game, weight 40, `y − r0 = 0.5`, `λq = λd = 200`, constraint row off: a = b = 40 × 0.5 / (2 × 40 + 200)
   = 0.0714. With the constraint row on, the defense effect is 0.
3. **No look-ahead (P and J):** deleting a game and every later game leaves all earlier defense ratings, adjusted QB ratings
   and J fits unchanged; a game's own dropbacks never enter its own defense rating or its week's J fit.
4. **Planted signal found:** a synthetic league with known QB skills where some QBs face systematically soft schedules.
   The P and J ratings should correlate with true skill better than U in ≥ 90% of 200 seasons.
5. **Joint vs one pass on a planted confound:** a synthetic league where one group of defenses faces only weak QBs and
   another only strong QBs, with known defense effects. Report P's and J's recovery error of the defense effects over
   200 seasons (no pass rule; this checks the code does what the design says).
6. **Noise not found (v2.1 wording):** with every defense equal, `lam = 0` reproduces U exactly; the fitted defense effects
   average within 0.01 of 0 over 200 runs; the QB-level paired 95% interval for P and for J lies above 0 (a spurious gain)
   in at most 20 of 200 runs (nominal 5); and the mean paired difference is within 0.001 of 0.
7. **Defense recovery:** a planted defense effect of 0.15 EPA per dropback is recovered within 25% by both P and J on a
   synthetic league.

**Amendment note (v2.1, synthetic data only).** Item 6 originally read "adjusted and unadjusted ratings agree within rounding, and the
paired interval contains 0 in at least 90% of 200 runs". Both halves were mis-specified: with equal defenses P still estimates
a noisy defense rating, so its ratings cannot match U to rounding, and "contains 0" also counts a small loss from estimating
the adjustment as a failure. The first synthetic run (seed 7, 200 leagues) gave, for P, 15 intervals below 0, 179 containing 0
and 6 above 0, and for J 8, 183 and 9, with mean paired differences of -3e-5 (P) and -8e-6 (J). The code was not changed. Item 6
now tests what the verdict rules use: spurious gains. The real tests, Holm family and pass rules are unchanged.

**Amendment (2026-12-17, Will: "Test weeks 1-14 not 14-18").** The 2026 forward check covers weeks 2-14 (week 1 has no pre-game
rating history for the scored statistics), run on 2026-12-17 with the frozen constants, descriptive only, not in the Holm family or
the verdicts. Results: `docs/qb_opp_defense_forward_2026.md`. The final scoring of M1-M4 and Q1-Q4 ran once on 2026-12-17
(`docs/qb_opp_defense_report.md`).

## Run plan
1. This file is committed and merged-ready first (pull request, no merge until Will says so).
2. The code and its synthetic tests (items above) are written after that, in a second commit, still before any real
   play-by-play is read for this test.
3. Will is asked before the real run. The fit, both confirm samples and the report are produced in one run; results go to
   `docs/qb_opp_defense_report.md` and `data/backtests/qb_opp_defense.json`. The confirm samples are scored once.

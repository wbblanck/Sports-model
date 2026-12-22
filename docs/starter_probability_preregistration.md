# Quarterback who plays, as a probability: pre-registration (2026-12-17, before any outcome is read)

Requested by Will (2026-12-17, nfelo candidate test 14). **A backtest and a record-only prospective log of one input
change. It changes no engine, forecast, tracker or live record, and nothing here is a pick or advice.** No outcome of
any game used below has been read for this test. Only column names and season ranges of the cached nflverse files
were looked at while writing it. Amendment 1 (2026-12-17, Will's "Yes", still before any outcome): outcome changed
from the recorded starter to dropback share, a pre-specified uncertain-game subset, a win-probability test, a rolling
refit and an nfelo comparator added.

## Question
Our margin models name one starting quarterback per team-game (the recorded starter, which is hindsight, or the
"expected" starter of batch 3, a single name). This test asks whether giving each team a **probability over the
candidate quarterbacks** (read as each one's expected share of the team's dropbacks) and averaging the margin
forecast over them forecasts who plays and the game's margin better than naming one quarterback. Results are
reported in either direction.

## Seasons and roles
| Sample | Role |
|---|---|
| 2017-2021, weeks 2-18 | Explore: fit the probability model and sigma, set the power numbers. |
| 2022-2025, weeks 2-18 (1,023 games) | Confirm, run once. A repeat look: batch 3 already ran Elo+QB on these games with the recorded and the expected starter (disclosures). |
| 2026 weeks 2-12 | Not used (the cached injury table ends in 2025). |
| 2026 weeks 14-15 | Not used here (reserved for the simulator bundle's held-out check; no pre-kickoff snapshots guaranteed). |
| 2026 weeks 16-18 | Prospective log, record only, described below. |
Week 1 is excluded (no earlier game that season). Regular season only.

## Inputs (all dated before the game)
Per team-game, the **candidates** are every quarterback who took a dropback for the team in its previous 4 games that
season (pbp, as `personnel.qb_games`) plus every quarterback on the nflverse injury report for the team that week
(position QB). At most 5 are kept (most recent dropback share first, ties by smaller id). One extra candidate,
**OTHER** (a quarterback with no record in the window), has its own intercept and no features.
Features of candidate j (the **status-only set**, frozen as primary):
`share` (j's share of the team's dropbacks in the previous 4 games), `last` (j had the most dropbacks in the team's
previous game, 0/1), `out` (report status Out or Doubtful, 0/1), `quest` (status Questionable, 0/1).
Backtest statuses are the last nflverse injury row of the player-week (as batch 3); a row whose `date_modified` is after
the game's kickoff is dropped and counted (timing guard). Prospective statuses come from the ESPN injuries endpoint
(`nflbet.sources.injuries.parse`) with this frozen mapping: Out, Doubtful, Injured Reserve, Suspension, Physically Unable
to Perform -> `out`; Questionable (and Day-To-Day, if it appears) -> `quest`; anything else -> neither. The
practice-participation columns of the nflverse table have no ESPN counterpart, so a variant with them
(`share, last, out, quest, dnp, limited`) is **reported, not tested**.

## Outcome: who plays
For each team-game, the realized share of the team's dropbacks of each quarterback (pbp, the whole game; a quarterback
outside the candidates counts as OTHER). This scores who actually drove the offense, so a starter hurt early is not
counted as the quarterback of the game. The recorded starter (nflverse schedules) is a secondary label, reported only.

## Probability model (frozen before any 2022+ output)
Conditional logit over the candidates of one team-game: P(j) = softmax(w . x_j), OTHER with an intercept, L2 penalty
lambda = 1 on the feature weights (not on the OTHER intercept), fixed, not tuned. Fitted by maximum likelihood on
2017-2021 weeks 2-18 with the realized dropback shares as soft labels (weighted log likelihood). Weights and sigma are
written to `data/backtests/starter_prob_constants.json` and committed before the confirm run **and before the first 2026
game it is used on**.

## Margin model and arms
Margin model: batch 1 Elo + QB with its frozen constants (`data/backtests/batch1_constants.json`: k 25, h 35, c 0.5,
q 400, b 0.0868), through `ats.elo` and `gamesim.personnel` as in `scripts/batch1.py`. The rating path (the updates
between weeks) is run once with the recorded starter, the batch 1 convention, and is **identical in every arm**; the
arms differ only in the quarterback term used to forecast a game: `qb_delta` = rater rating of the candidate minus the
team's previous-4-game dropback-weighted rating. OTHER takes the rater's unseen-quarterback rating (the replacement
prior). A game's forecast `fair` is computed for each pair of home and away candidates (`scripts/batch1.py` `elo_frame`).
- **R (recorded starter)**: hindsight, reference only, not in any test.
- **E (expected starter)**: batch 3 rule (`ats.tdfg.expected_starters`), one name per team, all the weight on it.
- **S (probability model's top candidate)**: argmax of P, one name (reported, not tested; separates a better pick from
  using the probabilities).
- **P (mixture)**: home candidate probabilities times away candidate probabilities (independent across teams),
  forecast = sum of probability x `fair` over the pairs.
The home margin is Normal(`fair` of the pair, sigma), sigma = residual standard deviation of arm E on 2017-2021 weeks
2-18, one value for all arms; the arm P density and win probability are the probability-weighted mixtures.

## Uncertain games (pre-specified subset)
Most team-games have one near-certain candidate, where P and E agree. **U** = games in which either team's top
candidate has P below 0.90 under the frozen model. The threshold is fixed here. The tests below are run on U; the same
four on all games are reported, not in the family.

## Tests (confirm sample, run once) and Holm
Paired by game; games resampled with replacement, 10,000 resamples, seed 7; one-sided p for "P better than E"; Holm
step-down at 0.05 over the family of four (`quant.stats.holm_levels`), all on U.
- **T1 who-plays cross-entropy**: per team-game, -sum_j share_j log P(j) with P from model P, against the same with E's
  distribution (E's pick gets the fit-season rate h of the pick having most dropbacks, the remainder spread equally over
  the other candidates and OTHER; floor 1e-9). Team-games with no E pick are dropped from both sides and counted.
- **T2 margin squared error**: mean (result - forecast)^2, E minus P (positive favors P).
- **T3 margin log score**: mean log density of the home margin, P minus E.
- **T4 win-probability log loss**: games with a nonzero result, E minus P.
**Pass** = T1 and T2 both rejected under Holm over {T1, T2, T3, T4}. T3 and T4 are in the family and reported, not
required. Anything else is "not shown"; that is a valid result.
Reported, not tested: mean absolute error of R, E, S, P; the same four on all games; reliability table of the top
candidate's probability in deciles, Brier score with its decomposition and the calibration slope, against a base-rate
forecast (the explore-season rate); the number of team-games in U and with 2+ candidates above 0.05; the practice-status
variant; the recorded-starter label version of T1; **rolling refit**: weights refit on all seasons before each of
2022, 2023, 2024, 2025 (from 2017), T1 to T4 recomputed, to show whether the frozen 2017-2021 fit matters.

## Power (stated before the confirm run)
Games outside U give the same forecast in P and E and are excluded from the family, so the family's sample is U. On
the explore seasons, before the confirm run, write `docs/starter_probability_power.md` with: the number and share of
games in U; the paired SD of each test's per-game difference; the standard error and the smallest difference with 80%
power one-sided at the Holm levels (2.8 x SE at 0.05, wider at the lower levels), scaled to the confirm-sample size of
U (the share of U in explore times 1,023 games); the same for the prospective sample of about 45 games. The confirm run
is not started until that file is committed. If the power file shows the confirm sample cannot resolve a difference of
0.5 points of squared error, that is stated in the result; the run still goes ahead once, on Will's word.

## Validation before any outcome is read (known answers)
1. If every candidate set is one candidate with p = 1 on the recorded starter, P equals R to the last digit; on E's pick,
   P equals E.
2. Hand case: two home candidates with p 0.7/0.3 and `qb_delta` +0.10/-0.20, one away candidate, reproduces the
   hand-computed mixture forecast, mixture log density and mixture win probability.
3. Planted signal: synthetic candidate sets where the quarterback who plays is drawn from a known softmax; the fit
   recovers the weights within two standard errors. Noise: statuses assigned independent of who plays; the `out`/`quest`
   weights are within two standard errors of zero and the fit does not beat the share-only baseline out of sample.
4. Look-ahead guard: replacing every row dated on or after a game with random values leaves that game's candidate
   probabilities unchanged; an injury row stamped after kickoff is dropped.
5. The Holm helper and the bootstrap reproduce a hand case (a known p-value set; a planted mean shift found, a zero
   shift not).
6. Cross-entropy on soft labels: a team-game with shares 0.6/0.4 and P = 0.6/0.4 gives the entropy of (0.6, 0.4).

## Prospective log (2026 weeks 16-18; record only, no test, no pick)
Before each game's kickoff a manual run (no schedule, no pinger) saves the ESPN injury snapshot and the candidate
probabilities from the frozen constants to `data/starter_prob/2026_wk<NN>.csv` (candidate, probability, status, kickoff
time, snapshot time), committed. (Dated note 2026-12-22, before the first log: the run may also be a step of the timer-started
"Refresh all" run, on the first run of the week with a game within 90 minutes, docs/scheduler.md. Nothing else changes.) A game with no snapshot dated before its kickoff is excluded and counted. After week 18
the same arms are graded against the realized dropback shares and the final margin. About 45 games contain only a few
quarterback changes, so the log is descriptive: counts of games in which the dropback leader was not the top candidate,
cross-entropy, Brier of the top candidate's probability, mean squared error of R, E, S, P, no p-value. The 2026 pbp for
the candidate shares is fetched fresh; no 2026 outcome is read until after week 18.
**Outside comparator (descriptive):** nfeloqb's `qb_elos.csv` publishes `starter_certainty` in dated snapshots from
2026-10-20. For 2026 weeks 16-18 only, read at run time from its public repository's git history (never copied or
committed), a snapshot counts only if its commit time is before the game's kickoff; its certainty for the listed
starter is scored the same way (Brier of the starter it names starting) next to model P. nfelo's licence permits reading
and analyzing outputs; ingesting the file is unresolved, so only the values for these games and only in a computed
summary are kept. If Will withdraws the permission, this block is dropped.

## Disclosures
- Batch 3 (docs/batch3_report.md) ran the expected starter on 2022-2025: margin MAE Elo 9.964, recorded 9.902, expected
  9.921; the expected starter differed from the recorded one in 10.2% of team-games (194 games where it was wrong).
  Batch 1 H4 (Elo + QB vs Elo) failed (+0.016, [-0.015, +0.047]). These are known; no mixture was scored on them.
- The Elo rating path uses the recorded starter in its updates (batch 1 convention), shared by all arms.
- Backtest statuses (nflverse, final row of the week) and prospective statuses (ESPN, at snapshot time) are different
  sources with different timing; the status-only feature set is frozen to keep the two comparable. nflverse reports lag
  (CLAUDE.md), so the backtest may understate what live statuses show.
- The closing line already prices the starter, so a result here is about information available before the starter is
  known, not about beating the close; no line is used in this test.
- No nfelo model parameter or file is used, only the certainty values described above. The earlier review (audit report
  in the project files) is where the idea comes from.
- The simulator (play-by-play, branch claude/project-thread-x3edr9) is not used: it is unmerged and its scoring gap is
  open. Because a margin forecast is nearly linear in the quarterback term, the Elo+QB form is the closed-form version
  of simulating each candidate; a simulator version would be a separate pre-registration.
- Team-game quarterbacks are treated as independent across teams; same-team dependence across weeks is ignored.
- Depth-chart data are not used in the backtest (the cached snapshot has none); a depth-chart feature would need its own
  amendment.

## Not allowed
Changing the features, penalty, candidate rule, subset threshold, sigma, arms, tests or pass rule after any 2022+ outcome
is read; using 2026 weeks 14-15 outcomes; applying a pass to any live forecast without a separate dated amendment Will
approves.

## Amendment 2 (2026-12-17, after the explore fit, before any 2022+ outcome)
Found while checking the injury table on the explore seasons: (1) the table carries practice-only rows with no game
status (1,078 of 1,739 quarterback rows 2017-2025), so the status for a player-week is the **last row with a game
status** (not the last row), and a later practice-only row cannot erase an earlier Out; (2) 2025 rows have no
`date_modified` at all (237 of 237), so the timing guard drops nothing for 2025 and cannot be checked there (rows with
no timestamp are kept; 2017-2024 have timestamps and the guard dropped 0 rows on the explore seasons); (3) the cached
pbp starts in 2015, so the Elo path and the quarterback ratings have a two-season burn-in before 2017, and numbers differ
slightly from batches 1 and 3, which used history from 1999. The explore run is `scripts/starter_prob.py explore`;
its output is `docs/starter_probability_explore.txt`, the power file `docs/starter_probability_power.md` and the
frozen constants `data/backtests/starter_prob_constants.json`. The pre-registered threshold gave **623 of 1,217
explore games in U (51.2%)**; it is left as registered (it is a larger share than the word "uncertain" suggests, because
early-season share and injury-listed candidates lower the top probability). Changing it is Will's call and would be a
dated amendment before the confirm run.

## Amendment 3 (2026-12-17, logger written; dry run for week 16 to /tmp, nothing committed from it)
The prospective logger is `scripts/starter_prob_log.py` with the manual workflow `.github/workflows/starter-prob-log.yml`
(workflow_dispatch only, input = week). It reads the 2026 play-by-play of earlier games **as input only** (dropback
shares for the candidates; the phrase "no 2026 outcome is read until after week 18" means no 2026 margin, winner or
starter is scored or looked at for this test before then), the schedule, and the ESPN injuries endpoint; ESPN rows are
matched to a team by the nflverse players table's `latest_team`, so a recently traded quarterback may carry the old
team's flag (a known limit; the raw ESPN rows are saved beside each snapshot). It skips games already kicked off and
lists them. One dry run for week 16 printed 117 candidate rows for 16 games; its output was not committed.

## Order of work
1. Commit this file (this PR). 2. Code and the six validation checks, committed with their output. 3. Explore fit
(2017-2021), constants and power file committed. 4. Will's go. 5. One confirm run. 6. Prospective logging before week-16
kickoffs, graded once after week 18.

# Simulator five-piece package: pre-registration (2026-12-23, DRAFT for Will's review)

Will, 2026-12-23: "Go" to one test plan that puts the useful pieces from the 18 nfelo tests into the simulator together. **Nothing here has been run and no code for it is written. Nothing runs until Will approves this plan.** No result is predicted.

**Name:** "the package" here means these five pieces. "Bundle" already means a different thing in `docs/gamesim_bundle_preregistration.md` (the yards-per-snap calibration), and that one is not part of this plan.

## In plain words
- **Question:** does the simulator predict final spreads and total points better with these five changes switched on together than without them?
- **The five changes:** team pace, opponent-adjusted team numbers, preseason win totals, team punting, and a repair for too few late-game timeouts.
- **Main test:** 1,280 games from 2007-2011, which no simulator run in this repo has been scored on. Judged once.
- **Second look:** the 64 games in 2026 weeks 15-18, shown beside the January 13 simulator check. No pass or fail, because 64 games can only show a change of roughly one point or more.
- **What it is not:** a betting test. It requires neither a good price nor a model liking a side, so its result cannot support or rule out any betting rule.

## Base: the simulator without the package
"Step C", the configuration that is primary in the January check (`docs/gamesim_bundle_preregistration.md`):
- League tables `gamesim_league_2025_26_full.json`, rules `gamesim_rules_2025_26_fix.json` (clock 1.0722), and `gamesim_fix_2025_26.json` with far pools only.
- Home field from `gamesim_constants.json`, and team numbers from `teams.factors` with (h, k, r) = (8, 8, 0.7).
- **League level of the team numbers:** the league rates of one season that is not scored: 2006 for the 2007-2011 test, 2025 for 2026 (as step C already does). Both arms use the same values.

Neither arm of this test uses the "Part A" per-team settings. The opponent and win-total results that passed were at (8, 8, 0.7); the opponent adjustment at the Part A settings was inconclusive.

## The package: five pieces, all settings frozen now
| Piece | Exact definition | What its own test showed |
|---|---|---|
| **1. Team pace** | `tempo.py`, close-games-only measure (V1c), (h, k, r) = (4, 4, 0.5), measured against the `secs` table of `gamesim_league.json`; no new clock scalar: step C's own clock (1.0722) stays, as in tempo Amendment 5 | 2012-2015: total-points error -0.145, snaps error -0.713; both passed |
| **2. Opponent adjustment** | `opp_adjust.py`, `joint`, strength per number: sack 1.0, scramble 1.0, interception 0.75, completion 0.75, yards per catch 1.0, yards per rush 1.0 | 2022-2025: loss -0.279%; passed its own test, not the joint one |
| **3. Win-total starting value** | `wintotal.py` arm B, price-adjusted variant, coefficients from `wintotal_explore.json`: prior = gamma x last season's number + beta x win-total value. **The constant alpha is dropped** (see below) | 2022-2025: loss -0.240%; passed its own test, not the joint one. Spread error in weeks 1-6 inconclusive |
| **4. Punting** | `special_teams.py`, punt numbers only, (h, k, r) = (4, 16, 0.7), league expectation from earlier weeks only (`expectation_walk`) | 2022-2025: punt loss -0.597%; passed its own test, not the joint one. In the simulator, punting alone moved spread error by +0.027 points (worse; interval -0.005 to +0.061, inconclusive) |
| **5. Timeout repair** | One multiplier on the chance of a timeout in the last five minutes of the fourth quarter (next section) | The simulator called 1.53 timeouts per late situation against 1.85 real |

**How pieces 2 and 3 join.** They change the same calculation. "Last season's number" in piece 3 is the end-of-season number from the opponent-adjusted pass. Gamma and beta stay as fitted on 2017-2021 with unadjusted numbers; they are not refitted. This combination has never been run.

**Why alpha is dropped.** Alpha shifts every team by the same amount: it absorbed how 2017-2021 differed from the 2016-2020 league rates. The base here sets the league level from a nearby season, so carrying alpha into 2007-2011 or 2026 would add another era's drift. This differs from the arm that was confirmed.

## Timeout repair (fitted and checked before the main test)
- **What changes:** in the fourth quarter with 300 seconds or fewer left, both timeout chances (`to_A`, `to_B`) are multiplied by one number m, capped so that they sum to at most 1. Nothing else changes, and the clock is not refitted.
- **Fit:** late game situations of 2019, 2021 and 2022 (marks 300, 180 and 120 seconds), step C, 1,000 runs each, seed 101. Start at m = 1, update m by real / simulated timeouts, four rounds, with m held between 1 and 3.
- **Check, once:** the same situations of 2023 and 2024. The repair stays in the package only if simulated timeouts are within 0.10 per situation of real, and kneels, spikes and onside kicks each end no more than 0.05 further from real than without it.
- **If it fails,** it leaves the package before the main test and that is reported. If step C is already within 0.10 on the fit seasons, no repair is made.
- These seasons were all read in the game-situation test, so this is a repair, not evidence. The multiplier matches the count; it does not explain why the simulator is short.

## Seasons
| Role | Games | Status |
|---|---|---|
| Shakedown | 2017-2021, weeks 1-18 | Already used to choose these settings. Finds code faults and measures spread for the power numbers. Descriptive; no setting may change because of it |
| **Main test, once** | **2007-2011 regular season, weeks 1-17: 1,280 games, 85 season-weeks** | No simulator run scored on them. 2006 is history only |
| Second look, once | 2026 weeks 15-18: 64 games | On or after 2027-01-13, in the January run. Descriptive |

**Not fully untouched, disclosed:** final scores from 2007-2011 were used in this repo's Elo, line-movement, wind-total and home-field tests. None involved the simulator or these pieces. Pace was read for 2009-2011 as history for the 2012-2015 test.

**Data.** Play-by-play for 2006-2008 is fetched only after this plan is approved and merged, then saved with checksums. 2009-2011 and the schedules are already saved. Win totals are read at the upstream commit used before, and are never committed.

**Step 0, structure only, before any score is compared:** every needed play-by-play column exists and is at least 95% as complete in each of 2006-2008 as in 2009; every season has 32 teams with a win total; every scheduled game has both teams' numbers. If 2006-2008 fail, the main test becomes 2010-2011 with 2009 as history (512 games), stated before scoring. If win totals fail for a season, the run stops and Will decides.

## Main test
- **Two arms:** base and full package; 4,000 simulations per game, seed 101.
- **What is scored:** the average of the 4,000 simulated margins, and of the 4,000 simulated totals, for each game (`fair` and `sim_total` in `run.py`), the same numbers the pace, win-total and special-teams tests scored.
- **S1, spread error:** mean absolute difference between that average and the actual home margin.
- **S2, total-points error:** the same for total points, after subtracting each arm's median total error in the other four seasons (the median is the constant shift that minimises absolute error). Without that, an arm could look better only because it scores more or less on average in an era the simulator was not fitted on. The uncorrected error is reported beside it.
- **p-values:** paired difference per game, package minus base, two-sided t-test clustered by season-week (84 degrees of freedom). The December tests used a bootstrap, which the 2026-12-23 review found too generous with few weeks; a 4,000-draw bootstrap interval is reported beside the t interval.
- **Holm at 0.05 over S1 and S2.** This is a new family. The 72-statistic nfelo table is closed and is not changed.

| Verdict | Rule |
|---|---|
| **Pass** | At least one of S1, S2 is Holm-rejected with lower error for the package, and the other's 95% interval is not entirely on the worse side |
| **Worse** | Either is Holm-rejected with higher error for the package |
| **Mixed** | One is Holm-rejected with lower error, and the other's 95% interval is entirely on the worse side but not Holm-rejected |
| **Can't tell** | Anything else. This is not a "doesn't work" |

"Worse" takes precedence if the two disagree. A fresh reviewer checks the verdict before it goes to Will.

## Power
Planning numbers, computed 2026-12-23 from per-game results already in the repo. The spread of the full package is unknown because opponent adjustment has never been through the simulator. The low figure adds the measured pieces as if independent (per-game SD 1.71 points for spread, 1.35 for total); the high figure doubles it.

| Sample | Smallest change found 80% of the time, spread | Total |
|---|---|---|
| 2007-2011, 1,280 games | 0.15 to 0.30 points | 0.12 to 0.24 points |
| 2026 weeks 15-18, 64 games in 4 weeks | 1.07 to 2.15 points | 0.85 to 1.70 points |

For scale: pace alone moved total error by 0.145 points in 2012-2015. These use the first Holm step (0.025, two-sided). The spread figure uses win-total differences from weeks 1-6 only. The shakedown replaces them with measured values, written down before the main test. No verdict uses the 64 games alone.

## Reported, not judged
- **Other ways to score the same runs:** absolute error of the median simulated margin and total, squared error of the average, and CRPS, which scores the whole spread of simulated results. In theory absolute error suits the median and squared error suits the average (Gneiting, arXiv 0912.0902). The average on absolute error stays the judged measure because the earlier tests and the power numbers above use it, and because the median of the runs is a whole or half number, so it moves in steps. If these measures point a different way from the verdict, the result says so.
- Each piece's contribution: the package with that one piece removed, five extra runs. No piece is dropped from the report or called useless because its own change is small.
- Results by season and for weeks 1-6 against later weeks; snaps per game; average points against real.
- Both arms beside the nflverse closing spread and total on the same games, for reference.

## 2026 weeks 15-18: how this joins the January 13 check
Agreed 2026-12-23 with the simulator thread, which writes and runs the January script. This plan supplies the package as a function that is off by default, with its tests.

**The registered January check does not change:** weeks 14-18, the same four metrics, step C primary. Already attached to it, and also unchanged:
- The yards-per-snap calibration bundle, and step C and that bundle with the Part A settings (`gamesim_bundle_preregistration.md`, Amendment 2).
- Step C + V1c (`gamesim_tempo_preregistration.md`, Amendments 5 and 6).
- The play-action variant (`ftn_pa_preregistration.md`) and home-field Test A (`gamesim_hfa_refit_preregistration.md`), both descriptive.

This plan adds one separate table to that run:
- Step C and step C + this package, S1 and S2, 64 games, estimates with 95% t intervals (3 degrees of freedom). S2 subtracts the median total error of 2026 weeks 2-12.
- The closing spread and total beside both arms, as `second_close_preregistration.md` requires: the nflverse close first, the nfelo close (`lines.csv`) as a second column, no pass rule.
- Week 14 is left out because opponent-adjusted numbers were already scored on it.
- Weeks 15-18 are fetched after week 18 and scored once. Week 15 had already been played when this was written; no week 15-18 score or play was read for it.
- The table is shown whatever the main test says, and nothing in the package may be changed between the two.

## Known answers first (code tests, before any real game is scored)
1. All five pieces off gives output identical to step C, same seed.
2. Pieces 2 and 3 joined: win-total coefficients at (0.7, 0) reproduce `opp_adjust` exactly; adjustment strength 0 reproduces `wintotal.factors_with_prior` exactly.
3. Changing any result in week w or later changes no input used for week w.
4. Timeout multiplier 1 changes nothing; a planted shortage is recovered.
5. Scoring code: a planted improvement is found, pure noise is rejected at about the stated rate with 85 clusters, and S2 ignores a constant shift in one arm.

## Order of work
1. Will approves this plan and it is merged.
2. Code and known-answer tests.
3. Timeout repair: fit, then its one check.
4. Shakedown on 2017-2021 and final power numbers, committed.
5. Fetch 2006-2008, step 0, then the main test, once. The script refuses to run twice.
6. Fresh review of the verdict, then the result to Will.
7. January 13 or later: the 2026 table.

Computer time: one timing run (32 games, inputs set to zero, no accuracy looked at) took 0.33 ms per simulated game, so the seven main-test runs are about 3.3 hours on one core.

## Limits
- The simulator's tables come from 2025-2026 play. Rules, kickoffs and scoring were different in 2007-2011. Both arms carry that equally, but a gain there may not be the same size today.
- Win totals before 2025 have no recorded source, only one date per season (August 30).
- Every piece was chosen because it did well on 2012-2015 or 2022-2025. That is why those seasons are not the main test.
- A pass does not switch anything on. Whether the package goes into the simulator is Will's decision, and any spread, total or prop betting test needs its own plan that says whether it requires a good price, a model's pick, or both.

## Amendment 1 (2026-12-23, after the code and its known-answer tests, before 2006-2008 play-by-play was fetched and before any 2007-2011 game was simulated or scored)
1. **The timeout piece is out: there is no shortage to repair.** The earlier count (1.53 simulated against 1.85 real) left out timeouts the defense takes after a kneel-down. The engine used them but its counter did not record them. Counted fully on the fit seasons (2019, 2021, 2022; 2,252 late situations), step C uses **1.823 timeouts per situation against 1.810 real**. That is inside the 0.10 line, so by the rule above no repair is made, nothing was fitted, and the 2023-2024 check was not run. The package is **four pieces**: pace, opponent adjustment, win totals, punting. The main test has six runs, not seven. Numbers: `data/backtests/gamesim_timeout_repair.json`.
2. **Details the text left open, fixed now:**
   - The history season keeps a zero prior in every run; win totals enter from the first scored season on.
   - "Last season's number" for the win-total piece comes from the opponent-adjusted pass that carries (8, 8, 0.7) without win totals, the way arm B was built in its own test.
   - The earlier-weeks punt expectation needs a season before it. The history season has none, so it uses its own full-season means. No scored game does.
   - Punts per team-game, a fixed constant of the punt number, is its registered 2016-2021 value (4.214, `gamesim_five_piece_constants.json`).
   - A team with no close-game snaps in a game has no pace row for it and gets 0, as V1c was frozen. This happened once in the shakedown's 2,592 team-games.
   - Runs are split into parts for speed. Each part starts at the seed one whole run would have reached there, so the numbers are the same.
3. **"Mixed" cannot occur.** The 95% interval and the p-value come from the same t-test, so an interval entirely on the worse side is also a Holm rejection once the other statistic is rejected, and the verdict is then "Worse". The rules are unchanged.

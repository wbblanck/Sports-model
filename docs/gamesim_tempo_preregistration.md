# Team tempo in the simulator: pre-registration (2026-12-17; written before any tempo, snap-count or points outcome was read for this test)

Origin: test 7 of the 18 candidate tests Will approved on 2026-12-17 ("All of them"; "Each test should have its own thread"), taken from the greerreNFL review (`nfelounits` report, "Recommended improvements", and the candidate list in `00_use_for_our_models.md`). **No outcome is predicted here.** Both signs are allowed for every statistic, and nothing is ranked or dismissed in advance.

## What exists today
Read from the repo and the review reports, not computed this session:
- The simulator's clock is league-wide: seconds per snap are a table by (clock stops or runs) x (4 situations), times a random 0.75-1.25, times one scalar (`clock_mult`; 1.0722 in the step-C configuration, fitted so simulated snaps per game equal the real mean). No team-specific term touches it (`docs/gamesim_how_it_works.md` section 3 step 9 and section 2, on branch `claude/project-thread-x3edr9`).
- The 13 team factors are sack, scramble, interception, completion, yards per completion and yards per rush, plus pass rate over expected, each offense and defense (no tempo among them).
- nfelounits (greerreNFL) tracks plays per game per unit and uses it only to scale a learning rate, not as an input to expected points (taken from the review report, not re-verified this session). It is a source of the idea only; none of its constants is used.
- Disclosure of earlier tempo work: the prop-level tempo test (fit 2019-2021, confirmed once on 2022-2023) did not pass Holm, and the review thread noted that its registered power skipped the grid-fit step (`docs/pbp_columns_report.md` and the 2026-12-04 review, on branch x3edr9; read from memory notes, not re-read here). That test used player-prop outcomes, not game snaps or totals. This registration is a different outcome and a different model, but 2022-2023 games appear in both.

## Question
Does giving each team its own tempo (seconds per snap on offense) change how closely the simulator's mean total snaps per game and mean total points per game match the actual games, compared with the single league-wide clock scalar?

## Seasons and roles (shared roles from project memory; disclosed)
- **Explore: 2017-2021 regular season weeks 2-18** (2016 has no prior season). Used for the tempo grid choice and the clock scalars, then frozen.
- **Confirm: 2022-2025 weeks 2-18, run once.** These are the same games the other simulator tests used, so this is a second look with different statistics, not fresh data. Seen before: the G2 configuration's mean simulated total was below the closing total and the actual total on these games (G2 43.38, close 44.00, actual 44.93, `docs/gamesim_close_compare.md` on x3edr9), and league snaps per game were 129.6 in 2025 and 132.5 in 2026 weeks 1-12 (clock-fit documents). No per-game snap counts, per-team tempo or snap-level comparisons have been read.
- **Descriptive only:** 2026 weeks 2-12, reported beside the confirm result. 2026 weeks 14-18 stay reserved for the frozen held-out check (Amendment 2 of `docs/gamesim_bundle_preregistration.md` on x3edr9) and are not touched. This test adds nothing to that check unless Will says so.

## Data and configuration
- Source: the pinned nflverse cache `/mnt/project-files/data_snapshots/nflverse_cache_2026-12-10/` (pbp 2015-2026, schedules), checked against `SHA256SUMS.txt` first. No greerreNFL file is loaded or committed.
- **Base engine (arm B0): the G2 configuration exactly as in Part B** of `docs/gamesim_inputs_preregistration.md`: team factors only, `gamesim_league.json` (league tables fitted on 2016-2020, `ext` off), `gamesim_constants.json` (h = 8, k = 8, r = 0.7, hfa 0.0452), 1,000 simulations per game, seed 101. G2 is chosen because its tables were fitted before the confirm seasons; the step-C and bundle configurations were fitted on 2025-2026 data, which sits inside the confirm sample. Results do not transfer automatically to those configurations.
- Games: nflverse regular season, `result` as home margin, `neutral` from the schedule `location`; a game is dropped only for a missing score or team (counted and reported). Team codes are ours (LV, LA, LAC).
- **Actual snaps** are counted with the engine's own definition: `league.scrimmage` rows (pass, run and accepted no-play penalty snaps; no kneels or spikes), overtime included, both teams. **Actual points** are `home_score + away_score`.

## The tempo factor
- **Per team-game measure.** For each offensive scrimmage snap in the pbp with the next play in the same quarter and a gap between 0 and 60 seconds, the observed seconds (`dt`, the same definition as `league.clock`) are compared with the G2 table's expected seconds for that snap's cell (clock stops or runs x situation). Team-game ratio rho = (sum of observed seconds) / (sum of expected seconds) over that team's offensive snaps; the defense-side value for the same game is the opponent's rho against this team.
- **Centering.** Each rho is divided by the league mean rho over all earlier games (any earlier season since 2015 and earlier weeks of the season), so factors are relative to the league's pace to date and do not inherit drift from the 2016-2020 table. Factor = log of the ratio.
- **Pre-game estimate.** The same recency, prior and offseason structure as `teams.factors`: games weighted 0.5^(age/h), blended with a prior worth k games at last season's final factor times r, using only games before the one predicted. Offense factor `otempo` and defense factor `dtempo` are built separately.
- **Grid choice (explore only, no simulator run).** (h, k, r) from h in {4, 8, 16}, k in {4, 8, 16}, r in {0.5, 0.7, 0.85}, the point with the lowest explore squared error of log rho (weighted by snaps) against the factor; ties go to (8, 8, 0.7). The loss at factor = 0 is reported beside it. The chosen point is frozen. The simulator arms run whatever the grid result is.
- **In the engine.** An opt-in array `tempo` (N x 2) multiplies the seconds of every scrimmage snap by exp(tempo of the team on offense) before the clock scalar is applied. Off by default; with it off or all zeros the outputs are identical (a test). The engine also returns each element's scrimmage snap count (opt-in, same definition as above).

## Arms (all G2, 1,000 simulations per game, seed 101)
- **B0c, the baseline:** no team tempo, one league-wide clock scalar c fitted on explore (below).
- **T1c, the primary arm:** offense tempo only (`otempo` of the team on offense), scalar c fitted on explore for this arm.
- Descriptive arms, reported whatever they show: **B0** (c = 1, G2 as it stands in Part B); **T1** (c = 1); **T2c** (offense plus opposing defense, factor = otempo + dtempo of the opponent); **V1c** (T1c with the tempo measure built only from snaps in quarters 1-3 with |score difference| <= 8, as a game-script check).
- **Clock scalar for each "c" arm:** bisection on [0.8, 1.25], resolution 0.005, so that the mean simulated total snaps over the explore games (200 simulations per game, seed 202) equals the mean actual total snaps of the same games. Frozen, then applied unchanged to confirm. This puts both arms at the same level on explore, so the primary comparison is about game-to-game information, not a level shift.

## Statistics
- Per game i and arm a: snap error |mean simulated snaps - actual snaps| and points error |mean simulated total - actual total|.
- **Primary S1:** mean over confirm games of (snap error of T1c) - (snap error of B0c). **Primary S2:** the same for points error. Negative means T1c is closer.
- Interval: cluster bootstrap on season-week, 4,000 resamples, seed 7; two-sided bootstrap p-value for each.
- **Family and correction:** S1 and S2, Holm at 0.05 two-sided (`nflbet.quant.stats.holm`). **Pass** for a statistic: point estimate below zero and Holm-adjusted p below 0.05. An interval that includes zero is reported as inconclusive, not as a fail; an interval entirely above zero is reported as tempo worsening that error. If Will wants one Holm across all 18 nfelo tests, it is applied afterward on the reported p-values.
- **Descriptive, never dropped for missing a bar:** bias (mean simulated minus actual) and MAE for snaps and points for every arm; correlation of simulated and actual snaps and points by arm; the same by season (four rows); the same for 2026 weeks 2-12; fair-margin MAE by arm (tempo changes possessions, so the margin is reported); the closing total's MAE on the same games for context; the grid result and the persistence loss against factor 0; the spread of `otempo` across teams per season; clock scalars c per arm. No bets and no ROI.
- Nothing here changes the engine configuration, the frozen held-out check or any live tracker. Whether tempo enters the engine is a separate decision for Will.

## Known answers first (tests written and passed before any real snap-count or points outcome is read)
1. With `tempo` off, or all zeros, outputs equal the baseline exactly (same seed, same arrays).
2. Equal tempo on both teams equal to a gives the same outputs as the baseline with `clock_mult` = exp(a), same seed (the multiplication order is fixed so this holds exactly).
3. Hand case for the measure: a three-snap toy drive gives rho = observed / expected seconds, and an incomplete-pass snap is compared with the clock-stops cell, not the running cell.
4. Synthetic pbp in which one team's snaps take exactly 1.15 times the table: its factor tends to log 1.15 after enough games and its opponent's defense factor tends to the same; with all teams at 1.0 every factor is within noise of 0. Walk-forward centering leaves a league-wide 5% slowdown at factor 0.
5. Leak check: changing season S's pbp from week w on does not change any factor for weeks up to w.
6. The simulator's snap count equals `league.scrimmage` row count on a scripted mini game with a penalty, a kneel and a spike.
7. Planted signal and noise at the statistic level: actual snaps drawn from engine runs with known tempo factors are closer to T1c than to B0c (S1 interval below zero in at least 80 of 100 planted runs at the planted size, fixed in the test file before running); actual snaps drawn from B0c itself leave S1's interval including 0 in at least 93 of 100 runs.

## Power (computed on explore before the confirm run, reported with the result)
From the explore seasons: the standard deviation of per-season-week mean differences for S1 and S2, the number of confirm clusters (about 68 season-weeks, about 1,020 games), and the smallest change in MAE the confirm sample could detect at two-sided Holm 0.05 with 80% power. The explore simulations of T1c and B0c supply the SDs (the simulator runs on explore are part of step 4 below, not on confirm). If the confirm sample cannot detect a practically meaningful change, the result is reported with that stated beside it.

## Order of work
1. Commit this registration (no code yet). 2. Wait for Will's go to proceed. 3. Step 0: schedule column names, game counts per season, missing scores, and non-null counts of the pbp time fields; no snap-count or points outcomes. 4. Write the code and the known-answer tests; pass them. 5. Explore: tempo grid, clock scalars, explore simulations, power; commit the frozen choices. 6. **Confirm run only after Will says so, once**; the script refuses to run if its output exists. 7. Results written without editorial beyond the criteria above.

## Disclosures
- Every definition (offense seconds-per-snap ratio, walk-forward centering, the grid, the clock-scalar rule, MAE statistics, Holm family of two, T1c as primary) is my choice, made before any of these data were read. Nothing is tuned on confirm.
- The measure is not adjusted for game script outside the four clock cells; V1c is the check for that and is descriptive.
- Mean simulated snaps compared with one actual game's snaps is a comparison of a mean with a single draw; both arms carry that noise.
- Simulator code for G2 and the Part B runner live on branch `claude/project-thread-x3edr9` (unmerged), so the tempo code will be built on that branch's code or on main once it is merged; this document changes no code.

## Amendment 1 (2026-12-17; written after Will's message of 06:33 UTC asking "How would an expert of our repo and of the field draft this test? Then go with their recommendation on how to proceed"; before any code, pbp read or simulation for this test)
What an expert in this repo and in game simulation would add to the registration above, and what changes. Nothing above is removed; S1, S2, the Holm family of two, the pass rule and every seed stay as registered.
1. **Oracle ceiling arm O1c (descriptive).** Each team-game's realized tempo ratio from that same game (centered the same way) used as the offense factor, clock scalar fitted on explore like the other arms. It uses outcome information by design and is never a forecast, a model or a pass criterion. Purpose: shows what tempo information can do inside this engine at best, so a small or null S1/S2 can be read against a ceiling.
2. **Placebo arm P1c (descriptive).** T1c's factors permuted across team-games within the same season-week (seed 11), clock scalar refitted. Purpose: separates team-specific tempo information from the extra spread any random multiplier adds to the clock. The paired difference T1c minus P1c is reported with the same bootstrap. It is not part of the pass rule.
3. **Persistence diagnostic reported on explore.** Correlation of a team's season-to-date `rho` with its next game's `rho` (lag-1 and half-season), and the share of `rho` variance between teams, by season, reported with the grid result.
4. **Where the code goes.** A new module `src/nflbet/gamesim/tempo.py`, a runner `scripts/gamesim_tempo.py`, tests `tests/test_gamesim_tempo.py`, and one opt-in hook in `engine.simulate` (a `tempo` argument and a per-element snap count in `counts`; default behavior unchanged, test 1 above). It sits on a branch based on `claude/project-thread-x3edr9`, apart from this docs-only PR, because the simulator code is not on main.
5. **Compute.** The descriptive arms may use fewer simulations per game (not fewer than 300) if run time requires; B0c and T1c always use 1,000 as registered. Any such change is committed before the confirm run.
6. **Sequence.** Will's message is read as the go for order-of-work steps 3 to 6: step 0 counts, code and known-answer tests, explore, then one confirm run after a commit that freezes every explore choice (grid point, clock scalars, power), with the script refusing a second run. Results are written without editorial and reported to Will with the PR.

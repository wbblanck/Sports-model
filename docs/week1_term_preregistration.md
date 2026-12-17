# Week-1 term for the simulator's fair margin: pre-registration (2026-12-17; written before any week-1 outcome, residual or loss was read)

Origin: test 10 of the 18 candidate tests Will approved on 2026-12-17 ("All of them"; "Each test should have its own thread"), taken from the greerreNFL review (`nfelohfa` report, candidate 3, and the addendum in `00_use_for_our_models.md`). **No outcome is predicted here.** Both signs of every term are allowed, and nothing is ranked or dismissed in advance.

## What exists today (read from the repo, not computed this session)
- The simulator's team factors for a game come from `nflbet.gamesim.teams.factors`: within-season recency-weighted estimates (half-life h) blended with a prior worth k games equal to last season's final factor times r (h = 8, k = 8, r = 0.7 in the G2 configuration). For a team's first game of a season there is no within-season history, so its factors are the carried-over prior only. The function therefore already returns a row for week 1 of every season after the first one in the data.
- Every confirm and explore run so far (`scripts/gamesim_inputs_fair.py`, branch `claude/project-thread-x3edr9`) filters `week >= 2`. Week 1 has never been simulated or scored in any test in this repo (Part B of `docs/gamesim_inputs_preregistration.md` on that branch uses terms for weeks 2-4, not week 1).
- One home-field constant (0.0452 on log yards), no week-1 term (`docs/gamesim_how_it_works.md` on that branch).
- nfelohfa (greerreNFL) uses a `week_1` indicator among the inputs to its home-field-advantage model, with a fitted weight. Its weights were fit on random 60/40 splits over 1999-2026 (not time-ordered), so they include our confirm seasons and are **not** used as coefficients here. They are a source of the definition only (taken from the review report, not re-verified this session).

## Question
Does adding a week-1 adjustment to the simulator's fair margin, with coefficients fitted on explore seasons only, change the margin error of week-1 games on held-out seasons?

## Seasons and roles (shared roles from project memory; disclosed)
- **Explore: 2017-2021 week 1** (the first season in the pinned cache that has a prior season is 2016, so 2017 is the first week 1 with a carry-over; 2016 week 1 has none and is excluded).
- **Confirm: 2022-2025 week 1, run once.** These seasons are a repeat look in the sense that they were used for other simulator tests on weeks 2-18, but week-1 games of these seasons have never been simulated or scored here. Disclosure: while reading the nfelohfa report for this registration I saw its descriptive table of raw home margin in week 1 versus other weeks for 1999-2026 and for 2022-2025. Those are raw margins, not residuals against our fair margin, and no choice below uses them. The coefficient signs are fitted from explore data and tested two-sided.
- **Descriptive only:** 2026 week 1 (not used for any choice), reported beside the confirm result. 2026 weeks 14-18 are reserved for the frozen held-out check (Amendment 2 of `docs/gamesim_bundle_preregistration.md` on branch x3edr9) and are not touched. A week-1 term does not apply to weeks 14-18.
- Week-1 games only. Weeks 2-18 are not rescored and are not changed by anything here.

## Data and configuration
- Source: the pinned nflverse cache `/mnt/project-files/data_snapshots/nflverse_cache_2026-12-10/` (pbp 2015-2026, schedules), checked against its `SHA256SUMS.txt` before use. Not the live nflverse load, which nflverse announced it is rebuilding (2026-12-11).
- **Fair margin:** the G2 configuration exactly as in Part B: team factors only, `gamesim_league.json`, `gamesim_constants.json` (h = 8, k = 8, r = 0.7, hfa 0.0452), 1,000 simulations per game, seed 101, week-1 games simulated in their own call (the runner's random streams depend on the position of the game in the call, so the existing weeks 2-18 files are not regenerated). Kick pools from pbp through the last explore season for the explore run and through 2025 for the confirm run, as in Part B Amendment 2 item 4.
- Games: nflverse regular-season week 1, `result` = home margin, `neutral` from the schedule `location`. No game is dropped for any reason except a missing score or missing team in the schedule (counted and reported).
- Team codes: our codes (LV, LA, LAC) only. No greerreNFL file is loaded or committed by this test.

## Terms (both fitted together on explore week-1 residuals by least squares, no intercept, then frozen)
Residual = actual home margin minus fair margin.
- **W1a, week-1 home-field shift:** points added to the home margin for non-neutral week-1 games (the part of nfelohfa's idea that is an HFA modifier). Fitted as one coefficient on the indicator 1[non-neutral].
- **W1b, week-1 scale term:** coefficient times the fair margin, which lets the week-1 margins be stretched or shrunk relative to the carried-over strength (carry-over is less informative than in-season data, the reason a week-1 scale term is of interest). Fitted as one coefficient on the fair margin.
- Adjusted margin = fair + a x 1[non-neutral] + b x fair, with (a, b) frozen from the explore fit.

## Statistics
- **Primary (one statistic):** confirm mean absolute error of the adjusted margin minus the mean absolute error of the fair margin, over 2022-2025 week-1 games, explore coefficients frozen. A negative value is an improvement.
- Interval: game-level paired bootstrap, 4,000 resamples, seed 7 (each season has a single week 1, so a season-week cluster bootstrap would have 4 clusters; games in one week 1 are not repeated teams). Two-sided bootstrap p-value reported for the primary so any later joint Holm across the nfelo tests can use it.
- **Family and correction:** the primary is the only confirmatory statistic in this registration (family of 1, Holm level 0.05 two-sided). If Will wants one Holm correction across all 18 nfelo tests, it is applied afterward with `nflbet.quant.stats.holm` on the reported p-values; the 18 threads are separate and this one does not wait for the others.
- **Pass:** the 95% interval lies entirely below zero and the Holm-adjusted p is below 0.05. **Fail/inconclusive:** an interval that includes zero is reported as inconclusive, not as a fail. An interval entirely above zero is reported as the adjustment worsening week-1 margin error.
- **Descriptive, reported whatever they show, never dropped for missing a bar:** W1a alone and W1b alone (each refitted alone on explore, applied to confirm); mean residual and MAE of the fair margin in week 1, and in weeks 2-4 from the existing Part B files for context; the same by season (four rows, sign table); MAE of the nflverse closing spread (`spread_line`) on the same week-1 games next to fair and adjusted; no bets, no ROI; 2026 week 1 on the same terms; the explore coefficients with their standard errors.
- The existing home-field constant and every earlier input stay as they are. Nothing here changes the engine, the frozen held-out configuration or any live tracker. Whether the term enters the engine is a separate decision for Will.

## Known answers first (tests written and passed before any real week-1 residual is read)
1. With both terms off the adjusted margin equals the fair margin exactly.
2. Residuals planted as pure noise (sd 13): fitted (a, b) within sampling error of 0, and the primary interval includes 0 in at least 93 of 100 planted runs.
3. Planted +2.0 points on non-neutral games: W1a recovered within its standard error; planted scale 0.8 on the fair margin: W1b recovered to within its standard error. Neutral games are untouched by W1a.
4. Hand case for the carry-over: a two-team toy schedule shows week-1 factors equal r times the prior season's final estimate (via the prior weight k) and a first-ever season gives zero prior.
5. Leak check: changing season S's play-by-play (weeks 1-18) does not change season S's week-1 factors.
6. Reproduction check: running the fair-margin script on week 2 games with the same pinned cache reproduces `gamesim_inputs_fair_confirm.parquet` week-2 rows to within simulation noise (documented tolerance fixed before the check; the check is reported, not used to adjust anything).

## Power (before the confirm run)
From the explore seasons: the number of week-1 games, the standard deviation of per-game MAE differences (adjusted vs fair), and the smallest MAE improvement the confirm week-1 sample could detect at two-sided 0.05 with 80% power. If the sample cannot detect an improvement of a practically meaningful size, the result is reported with that stated beside it. The explore coefficient standard errors are reported for the same reason. A small number of games per season (one week) is the known constraint of this test.

## Order of work
1. Commit this. 2. Step 0: schedule column names, week-1 game counts per season, neutral counts and missing-score counts only, no outcomes. 3. Known-answer tests above. 4. Explore fair margins and fit (2017-2021), coefficients and power frozen and committed. 5. **Confirm run only after Will says so**, once; the script refuses to run if its output exists. 6. Results written without editorial beyond the criteria above.

## Possible fresh check (not part of this registration unless Will says so)
2027 week 1 is the first week 1 that no one has seen. If Will wants it, the frozen coefficients could be scored on it as a descriptive 16-17 game check, run by hand in September 2027 (no cron, no pinger). Needs Will's yes before it is added here.

## Disclosures
- All definitions (W1a as a non-neutral shift, W1b as a scale term, MAE as the statistic, game-level bootstrap, explore 2017-2021) are my choices made before any week-1 data were read. Nothing is tuned.
- The week-1 sample is one week per season; interval width depends on that sample size and is reported with the result.
- The G2 configuration is used for consistency with Part B; results do not transfer automatically to the step-C or bundle configurations or to the Part A factors.

## Amendment 1 (2026-12-17, before any week-1 outcome, residual, loss or fair-margin result was read or computed)
Will asked each idle thread: "How would an expert of our repo and of the field draft this test? Then go with their recommendation." I took the repo-expert and sports-modeling-expert view on my own draft. The primary statistic, seasons, terms, pass rule and family above are **unchanged**. These additions are descriptive and are written now so they cannot be chosen after the results:
1. **More out-of-time week-1 games for the same terms.** Beside the frozen explore-to-confirm result, report an expanding-window version: for each season S from 2019 to 2025 (and 2026 descriptively), fit (a, b) on all earlier week-1 games from 2017 on and score S. Pooled over 2019-2025 this scores more games than 2022-2025 alone. The same primary statistic, the same game-level bootstrap. Descriptive only; the pass rule stays with the 2022-2025 frozen result.
2. **Squared error beside absolute error.** Report the RMSE change next to the MAE change for every row. A small sample gives MAE differences wide intervals, and RMSE is the quantity the least-squares fit minimizes. The primary stays MAE.
3. **2020 sensitivity.** 2020 week 1 was played with few or no fans, which can change home-field effects, and the home-field constant was calibrated on 2016-2020 including 2020. The primary fit includes 2020 as registered. Report the explore fit and the confirm result again with 2020 removed from the fit (confirm unchanged).
4. **No subgroup cuts.** Splits of the roughly 80 explore games (for example by prior-season QB change) were considered and left out so that no cut is chosen after seeing data.
5. **Market benchmark.** The closing-line MAE on the same games is already in the descriptive list. Added: the fitted coefficients are also reported when the target is the nflverse closing spread instead of the result (regress close minus fair on the same two terms, explore seasons only), as a descriptive check on how the market treats week 1 against the carried-over fair margin. No bets.
6. **Access.** Everything uses the pinned cache under `/mnt/project-files/data_snapshots/` and public package installs. No new data source, no greerreNFL file loaded.

## Amendment 2 (2026-12-17, before any week-1 fair margin was simulated; tolerance for known-answer test 6)
Known-answer test 6 (reproduction) is run on the explore seasons only (2017-2021 week 2), not on the confirm seasons, comparing simulated fair margins with `gamesim_inputs_fair_explore.parquet` (branch `claude/project-thread-x3edr9`, fair margins only, no outcomes). The two runs use independent random streams (different chunk positions) and possibly a different cache vintage, so the tolerance is stated now: mean absolute difference at most 0.60 points and absolute mean difference at most 0.15 points over those games. Two independent 1,000-simulation means differ by about 0.58 points in standard deviation on a game with a margin standard deviation of about 13 (arithmetic from 13/sqrt(1000), not a measured value), which is where 0.60 comes from. A miss is reported and investigated before any week-1 fit; it does not change the registration.
Unit tests for known answers 1-5 are `tests/test_week1_term.py` (5 passed on 2026-12-17 before any week-1 data was used).

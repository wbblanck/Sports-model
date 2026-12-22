# Team special-teams numbers for the simulator: pre-registration (2026-12-17; written before any data for this test was read)

Will, 2026-12-17: approved all 18 candidate tests from the nfelo-family review (this is test 5, "special-teams numbers"), each in its own thread.
Idea source: `nfelounits` rates special teams as separate units (audit report `nfelo_repos_review_2026-12-16/nfelounits.md`). Its code, files and parameters are **not** used; the definitions below are ours. **No outcome is predicted here.** Nothing is ranked or dismissed in advance; every piece is tried and reported whatever it shows.

## What exists today (checked in the repo, not assumed)
The simulator lives on branch `claude/project-thread-x3edr9` (commit a00f287; not in `main`). From `docs/gamesim_how_it_works.md` section 2 and `src/nflbet/gamesim/engine.py` / `league.py` / `teams.py` there:
- The simulator's team inputs are 13 numbers (7 offense, 6 defense: sack, scramble, interception, completion, yards per completion, yards per rush, pass-rate-over-expected). Field goals, punts and kickoffs are league-wide:
  - field goal make probability = league table by 3-yard distance bin (`T["fg_make"]`, `L.FGD`), distance = yard line + 18;
  - punt: receiving team's yard line drawn from a league pool by the punting team's field-position bucket (`T["punt_recv"]`, `L.PUNTYL`);
  - kickoff: receiving team's start yard line drawn from a per-season league pool (`kick_start`).
- A search of `src`, `scripts` and `docs` on that branch (2026-12-17) found no team-level kicking, punting or kickoff numbers.
- Part A loss code (`src/nflbet/gamesim/inputs_test.py`), the half-life / prior / carry grids (`H_GRID`, `K_GRID`, `R_GRID`) and the frozen Part A settings (`data/backtests/gamesim_partA_settings.json`) are on the same branch (`docs/gamesim_inputs_preregistration.md`, confirm results in `docs/gamesim_inputs_confirm.md`).

## The six new numbers (3 targets x 2 roles)
Every number is estimated from the team's earlier games only, as for the existing factors: recency weights 0.5^((n-1-i)/h) within the season, plus a prior worth k team-games equal to r x last season's final value (offseason carry); first season = history only, zero prior. The teams in a game use the same pre-game view of both sides (neither is updated before the other's number is read). Team codes use `teams.FRANCHISE`. Events are regular-season only, excluding nothing else except as stated.

**League expectation (centering).** For each season, the league expectation for an event is computed from that season's own regular-season league data (all weeks). It carries no team information and is the same for the baseline and the factor version. It is used so the numbers are deviations from that season's league (kickoff rules changed in 2024; field-goal accuracy has drifted). This uses the whole season's league mean, including later weeks, and is disclosed as a small look-ahead on a team-independent constant.

| Target | Event | Engine definition reused | Numbers | League expectation |
|---|---|---|---|---|
| FG | each field-goal attempt (`play_type == "field_goal"`), made = `field_goal_result == "made"` | `league.fit` fg block, distance = `kick_distance` | `fg_k`: the team's own kicks (logit shift); `fg_d`: kicks against the team (logit shift) | q_i = season make rate in the attempt's 3-yard bin, smoothed (m+1)/(n+2) as in the engine |
| PUNT | each punt, return touchdowns excluded (the engine's definition; blocked punts stay in) | receiver's `yardline_100` at its first snap: 80 on a touchback, else 100 - (yardline_100 - kick_distance + return_yards), clipped 1-99 (`league.fit` punt block) | `pt_k`: the team's own punts; `pt_r`: punts against the team (return and block side); additive yards | season mean of that outcome in the punt's field-position bucket (`L.PUNTYL`) |
| KO | each kickoff with no return touchdown and a first-down next play for the receiving team (the engine's `kick_start` selection) | receiver's `yardline_100` at its first snap | `ko_r`: the team as receiver; `ko_k`: the team as kicker (coverage); additive yards | season mean of that start yard line |

Estimators (written down so the code has no choices left):
- **Yard targets (PUNT, KO).** s_g = sum over the team's events in game g of (outcome - expectation); n_g = events. Number = (sum_g w_g s_g + kn x p0) / (sum_g w_g n_g + kn), p0 = r x last season's final number, kn = k x (mean events per team-game in each role over 2016-2021, fixed constants, no confirm-season data).
- **FG (logit shift).** e_g = sum of (made - q_i), v_g = sum of q_i(1 - q_i) over the team's attempts in game g. Number = (sum_g w_g e_g + kn x vbar x p0) / (sum_g w_g v_g + kn x vbar), vbar = mean q(1 - q) per attempt over 2016-2021, kn = k x mean attempts per team-game in the role over 2016-2021. (One-step shrunk logit estimate of the team's shift.)
- Prediction for an event in the Part A loss: FG p_i = logistic(logit(q_i) + own-role number of the kicking team + opposing-role number of the defending team); PUNT and KO expected outcome = expectation + the two team numbers (additive).

## Seasons and roles (disclosed)
- **Explore: 2017-2021** regular season weeks 2-18 (2016 supplies history and the fixed constants only). Settings (h, k, r) are chosen here.
- **Confirm: 2022-2025** weeks 2-18, run once after Will says go. These games were already used for the simulator's margin, closing-line and input-construction tests (`docs/gamesim_confirm.md`, `docs/gamesim_inputs_confirm.md`, `docs/gamesim_close_compare.md`), so this is a **repeat look at the same games with a statistic that has not been computed on them before**, not fresh data. Part A uses no betting line; Part B uses actual results only.
- **Descriptive only:** 2026 weeks 2-12, reported beside the confirm result, not used for any choice.
- **Not touched:** 2026 weeks 14-18 stay reserved for the frozen held-out check (`docs/gamesim_bundle_preregistration.md`, Amendment 2). Adding this test to that check would need an amendment by Will before 2027-01-13 and before anyone reads those weeks.
- **Data:** the frozen nflverse cache snapshot (`/mnt/project-files/data_snapshots/nflverse_cache_2026-12-10/`, checksums in `SHA256SUMS.txt`), so later nflverse rebuilds cannot change the result. Step 0 reads only column names and non-null counts of the fields named above (no outcomes) and is reported before any loss is computed.

## Part A: factor-level loss (no simulator run)
**Loss per target, summed over the team-game's events** (weeks 2-18; team-games with at least one event; units as weights as in the existing Part A):
- FG: binomial deviance, -[y log p + (1 - y) log(1 - p)] per attempt.
- PUNT, KO: squared error in yards.
**Baseline:** league expectation only (all six numbers 0). The same games and events for every comparison.
**Settings:** for each target, one (h, k, r) used for both of its roles, chosen on explore by the existing A4 procedure: first h in {2, 4, 8, 16, 32} at (k = 8, r = 0.7); then (r in {0.3, 0.5, 0.7, 0.85, 1.0}, k in {4, 8, 16}) at that h; lowest explore loss wins; ties go to the setting closest to (8, 8, 0.7). Frozen in `data/backtests/gamesim_special_teams_settings.json` (with its sha256) before the confirm run.
**Primary Part A statistics (3):** for each target, the percent change in confirm loss of the chosen-setting version versus the league-only baseline.
**Descriptive per-piece results (same interval, not dropped for missing a bar):** fixed (8, 8, 0.7) for every target; each role alone (own-side only, opponent-side only); each target by season; 2026 weeks 2-12.

## Part B: effect on simulated points
**Engine switch (opt-in, default unchanged).** A six-number-per-game input applied inside the existing draws, with no extra random numbers consumed:
- FG make: logistic(logit(table value) + `fg_k` of the kicking team + `fg_d` of the defending team);
- punt: receiving team's drawn yard line + `pt_k` + `pt_r`, clipped to 1-80;
- kickoff: the drawn start yard line + `ko_r` of the receiver + `ko_k` of the kicker, clipped to [1, the largest value in that season's pool]; onside kicks and return touchdowns are unchanged.
Because no extra draws are used, with all six numbers 0 the output is bit-identical to the current engine for the same seed (tested first), and a configuration with the numbers on shares its random numbers with the baseline game by game.
**Configurations (1,000 simulations per game, seed 101, weeks 2-18, same games, as `docs/gamesim_close_compare_preregistration.md` rows 1-2):**
1. Base: G2 + Part A frozen settings (row 2 there; must reproduce that row's margin MAE before anything else is read; any difference, including nflverse revisions, is reported).
2. Base + all three special-teams targets ("ST bundle"), at the explore-chosen settings.
3-5. Base + FG only, + PUNT only, + KO only (descriptive).
6-7 (descriptive, 2025 is in that engine's table fit, so 2022-2024 and 2025 are reported separately): step C engine with factors centered on the 2025 league (row 8 there) and the same + ST bundle.
**Primary Part B statistic (1):** mean over confirm games of |fair margin(ST bundle) - actual home margin| minus |fair margin(base) - actual home margin| (negative = better), weeks 2-18, 2022-2025.
**Descriptive, same intervals:** the same for fair total vs actual total; mean simulated points per team and mean simulated total next to the actual means; the standard deviation and largest absolute change of the fair margin per game between configurations; per-season values. The closing spread's margin MAE appears only as a reference row. No betting claim and no line-based statistic is a verdict here.

## Verdict
- **Primary family of 4:** FG, PUNT, KO (Part A) and the Part B margin statistic. Holm step-down at 0.05 using `nflbet.props.pressure.holm`.
- **p-value:** one-sided, from a season-week cluster bootstrap (4,000 resamples, seed 7): p = max(share of resamples with change >= 0, 1/4,000). Reported with the 95% two-sided interval (2.5% per tail).
- **Pass** for a primary statistic: it is rejected by Holm (improvement). **Inconclusive:** not rejected and the interval includes zero. **Fail:** not rejected and the interval lies entirely on the worsening side. Whether any special-teams number enters the engine is a separate decision for Will; this test changes no frozen configuration.

## Power (before the confirm run, from the explore seasons)
For each primary statistic: the standard deviation of per-week differences on 2017-2021 (Part B: from the same simulation procedure run on the explore seasons, no tuning on it), and the smallest improvement the confirm sample (about 1,020 games, 68 season-weeks) could detect with 80% power at the strictest Holm level (one-sided 0.05/4 = 0.0125), as (z_0.9875 + z_0.80) x SD / sqrt(68), also expressed as a percent of baseline loss. If a primary statistic cannot detect an improvement of a size Will would care about, the report states so next to its result.

## Known answers first (tests written before any data is read)
- FG: with a hand-built set of attempts where one team's kicker is planted at +0.5 logit relative to a known table, the estimator returns about +0.5 given enough attempts, and the loss falls; with every kicker equal (pure noise) the confirm-style loss change stays within sampling error of 0 and the selected h is not systematically small or large.
- PUNT/KO: hand cases for the outcome definitions (a punt from the kicker's own 30 netting 40 yards gives the receiver `yardline_100` 70; a touchback gives 80; a kickoff start is the next play's `yardline_100`), and a planted +3 yard team is recovered with a known half-life (A1 selection picks it).
- Estimator hand case: two games, known weights, known prior; result matches a hand calculation to 1e-9. First season: zero prior.
- Zero numbers give the baseline loss exactly; zero numbers in the engine give a bit-identical simulation (same seed).
- Engine hook hand case: a +1 logit FG number raises the make rate of that team's kicks in a 100,000-game league-average run by the amount the formula gives, and changes nothing else.

## Order of work
1. Commit this (no data read). 2. Step 0 (column names and non-null counts only). 3. Known-answer tests and the engine hook. 4. Explore: settings and power; freeze settings file. 5. **Confirm run only after Will says go** (seasons, definitions, the choice of 4 primaries and the Holm rule are my choices; Will may change them before then). 6. Results written without editorial beyond the criteria above.

## Disclosures
- The numbers are per team, not per kicker or punter: a kicker change mid-season is not seen until the team's recent games reflect it. A per-player version is a separate idea and is not tested here.
- The season-level league expectation uses the whole season (see centering above).
- Part A confirm and Part B use games already used for other tests (repeat look, stated above); special-teams statistics are new on them.
- The four primaries, the chosen grids and the Holm family are my choices made before any data was read; nothing is tuned on confirm.
- The nfelounits repository gave the idea only. No nfelo file or code is read, copied or committed; the repo is public and its license terms are in `audit/nfelo_repos_review_2026-12-16/`.

## Amendment 1 (2026-12-17, still before any data for this test was read; Will asked each idle thread to draft the test as an expert of this repo and of the field would, then follow that)
The expert pass changed these points; everything not listed stays as registered. No outcome is predicted by any of them.
1. **Second Part B primary (slope).** A change of a few tenths of a point in a fair margin moves the margin MAE very little against single-game noise, so MAE alone is a blunt instrument for this question. Added as a primary: the coefficient b on D = (fair margin with the ST bundle - fair margin of the base) in `actual margin - base fair margin = a + b x D`, season-week cluster bootstrap (the form of `closing.coef_interval`), one-sided test of b > 0. b = 1 would mean the engine's size of effect matches the realized size. The margin-MAE difference stays a primary. **The primary family is now 5** (FG, PUNT, KO loss; margin MAE; slope b), Holm at 0.05. Power (above) is computed for all five; the slope's power uses the explore-season SD of its per-week estimates.
2. **Player-level arms (descriptive).** Kickers and punters change within a season, and nflverse carries player ids (`kicker_player_id`, `punter_player_id`). Added as descriptive per-piece rows only: the FG and PUNT own-side number estimated per player (same estimator, same chosen settings, player history across teams; a player with no earlier games falls back to the team number). Team level stays the primary because Will asked for team numbers.
3. **Repeatability check (descriptive, explore).** For each of the six numbers, the correlation across teams between the number built from the odd weeks and from the even weeks of the same season, and from one season's last value to the next season's first-half result. Reported before the confirm run so the size of the real team-to-team spread is on the page next to the loss result.
4. **Look-ahead sensitivity (descriptive).** The season-level league expectation is also recomputed from games strictly before each game (within the season; the previous season's table is used until a bin has 20 events), and the Part A loss re-scored with it. Reported next to the primary, which keeps the whole-season centering.
5. **Outlier note.** Squared error on punts includes blocked punts (kept, as in the engine). A descriptive row re-scores PUNT with punts under 10 yards of net distance removed from both baseline and factor losses.
6. **Per-season reporting is mandatory** for KO because the kickoff rules changed in 2018-19, 2024 and 2025 (the explore seasons are all under the old rule; 2024-2025 are in confirm). Season-level changes are reported, and the confirm verdict for KO is the pooled one as registered; the rule change is stated next to it, not used to drop any season.
7. **Code location.** The Part A loss code, the engine and the frozen settings are on `claude/project-thread-x3edr9`, whose history does not join `main`. The code for this test is stacked on that branch (new module `src/nflbet/gamesim/special_teams.py`, opt-in engine argument, tests, scripts); `teams.py` and `inputs_test.py` are not edited, so nothing already frozen changes. This pre-registration doc is committed first and the code after it.
8. **Gate kept.** Work up to freezing the explore settings and the power numbers proceeds now. The confirm run (2022-2025) is run once and only after those are committed; it is announced to Will before it runs.

## Amendment 2 (2026-12-17, written with the code and the known-answer tests; no explore or confirm loss has been computed. Step 0 read only column names and per-season non-null counts of the fields used.)
1. **Power level.** With the primary family now 5 (Amendment 1), the strictest Holm level is one-sided 0.05/5 = 0.01; the power section's 0.0125 is replaced by 0.01.
2. **Punt shift clip.** A positive punt number moves the receiver's start no further than max(80, its drawn value); a negative one no lower than yard 1. (The first text, "clipped to 1-80", would have pulled returns beyond yard 80 back.) Kickoff: a shift is applied as written (clip [1, max(pool max, drawn value)]).
3. **Zero means untouched.** In the engine each shift is applied only where it is not exactly zero, so with all numbers zero the simulation is bit-identical for the same seed (tested). The engine argument is named `stm`.
4. **Kickoff team roles.** The receiving team is the kickoff row's `posteam` (the engine's own selection requires the next play's offense to equal it) and the kicker is that row's `defteam`. Step 0 counts: see the explore report.
5. **Known-answer tests** are in `tests/test_gamesim_special_teams.py`: outcome definitions on hand-built plays (net punt 70 / touchback 80 / return 60; return touchdowns excluded; field goal made flag; kickoff start), the two estimators against hand calculations (first season zero prior), a planted punter effect recovered (correlation above 0.8, loss falls, interval below zero) and no signal giving no gain, a planted kicker effect recovered, zero numbers reproducing the baseline loss exactly, and the engine hook (identical at zero; field-goal make rate 0.5 becomes 0.731 with +1 logit; punt and kickoff starts move in the direction and by about the amount of the shift). All 29 gamesim tests pass.

## Amendment 3 (2026-12-17, written with the scripts, before the Part B explore simulations finished and before any confirm statistic was computed)
Exact definitions of the descriptive arms from Amendment 1, so the code leaves no choices:
1. **Player level (FG, PUNT own side).** A kicker's or punter's history is the games in which he had at least one attempt or punt (his recency clock counts only those games); same estimator, same chosen (h, k, r), prior = r x his last final value. The opponent-side number stays the team's. A player in his first appearance (no earlier games in the data) uses his team's number for that game.
2. **Look-ahead sensitivity.** League expectation of an event from earlier weeks of its own season only; where a field-goal bin or punt bucket has fewer than 20 earlier events (kickoff: fewer than 100 in total) the previous season's full-season value is used. Same chosen settings, same games. 2016 (history only) has no previous season: its first weeks use the smoothed 0.5 / the game's own mean as a stand-in, disclosed.
3. **Short punts.** Net distance = (punt yard line) + (receiver start) - 100, in yards; punts under 10 yards of net distance are dropped from both the baseline and the factor loss when scoring (factors are still built from every punt).
4. **Part B outputs** (`scripts/gamesim_special_teams.py report_b`): margin-MAE difference and slope b with intervals and one-sided p; the total-MAE difference; mean simulated points per team beside actual; per-season margin-MAE differences; the same for the three single-piece configurations; closing-spread MAE as reference only. Holm over the five primaries uses `nflbet.props.pressure.holm` at 0.05.
5. **Explore code check.** The descriptive arms were run once on the explore seasons to check that the code works; they are in-sample and not used for any choice.

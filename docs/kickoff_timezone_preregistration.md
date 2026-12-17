# Kickoff time and time zone term for the simulator's fair margin: pre-registration (2026-12-17; written before any outcome, residual, loss or kickoff-time value was read)

Origin: test 8 of the 18 candidate tests Will approved on 2026-12-17 ("All of them"; "Each test should have its own thread"), taken from the greerreNFL review (`nfelohfa` report, candidate 1, and the addendum in `00_use_for_our_models.md`). **No outcome is predicted here.** Both signs of the term are allowed, and nothing is ranked or dismissed in advance.

## What exists today (read from the repo and the review reports, not computed this session)
- The simulator's fair margin has one home-field constant (0.0452 on log yards) and no kickoff-time or time-zone term (`docs/gamesim_how_it_works.md` on branch `claude/project-thread-x3edr9`, unmerged). Part B of `docs/gamesim_inputs_preregistration.md` on that branch tried venue, rest, bye, divisional and weeks 2-4; kickoff time and time zone were not among them (confirm result on that branch: all terms +0.085 points [-0.045, +0.218], inconclusive).
- nfelohfa (greerreNFL) has a feature `home_time_advantage`: each team gets an "optimal" kickoff clock of 14:00 shifted by its home time-zone offset (a fixed four-zone table), and the feature is round(|kickoff - away optimal| - |kickoff - home optimal|) in hours. Its weights were fit on random 60/40 splits over 1999-2026, so they include our confirm seasons and are **not** used as coefficients here. nfelohfa is a source of the idea only (statements about it are from the review report, not re-verified this session). The report notes that the time zone of its `gametime` field is not stated in its code.

## Question
Does adding a term for how far each team's body clock is from the kickoff hour, with every input known before the game and the coefficient fitted on explore seasons only, change the margin error of the simulator's fair margin on held-out seasons?

## Seasons and roles (shared roles from project memory; disclosed)
- **Explore: 2017-2021**, regular season weeks 2-18. The coefficient is fitted here and frozen. Exception to disclose: 2021 is where the simulator's h, k, r were originally chosen.
- **Confirm: 2022-2025**, regular season weeks 2-18, run once. These games were already used once for the simulator's margin and closing-line tests and again for Part B, so this is a **repeat look** at the same games with a different term, not fresh data.
- **Descriptive only:** 2026 weeks 2-12, same frozen coefficient, reported beside the confirm result. 2026 weeks 14-18 are reserved for the frozen held-out check (Amendment 2 of `docs/gamesim_bundle_preregistration.md` on branch x3edr9) and are not read.
- **Disclosure about information seen before writing this:** the nfelohfa report states raw, in-sample on/off differences for its `home_time_advantage > 0` feature in home margin versus its own rating (+0.768 over 1999-2026, -0.520 over 2022-2025). I read those lines while preparing this. They are not residuals against our fair margin, the feature is defined differently here, and no definition, window or analysis choice below uses them. The coefficient's sign is fitted from explore data and tested two-sided.
- Week 1 is not in this test (it has no simulated fair margin in the existing files; the week-1 term is a separate test, PR #45).

## Data
- Schedule fields (`season`, `week`, `gameday`, `gametime`, `home_team`, `away_team`, `location`) and results from the pinned nflverse cache `/mnt/project-files/data_snapshots/nflverse_cache_2026-12-10/schedules.parquet`, checked against its `SHA256SUMS.txt` before use. Not the live nflverse load (rebuild announced 2026-12-11).
- Fair margins: the existing G2 fair-margin files on branch x3edr9 (`data/backtests/gamesim_inputs_fair_explore.parquet`, `..._fair_confirm.parquet`, `..._fair_desc2026.parquet`): team factors only, h = 8, k = 8, r = 0.7, hfa 0.0452, 1,000 simulations, seed 101. **Nothing is re-simulated, and I have not opened these files.** The runner loads them at run time (from x3edr9, or from main if x3edr9 merges first). Residual = actual home margin minus fair.
- Team codes: our codes (LV, LA, LAC) only. No greerreNFL file is loaded or committed by this test.

## Definitions (fixed now; Step 0 may only check that they can be computed)
- **Kickoff instant.** `gameday` + `gametime` read as US Eastern clock time (nflverse documents `gametime` as Eastern; **Step 0 checks this on schedule rows only**: Thursday/Monday night games should read 20:15-20:20 or similar, London games 09:30 or 13:30 and so on. If the check contradicts Eastern, the run stops and a dated note fixes the rule before any outcome is read). Converted to a UTC instant with the IANA zone `America/New_York`. Rows with missing `gametime` in weeks 2-18 of the sample: counted and reported, term set to 0, and the row stays in the sample. The `gametime` in the cache is the final recorded kickoff (flexed games included); flex moves are announced 6-12 days ahead, so it is known before kickoff.
- **Team body-clock zone (fixed table, written now):** a team keeps the clock of its home city. IANA zones: America/New_York: BUF MIA NE NYJ NYG PHI BAL WAS PIT CLE CIN ATL CAR JAX TB DET; America/Indiana/Indianapolis: IND; America/Chicago: CHI GB MIN KC HOU DAL TEN NO; America/Denver: DEN; America/Phoenix: ARI; America/Los_Angeles: LV LA LAC SEA SF. Using IANA rules makes Arizona (no daylight saving) line up with Pacific in summer and Mountain after the clocks change, with no hand rule. Franchise moves inside the sample (OAK to LV, SD to LAC, STL to LA) are all Pacific, so team codes map the same way. Any code not in the table stops the run (no guessing).
- **Body-clock hour of team T at kickoff:** the local clock hour (fractional, hours since midnight) of the kickoff instant in T's zone, call it b_T.
- **Distance from the reference hour:** D_T = |b_T - 14.0|. The 14:00 reference is the one used by nfelohfa (taken as the idea's published constant, not tuned; a physiological claim is not made). 12:00 and 16:00 references are reported as descriptive variants only.
- **Primary term for a non-neutral game:** X = D_visitor - D_home, in hours. Positive: the visitor's body clock is further from the reference than the home team's. X is 0 when the two zones agree. Neutral-site games (`location` = Neutral) get X = 0 and stay in the sample (the "home" label has no meaning there; both teams travel); their X computed the same way is reported descriptively.
- Nothing about X uses any outcome, injury or line; it is a function of the schedule alone.

## Term and fit (one coefficient)
- Adjusted margin = fair + c x 1[non-neutral] + t x X, in points added to the home margin per hour of X.
- **c and t are fitted together by least squares on explore residuals (2017-2021, weeks 2-18), no intercept, then frozen.** c is a control: it recalibrates the league-wide home-field level, so t measures X against other non-neutral games, not against the simulator's overall bias.
- **Baseline for the primary statistic:** fair + c x 1[non-neutral] (the same frozen c). The primary therefore isolates the time/zone term. The comparison against raw fair is reported as descriptive.

## Statistics
- **Primary (one statistic):** over 2022-2025 weeks 2-18, MAE of (fair + c x 1[non-neutral] + t x X) minus MAE of (fair + c x 1[non-neutral]), explore coefficients frozen. Negative means closer to the actual margin.
- **Interval:** season-week cluster bootstrap, 4,000 resamples, seed 7 (as in Part B). A two-sided bootstrap p-value is reported so any later joint Holm across the 18 nfelo tests can use it (`nflbet.quant.stats.holm`, applied afterward; the 18 threads are separate and this one does not wait for the others).
- **Family and correction:** one confirmatory statistic, so the family is 1 and the Holm level is 0.05 two-sided. Power analysis below.
- **Pass:** the 95% interval is entirely below zero and the Holm-adjusted p is below 0.05. **Inconclusive:** an interval that includes zero. An interval entirely above zero is reported as the term worsening margin error. The sign of t is reported with its explore standard error and is not part of the pass rule.
- **Descriptive, reported whatever they show, never dropped for missing a bar** (each is refitted on explore only, then scored on confirm, unless stated):
  - Counts: games by season with X = 0, |X| >= 1, |X| >= 2, |X| >= 3; mean residual by X bucket and by season (explore, confirm, 2026).
  - Reference-hour variants: 12:00 and 16:00 in place of 14:00; and the nfelohfa-style rounded X (whole hours).
  - Separate home and visitor distances (two coefficients, D_visitor and D_home) in place of the difference.
  - Signed zones crossed (visitor home-zone offset from the game's zone, in hours, east travel positive), without any kickoff hour, to separate "time zone" from "kickoff hour".
  - Slot by direction table: kickoff slot (early Sunday window, late Sunday window, Sunday/Monday/Thursday night, other day) by visitor direction (travels west to east, east to west, same zone): n, mean residual, sample size, no test.
  - Neutral-site games with X computed from both teams' body clocks, reported separately.
  - Each confirm season as its own row (sign table).
  - Adjusted vs raw fair, and the same on the nflverse closing spread (`spread_line`) MAE for the same games. No bets, no ROI.
  - 2026 weeks 2-12 on the same frozen terms (95% interval).
  - X together with the Part B venue term B1 (walk-forward, K = 32, centered as in Part B Amendment 2), since a team's home zone is a property of its venue. Only if the Part B code can be reused unchanged from x3edr9.
- Nothing here changes the engine, the frozen held-out configuration or any live tracker. Whether the term enters the engine is a separate decision for Will.

## Known answers first (tests written and passed before any real residual is read)
1. With t = 0 and c = 0 the adjusted margin equals the fair margin exactly.
2. Hand cases for X: Pacific visitor at an Eastern home team at 13:00 ET gives D_visitor = 4, D_home = 1, X = 3; the same game at 20:15 ET gives X = -3 (D_visitor = 3.25, D_home = 6.25); same-zone games give X = 0 at any kickoff; swapping home and visitor flips the sign of X.
3. Arizona: a game in a week when Arizona is on Pacific-equivalent time versus a week after the clocks change gives the correct zone offset (checked against the IANA rules in two dated cases).
4. Leak check: changing the score, result, spread or fair margin of any game does not change X for any game (checked on a cache copy); X changes only when `gameday`, `gametime` or a team code changes.
5. Residuals planted as pure noise (sd 13): fitted (c, t) within sampling error of 0, and the primary interval includes 0 in at least 93 of 100 planted runs.
6. Planted effect of +0.3 points per hour of X on non-neutral games: t recovered within its standard error; planted effect only on neutral games: t near 0 (neutral X = 0 by definition).
7. Zone table: every team code in the cache for 2017-2026 maps or the run stops; the printed mapping is committed with the explore results.

## Power (before the confirm run)
From the explore seasons: the number of games with |X| >= 1 per season (Step 0, schedule only), the standard deviation of per-week differences in MAE (adjusted minus baseline) on explore, the standard error of t, and the smallest MAE change the confirm sample (about 1,020 games, 68 season-weeks) could detect at two-sided 0.05 with 80% power. If the sample cannot detect a practically meaningful change, the report says so beside the result.

## Order of work
1. Commit this. 2. Step 0: check the Eastern-clock reading of `gametime` on schedule rows, missing `gametime` counts, zone-table coverage, counts of X buckets per season, no residuals, no outcomes. 3. Known-answer tests. 4. Explore fit of (c, t) and power, frozen and committed. 5. **Confirm run only after Will says so**, once; the script refuses to run if its output exists. 6. Results written without editorial beyond the criteria above.

## Possible fresh check (not part of this registration unless Will says so)
The 2027 regular season is the first data no one has seen for any of these tests. If Will wants it, the frozen coefficients could be scored on 2027 games by hand after the season. Needs Will's yes before it is added here.

## Disclosures
- Every definition above (team zone table, 14:00 reference, absolute-distance form, X as visitor minus home, the c control, MAE as the statistic, season-week bootstrap, explore 2017-2021) is my choice made before any outcome or kickoff-time data were read. Nothing is tuned. The 14:00 reference comes from nfelohfa's published constant and is not a claim that 14:00 is a performance peak.
- The term assumes a team stays on its home clock. Teams that arrive days early partly adapt, so a null here would not speak to travel in general; this test measures only this schedule-based definition.
- The confirm seasons are a repeat look. The G2 configuration is used for consistency with Part B; results do not transfer automatically to other configurations or to the engine's step-C settings.
- X overlaps with other pending nfelo tests that use the same fair margins (surface mismatch, home-field refit, week-1 term). Each is its own pre-registration; no joint model is fitted here.

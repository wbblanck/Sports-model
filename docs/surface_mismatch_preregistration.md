# Playing-surface mismatch term for the simulator's fair margin: pre-registration (2026-12-17; written before any outcome, residual, loss or surface value was read)

Origin: test 9 of the 18 candidate tests Will approved on 2026-12-17 ("All of them"; "Each test should have its own thread"), taken from the greerreNFL review (`nfelohfa` report, candidate 2, and the addendum in `00_use_for_our_models.md`). **No outcome is predicted here.** Both signs of the term are allowed, and nothing is ranked or dismissed in advance.

## What exists today (read from the repo and the review reports, not computed this session)
- The simulator's fair margin has one home-field constant (0.0452 on log yards) and no surface term (`docs/gamesim_how_it_works.md` on branch `claude/project-thread-x3edr9`, unmerged). Part B of `docs/gamesim_inputs_preregistration.md` on that branch tried venue, rest, bye, divisional and weeks 2-4; surface was not among them (confirm result on that branch: all terms +0.085 points [-0.045, +0.218], inconclusive).
- nfelohfa (greerreNFL) has a feature `dif_surface` (1 when the home and away teams' "local surface" differ and the game is on the home team's local surface). It defines a team's local surface from the whole season's home games, including games after the one being scored, and back/forward-fills across seasons. That is a look-ahead, which this test removes. Its weights were fit on random 60/40 splits over 1999-2026, so they include our confirm seasons and are **not** used as coefficients here. nfelohfa is a source of the idea only (statements about it are from the review report, not re-verified this session).

## Question
Does adding a term for "home team on its usual surface, visitor's usual surface differs", with "usual" defined only from earlier games and the coefficient fitted on explore seasons only, change the margin error of the simulator's fair margin on held-out seasons?

## Seasons and roles (shared roles from project memory; disclosed)
- **Explore: 2017-2021**, regular season weeks 2-18. The coefficient is fitted here and frozen. Exception to disclose: 2021 is where the simulator's h, k, r were originally chosen.
- **Confirm: 2022-2025**, regular season weeks 2-18, run once. These games were already used once for the simulator's margin and closing-line tests and again for Part B, so this is a **repeat look** at the same games with a different term, not fresh data.
- **Descriptive only:** 2026 weeks 2-12, same frozen coefficient, reported beside the confirm result. 2026 weeks 14-18 are reserved for the frozen held-out check (Amendment 2 of `docs/gamesim_bundle_preregistration.md` on branch x3edr9) and are not read.
- **Disclosure about information seen before writing this:** the nfelohfa report states raw, in-sample on/off differences for its surface feature in home margin versus its own rating (+0.769 over 1999-2026, -0.051 over 2022-2025). I read those lines while preparing this. They are not residuals against our fair margin, and no definition, window or analysis choice below uses them. The coefficient's sign is fitted from explore data and tested two-sided.
- Week 1 is not in this test (it has no simulated fair margin in the existing files; the week-1 term is a separate test, PR #45).

## Data
- Schedule fields (`season`, `week`, `gameday`, `home_team`, `away_team`, `location`, `surface`, `roof`, `stadium_id`) and results from the pinned nflverse cache `/mnt/project-files/data_snapshots/nflverse_cache_2026-12-10/schedules.parquet`, checked against its `SHA256SUMS.txt` before use. Not the live nflverse load (rebuild announced 2026-12-11).
- Fair margins: the existing G2 fair-margin files on branch x3edr9 (`data/backtests/gamesim_inputs_fair_explore.parquet`, `..._fair_confirm.parquet`, `..._fair_desc2026.parquet`): team factors only, h = 8, k = 8, r = 0.7, hfa 0.0452, 1,000 simulations, seed 101. **Nothing is re-simulated, and I have not opened these files.** The runner loads them at run time (from x3edr9, or from main if x3edr9 merges first). Residual = actual home margin minus fair.
- Team codes: our codes (LV, LA, LAC) only. No greerreNFL file is loaded or committed by this test.

## Definitions (fixed now; Step 0 may only check that they can be computed)
- **Surface class.** Lower-case and strip the nflverse `surface` string. Class **natural** if it contains "grass" (this puts hybrids such as "dessograss" in natural; Step 0 lists the distinct strings and how many fall in each class). Class **artificial** if it is non-blank and contains "turf", or is one of "astroplay", "a_turf". Any non-blank string that matches neither rule is **not guessed**: the run stops, the string is reported, and the rule is amended in a dated note before any outcome is read. Blank is **unknown**.
- **Usual surface of team T before game g.** Take T's home games (T is the nflverse `home_team`, `location` = Home, i.e. not neutral) with a known surface class that are strictly earlier than g by (season, week), across seasons back to the start of the cache. Use the last **8** of them. Usual = the majority class; a tie is broken by the class of the most recent of those games. Fewer than 1 such game gives "unknown". Nothing from game g's week or later enters. The team's own away games and neutral-site games do not enter (the visitor's "usual" is where it plays at home).
- **Mismatch indicator M for a non-neutral game g:** M = 1 when (the game's surface class is known) and (home usual is known) and (visitor usual is known) and (game surface = home usual) and (visitor usual differs from home usual); otherwise M = 0. Neutral-site games get M = 0 and stay in the sample. Unknown values give M = 0 and are counted and reported by season.
- Game surface is the `surface` recorded for game g itself (a schedule attribute fixed before kickoff, not an outcome).

## Term and fit (one coefficient)
- Adjusted margin = fair + c x 1[non-neutral] + s x M, in points added to the home margin.
- **c and s are fitted together by least squares on explore residuals (2017-2021, weeks 2-18), no intercept, then frozen.** c is a control: it recalibrates the league-wide home-field level so that s measures M against other non-neutral games, not against the simulator's overall bias.
- **Baseline for the primary statistic:** fair + c x 1[non-neutral] (the same frozen c). The primary therefore isolates the surface term. The comparison against raw fair is reported as descriptive.

## Statistics
- **Primary (one statistic):** over 2022-2025 weeks 2-18, MAE of (fair + c x 1[non-neutral] + s x M) minus MAE of (fair + c x 1[non-neutral]), explore coefficients frozen. Negative means closer to the actual margin.
- **Interval:** season-week cluster bootstrap, 4,000 resamples, seed 7 (as in Part B). A two-sided bootstrap p-value is reported so any later joint Holm across the 18 nfelo tests can use it (`nflbet.quant.stats.holm`, applied afterward; the 18 threads are separate and this one does not wait for the others).
- **Family and correction:** one confirmatory statistic, so the family is 1 and the Holm level is 0.05 two-sided. Power analysis below.
- **Pass:** the 95% interval is entirely below zero and the Holm-adjusted p is below 0.05. **Inconclusive:** an interval that includes zero. An interval entirely above zero is reported as the term worsening margin error. The sign of s is reported with its explore standard error and is not part of the pass rule.
- **Descriptive, reported whatever they show, never dropped for missing a bar:**
  - M-games count and mean residual by season for explore, confirm, 2026; M = 0 non-neutral games for comparison; unknown counts.
  - Direction split: M with home natural / visitor artificial, and M with home artificial / visitor natural, each refitted alone on explore and scored on confirm.
  - Window variants of "usual": last 4 and last 16 earlier home games.
  - Two-sided comparator, labelled look-ahead: the nfelohfa-style definition (team's most-played home surface in the same season, including later games). Reported only to show how much the look-ahead matters; it is not a valid forecasting definition.
  - M together with the Part B venue term B1 (walk-forward, K = 32, centered as in Part B Amendment 2), since a team's home surface is mostly a property of its venue. Only if the Part B code can be reused unchanged from x3edr9.
  - Each confirm season as its own row (sign table).
  - Adjusted vs raw fair, and the same on the nflverse closing spread (`spread_line`) MAE for the same games. No bets, no ROI.
  - 2026 weeks 2-12 on the same frozen terms (95% interval).
- Nothing here changes the engine, the frozen held-out configuration or any live tracker. Whether the term enters the engine is a separate decision for Will.

## Known answers first (tests written and passed before any real residual is read)
1. With s = 0 and c = 0 the adjusted margin equals the fair margin exactly.
2. Hand cases for "usual surface": a toy schedule where a team plays 8 games on one class then moves to the other shows the class flips only as the majority of the last 8 flips; a tie takes the most recent game's class; a team's first-ever home game gives "unknown".
3. Leak check: changing the surface, score or result of game g, or of any game in g's week or later, does not change M for game g (checked by perturbing the toy schedule and a cache copy).
4. Residuals planted as pure noise (sd 13): fitted (c, s) within sampling error of 0, and the primary interval includes 0 in at least 93 of 100 planted runs.
5. Planted +1.0 point on M games: s recovered within its standard error; planted effect only on neutral games: s near 0 (neutral M = 0 by definition).
6. Surface-class rule: every string in the cache is mapped or the run stops (item above); the mapping table is printed and committed with the explore results.

## Power (before the confirm run)
From the explore seasons: the number of M = 1 games per season (Step 0, schedule only), the standard deviation of per-week differences in MAE (adjusted minus baseline) on explore, the standard error of s, and the smallest MAE change the confirm sample (about 1,020 games, 68 season-weeks, M = 1 count from Step 0) could detect at two-sided 0.05 with 80% power. If the sample cannot detect a practically meaningful change, the report says so beside the result.

## Order of work
1. Commit this. 2. Step 0: distinct `surface` strings and their class under the rule above, counts of M = 1, M = 0 and unknown per season, no residuals, no outcomes. 3. Known-answer tests. 4. Explore fit of (c, s) and power, frozen and committed. 5. **Confirm run only after Will says so**, once; the script refuses to run if its output exists. 6. Results written without editorial beyond the criteria above.

## Possible fresh check (not part of this registration unless Will says so)
The 2027 regular season is the first data no one has seen for any of these tests. If Will wants it, the frozen coefficients could be scored on 2027 games by hand after the season. Needs Will's yes before it is added here.

## Disclosures
- Every definition above (surface classes, 8-game window, majority rule, M, the c control, MAE as the statistic, season-week bootstrap, explore 2017-2021) is my choice made before any surface or outcome data were read. Nothing is tuned.
- The confirm seasons are a repeat look. The G2 configuration is used for consistency with Part B; results do not transfer automatically to other configurations or to the engine's step-C settings.
- A team's usual surface mostly tracks its venue, so M overlaps with venue effects; the B1 comparison above is descriptive for that reason.

## Amendment 1 (2026-12-17; before any surface string, schedule value, residual or outcome for this test was read)
Origin: Will asked each idle thread to put the question "how would an expert of our repo and of the field draft this test?" and to go with the recommendation (message of 2026-12-17 06:33 UTC). This is that review of the text above. Nothing was run or opened for it; the only outside look was one web search, which returned injury-rate studies on grass versus turf and **no published analysis of surface mismatch against margins or spreads**, so no outside validation of the design exists to cite. The search says nothing about whether the term works.
1. **Main effects added so that s is the mismatch alone.** With M only, the coefficient also carries any difference between "home usual is artificial" and "home usual is natural" games, and any visitor-from-artificial difference, because M depends on both teams' surfaces. Define HT = 1 when the home usual surface is artificial, AT = 1 when the visitor's usual surface is artificial (both 0 when unknown or neutral). The four surface pairings are then separated into two main effects and one interaction.
2. **Fit.** Explore least squares, no intercept: adjusted = fair + c x 1[non-neutral] + h x HT + a x AT + s x M. **Baseline** = fair + c0 x 1[non-neutral] + h0 x HT + a0 x AT, with (c0, h0, a0) fitted separately on the same explore residuals without M. Both sets are frozen before confirm. The **primary statistic is unchanged in form**: confirm MAE(adjusted) minus MAE(baseline), same bootstrap, family of 1, same pass rule.
3. **Reported beside the primary, descriptive:** s, h, a with season-week cluster-bootstrap intervals (explore fit and the confirm refit for reference only); the four surface-pairing cells (home natural/visitor natural, home natural/visitor artificial, home artificial/visitor natural, home artificial/visitor artificial) with game counts and mean residuals by season.
4. **Known answers:** planted +1.0 on HT only (no M effect): s within sampling error of 0, h recovered. Planted +1.0 on M only: s recovered, h and a near 0. Item 1 (zero terms) now means c = h = a = s = 0.
5. **Power** also reports the explore standard error of s and the smallest |s| detectable at two-sided 0.05 with 80% power given the confirm M = 1 count.
6. **Order of work is unchanged.** Step 0 and the known-answer tests come first. Because Will delegated the "how to proceed" decision on 2026-12-17, the confirm run follows the explore freeze in the same session without another prompt, in a separate commit made after the frozen coefficients and power are committed. The script still refuses to run if its output exists.
7. Everything else above stands.

## Amendment 2 (2026-12-17; written after Step 0 listed the distinct surface strings and their counts across all seasons in the schedule file, before any residual, fair margin or outcome for this test was read)
1. **Step 0 result (schedule field only).** The cache `surface` strings are: `grass` 4,128; `fieldturf` 1,807; `astroturf` 490; `sportturf` 337; `matrixturf` 230; blank 172; `astroplay` 118; `a_turf` 112; `grass ` (trailing space) 93; `dessograss` 61. Under the class rule above: natural = `grass`, `grass `, `dessograss` (4,282); artificial = `fieldturf`, `astroturf`, `sportturf`, `matrixturf`, `astroplay`, `a_turf` (3,094); unknown = blank (172). No string is unmapped, so the stop rule did not trigger. Schedule has 7,445 `Home` and 103 `Neutral` rows, seasons 1999-2026.
2. **Look-back scope clarified.** "T's home games" for the usual-surface rule includes postseason home games (nflverse numbers postseason weeks above 18, so strict ordering by (season, week) holds). The scored samples remain regular season weeks 2-18.
3. **Known-answer item 3 corrected.** M depends on game g's *own* surface by definition, so the leak check is: changing the surface, score or result of any game in g's week or later, other than g's own surface field, leaves both teams' usual surfaces (HT, AT) for g unchanged.

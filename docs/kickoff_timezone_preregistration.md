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

## Amendment 1 (2026-12-17, before Step 0; still no outcome, residual, spread or kickoff-time value read)
Will asked how an expert in the field and in this repo would draft this test. I then searched the literature, which I had not done before writing the original text. **Read this session:** the abstracts of Smith, Guilleminault and Efron 1997 (PMID 9381059) and Roy and Forest 2018 (J Sleep Res 27:86-89, PMID 28568314), and the full text of Smith, Efron, Mah and Malhotra, *Sleep* 2013;36(12):1999-2001 (PMC3825451). Brager and Mistovich 2017 (PMID 27893483, title only) was not read. **No outcome is predicted.** The published sign is used only to say which direction the pass rule checks; the reverse sign is reported as such.

What the 2013 paper did (read from its Methods and Results): NFL games since 1970 between an East Coast team (home field in the Eastern zone) and a West Coast team (Pacific zone), starting after 8 pm Eastern, any day of the week, home and away games; 106 games (17 EC teams, 6 WC teams), plus 293 daytime games (1 pm and 4 pm Eastern) of the same match-ups as control. Outcome x = WC score minus EC score plus the point spread (positive = West beat the spread), pushes removed, point spread taken closest to game time. One-sample t-test of x against 0; chi-square of the evening versus daytime cover split; linear regression for year, home field, game time and point spread. Their reported figures: WC beat the spread in 70 vs 36 evening games and 143 vs 150 daytime games; mean x 5.26 (SE 1.33, n = 106) evening and 0.16 (SE 0.80, n = 293) daytime; Set 1 = 1970-94 (n = 64), Set 2 = 1995-2011 (n = 42). Roy and Forest (5 seasons, three leagues) report direction (west, east, same zone) and number of zones by day and evening, with a trend only for the NFL (F = 2.86, p = 0.058). The press release summarising Smith 2013 says performance peaks in the late afternoon; I did not find that in the paper's Methods. My 14:00 reference came from nfelohfa, not from that rationale.

### What changes
1. **New primary P1, a replication of the published exposure on the closing line.** No parameter is fitted, so there is no explore step: the hypothesis was fixed by the 2013 paper from data ending in 2011.
   - *Exposure:* a regular-season game (weeks 1-18) whose home and away teams are one Eastern-zone team (BUF MIA NE NYJ NYG PHI BAL WAS PIT CLE CIN ATL CAR JAX TB DET IND) and one Pacific-zone team (LV, LA, LAC, SEA, SF; OAK, SD, STL under their old codes where the pinned file uses them), non-neutral, with the nflverse kickoff clock (Eastern, daylight saving as recorded) at 20:00 or later. "After 8 pm EST" is ambiguous between the printed clock and fixed standard time; the printed clock is the registered reading, and a fixed-EST reading (20:00 EST = 21:00 EDT) is a descriptive variant.
   - *Control:* the same Eastern-versus-Pacific match-ups with the kickoff clock from 12:30 to 17:00 inclusive.
   - *Outcome x:* (Pacific team score minus Eastern team score) plus the spread in the Pacific team's favour, from the nflverse `spread_line` closing spread. The sign convention of `spread_line` is verified on hand cases in Step 0, not assumed. Pushes removed, as in Smith.
   - *Seasons:* 2012-2025 regular season, run once. These start after the 2011 end of the published sample and are not the 2022-2025 games used for the simulator work, but the 2012-2016 games were read for earlier tests in this repo (Elo, key numbers; none used kickoff time or time zone). 2026 weeks 2-12 are descriptive only; 2026 weeks 14-18 are not read.
   - *Statistic:* the mean of x over evening games, and the difference in mean x between evening and daytime games. Season-cluster bootstrap, 4,000 resamples, seed 7, two-sided 95% intervals and p-values.
   - *Pass:* both intervals entirely above zero (West advantage as published), with the Holm-adjusted larger of the two p-values below 0.05. If either interval includes zero the result is inconclusive; an interval entirely below zero is reported as the opposite sign.
2. **Family and correction.** The family is now two: P1 (above) and P2 (the continuous X term on the simulator fair margin, unchanged from the original sections). Holm at 0.05 across the two. The earlier "family of 1" statement is replaced.
3. **P2 keeps its definitions and seasons.** Its reference hour stays 14:00 as the registered primary because nothing may be changed after seeing data; 16:00 and 18:00 references are added to the descriptive variants, since the paper's late-afternoon rationale (as quoted in the press release only) points later.
4. **Added descriptive items (reported whatever they show):**
   - Smith's regression on the P1 sample: x on year, Pacific team at home, kickoff clock and spread size.
   - Direction by zones table in Roy and Forest's style: visitor west-to-east, east-to-west, same zone, by day and evening, using all zone pairs, cover rate and mean x against the closing spread, with n.
   - Pacific team home versus away within evening games; Thursday, Sunday and Monday nights separately.
   - Controls: rest-day difference (nflverse `home_rest`, `away_rest`) and an indicator for a Denver home game, since altitude and travel distance are not in the repo's data. No travel-distance control is claimed.
   - Mountain and Central zone teams in the direction table (Smith used only Eastern and Pacific).
   - The same exposure scored against the simulator fair margin (2022-2025) and against a second close from lines.csv (test 1) if both can be joined without committing any greerreNFL file.
   - Within-team view: each Pacific team's evening minus daytime mean x.

### Known answers added
- *Spread sign:* hand-built cases (home favoured by 3, home wins by 7 gives a home cover of 4; the same seen from the away side gives -4; the Pacific team as visitor and as host) pass before real games are scored.
- *Exposure rule on Smith's own period:* applied to 1999-2011 schedule rows only (inside Smith's sample, so not held out), the rule must give no more than 42 qualifying evening games (Smith's Set 2, 1995-2011). A larger count means my definition differs from his: the run stops and a dated note fixes it before any 2012-2025 result is read. This step reads schedule rows only, not scores or spreads.
- Planted effect and pure-noise checks as in the original list, applied to P1's code (noise sd 13.7, the SD implied by Smith's reported SE and n).

### Power (replaces the original power paragraph for P1)
Smith's reported SE and n imply an SD of x of about 13.7 points (1.33 times the square root of 106, computed this session). With N qualifying 2012-2025 evening games, the smallest mean x detectable at two-sided 0.05 and 80% power is about 2.8 times 13.7 divided by the square root of N. Step 0 counts N from the schedule alone and writes the resulting detectable effect beside the result. If the 2012-2025 sample cannot detect an effect of the size Smith published (5.26), the report says so beside the result. P2's power paragraph is unchanged.

### Fresh check
The 2027 regular season is the first data no one has seen for any of these tests. The frozen P1 rule and the frozen P2 coefficients could be scored on 2027 games after the season. Needs Will's yes before it is added.

### Order of work (replaces the original list)
1. Commit this amendment. 2. Step 0 (schedule rows and column names only): Eastern-clock reading of `gametime`, counts of qualifying evening and daytime games per season, the 1999-2011 count check above, zone coverage, missing `gametime`. 3. Known-answer tests. 4. P2 explore fit and power for both parts, frozen and committed. 5. **P1 and P2 confirm runs only after Will says so**, once each; the scripts refuse to run if their outputs exist. 6. Results written without editorial beyond the criteria above.

### Disclosures added
- I read the 2013 paper's results (including its reported cover counts and means) before fixing these definitions. The definitions follow the paper's Methods, not its results; the choices that are mine (clock reading, 12:30-17:00 control window, 2012 start, Holm family of two) were fixed before any 2012-2025 value was read.
- The confirm seasons for P2 remain a repeat look. P1's seasons were not used for any time or zone test before, but 2012-2016 were read for other tests.

## Amendment 2 (2026-12-17, after Step 0 on schedule fields only; no score, spread, residual or fair margin has been read)
`scripts/kickoff_tz_step0.py` read only `season, week, game_type, gameday, weekday, gametime, home_team, away_team, location` from the pinned cache (SHA256 of `schedules.parquet` matched `SHA256SUMS.txt`). Its full output is `docs/evidence/kickoff_tz_step0.txt`. The first runs found two errors in my own text, fixed here before any outcome is read.
1. **St. Louis is not Pacific.** Amendment 1 listed STL among the Pacific teams. The Rams played in St. Louis (Central time) through 2015 and are code LA from 2016. **Pacific zone for P1 and P2 = LV (OAK before 2020), LA (2016 on), LAC (SD before 2017), SEA, SF.** STL is Central and is not an Eastern or Pacific team. My first count under the wrong rule was 48 evening games for 1999-2011, which would have failed the "no more than 42" check; the corrected rule gives 33 (below).
2. **The original zone table lacked OAK, SD and STL**, which are in the cache (OAK appears in 2017-2019, inside the explore seasons, so the "unknown code stops the run" rule would have fired). Added to the P2 table: OAK = America/Los_Angeles, SD = America/Los_Angeles, STL = America/Chicago.
3. **Monday-night clock in 2000-2005.** nflverse stores those kickoffs as "09:00" (9 PM Eastern without AM/PM): 17 rows per season, all Monday, none after 2005. Rule: a Monday `gametime` of "09:00" in a season up to 2005 is read as 21:00. This only touches the 1999-2011 known-answer check; the P1 and P2 seasons (2012 on, 2017 on) have no such rows. `gametime` is missing for 248 regular-season rows in 1999 only, so 1999 is outside the check (2000-2011 is counted).
4. **Eastern reading supported on schedule rows:** the most common Sunday kickoff is 13:00, Monday nights 20:15/20:30, Thursday nights 20:15/20:20/20:25, and international games 09:30 (London and Munich), consistent with Eastern clock time.

**Step 0 counts (regular season, non-neutral Eastern-versus-Pacific games, Eastern clock):**
- 2000-2011 evening games (>= 20:00): 33, within Smith's 42 for 1995-2011 (a different period, so this is a consistency check, not a match); the registered stop rule is not triggered.
- **2012-2025: evening N = 71, daytime control N = 353.** 2026 (weeks present in the file, not yet filtered to 2-12): 7 evening, 19 daytime. Evening by weekday 2012-2025: Monday 33, Sunday 31, Saturday 4, Thursday 3. Clock values: 20:15 (26), 20:20 (26), 20:30 (18), 20:00 (1). One evening game starts at exactly 20:00; the registered rule (20:00 or later) keeps it, and a run without it is a descriptive variant.
- **Detectable effect (80% power, two-sided 0.05), computed this session from Smith's implied SD of 13.69:** evening mean x 4.55 points (N = 71); evening-minus-daytime difference 4.99 points (71 vs 353). Smith's published evening mean is 5.26. The 2012-2025 sample is therefore powered only for effects near the published size, and the report will say so beside the result. 2026 and 2027 games are not pooled into P1; any 2027 scoring is a separate look (see "Fresh check").

**Next:** known-answer tests, then the P2 explore fit (explore seasons only). Neither confirm run starts without Will's word.

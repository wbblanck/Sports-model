# Weather terms in the simulator's team inputs: pre-registration (2026-12-17; written before any weather or outcome data for this test was read)

Will approved all 18 candidate tests from the nfelo-family repo review (2026-12-17) and asked for one thread per test. This is test 6, "Weather". **No outcome is predicted here.** Nothing is ranked or dismissed in advance. The result is reported whatever it is, including "inconclusive".

**Question.** If a game's wind, temperature and roof are added to the simulator's per-game prediction for completion rate, yards per catch, interceptions and yards per rush, does the Part A loss (how well the pre-game numbers predict what a team's offense does in that game) go down?

## What exists today (read from the repo and the 2026-12-16 review, not tested here)
- The engine has no weather input (`src/nflbet/gamesim/teams.py`, `engine.py`). Part A of `docs/gamesim_inputs_preregistration.md` defines the loss this test reuses: per team-game, for each target, the pre-game prediction is the baseline combination of the team's offense factor and the opponent's defense factor (`src/nflbet/gamesim/inputs_test.py`, `losses`). Targets and definitions are those in `teams.py`: `comp` = completions out of non-sack, non-scramble, non-interception attempts; `int` = interceptions out of attempts; `ypc` = yards per completion; `ypr` = yards per run (scrambles included).
- Team factors are built from earlier games only and are not weather-adjusted, so a team's past weather exposure sits inside its factors. This test does not change that (see Not included).
- Wind exists in the repo for 2000-2026 outdoor, non-neutral games as Open-Meteo ERA5 10 m wind in knots, mean of the kickoff hour and the next three (`data/weather/game_wind.csv`, `src/nflbet/sources/weather.py`). Temperature is **not** in that file. nflverse `temp` and `wind` are also in the schedule file but are missing for many outdoor games in some seasons (see Step 0), so they are not the primary source.
- nfelounits (a repo not copied here; no nfelo file is committed or used) applies wind and temperature S-curves. The 2026-12-16 review reports its constants as hand-set midpoints (wind 18 after a 5 shift, temp 32, base 1.5, slope 10/midpoint). They are quoted as numbers in form F2 below as the review reports them; that is taken from the review, not re-derived here, and is not evidence for any form.

## Step 0 (already done, disclosed): what was looked at
Only non-outcome counts: for regular-season games 2016-2026 in the frozen schedule cache (`/mnt/project-files/data_snapshots/nflverse_cache_2026-12-10/`, SHA256SUMS), the number of games with a non-null `roof`, `temp`, `wind`, and how many of them have a row in `data/weather/game_wind.csv`. No pbp, score, result or line was read. Findings that shape the definitions below:
- `roof` is non-null for all but 11 games over all seasons. Open-Meteo wind covers nearly all outdoor/open non-neutral games 2016-2025 (e.g. 2022: 182 of 187 outdoor/open games; 2024: 173 of 178).
- nflverse `temp` and `wind` are non-null for far fewer outdoor games in some seasons (2022: 96 of 187; 2023: 150 of 191). That uneven coverage is why temperature and wind both come from Open-Meteo.
- `game_wind.csv` holds no neutral-site games and no indoor games.

## Seasons and roles (shared with the other nfelo-test threads, disclosed)
- **Explore: 2017-2021**, regular-season weeks 2-18 (2015-2016 are history for the factors). Coefficients and the power check are fit here and then frozen.
- **Confirm: 2022-2025**, weeks 2-18, run once. These games were already used for the simulator's margin and closing-line tests and again for the Part A tests of `docs/gamesim_inputs_preregistration.md` (same four targets among them). This is a **repeat look at the same outcomes with a different question**, not fresh data.
- **Descriptive only:** 2026 weeks 2-12 (weather for those games needs the fetch below). Not used for any choice.
- **Reserved:** 2026 weeks 14-18 are not touched by this test. Any held-out check of a weather term on them is a separate step that needs its own declaration after week 18 (not before 2027-01-13).
- Will may change these seasons before the confirm run.

## Weather inputs (definitions fixed now)
- **Source.** Open-Meteo archive (ERA5 reanalysis), hourly 10 m wind speed in knots (already in the repo) and 2 m temperature in °F (`temperature_2m`, `temperature_unit=fahrenheit`), each the mean over the kickoff hour (UTC, rounded down) and the next three, same window and code as `sources/weather.py`. The temperature fetch runs in GitHub Actions (the sandbox cannot reach Open-Meteo) as a manual dispatch **after this file is committed**, and covers 2017-2025 outdoor non-neutral games plus 2026 through week 12. It reads only where and when games were played.
- **Realized, not forecast.** Weather here is what the reanalysis says happened at kickoff. Before a game, only a forecast exists. This test measures what realized weather adds to the Part A loss; a forecast-driven version would be a separate test.
- **Roof.** nflverse `roof`: `dome` or `closed` = indoor; `outdoors` or `open` = outdoor (an open retractable roof is treated as outdoor; stated, not checked). `roof` null: game excluded.
- **Games in the sample.** Indoor games (any site) and outdoor non-neutral games that have both wind and temperature. Outdoor games missing either value, outdoor neutral-site games, and null-roof games are excluded from **every arm**, so all arms are scored on identical team-games. Counts excluded are reported by season.

## Terms (fixed form; coefficients fitted on explore and frozen)
Each target t gets an additive shift to its baseline prediction, the same for both teams in the game: logit scale for `comp` and `int`, log scale for `ypc` and `ypr`. `sack`, `scr` and `proe` are not modified (their loss equals the baseline's exactly).

**Arms** (all use the baseline factors h = 8, k = 8, r = 0.7 of Part A):
- **B0** no shift (today's engine).
- **B1** one intercept per target (a level shift).
- **W1** B1 plus form F1.
- **W2** B1 plus form F2.

**F1 (linear).** x1 = wind_kn / 10; x2 = (temp_F - 60) / 10; x3 = indoor indicator. For indoor games x1 = x2 = 0. The centre 60°F is a fixed constant, not tuned.
**F2 (S-curve, nfelounits shape).** s_w = 1 / (1 + 1.5^(-(x - 18) * 10 / 18)) with x = clip(wind_mph - 5, 0, 30) and wind_mph = 1.15078 x wind_kn; s_c = 1 - 1 / (1 + 1.5^(-(T - 32) * 10 / 32)) with T = max(0, temp_F), so a higher value means colder (orientation chosen here; the direction used inside nfelounits was not verified); x3 = indoor indicator. For indoor games s_w = s_c = 0. Only the shapes and midpoints are fixed; the heights are fitted.

**Why B1 exists.** Earlier work in this repo found that a level miscalibration gave factors with a nonzero mean fake credit (`docs/reviews/2026-12-04_sim_and_column_review.md` on branch `claude/project-thread-3pn8mq`). The primary comparison is therefore W against B1, so only what the weather terms add beyond a level shift counts. B1 against B0 is reported separately.

**Fit.** Per target, on explore team-games only, weeks 2-18, once:
- `comp`, `int`: logistic regression of successes out of trials with the baseline logit as a fixed offset (maximum likelihood, Newton steps to convergence 1e-10);
- `ypc`, `ypr`: weighted least squares of (observed log yards per unit - baseline prediction) on the terms, weights = the number of units (same weights as the Part A loss).
No penalty, no feature selection. Coefficients are saved to `data/backtests/gamesim_weather_explore.json` and frozen before the confirm run. Nothing is refit on confirm.

## Statistics
**Loss.** Exactly the Part A per-target loss (`inputs_test.losses` definitions: binomial deviance for rates, trials x squared log-yield error for yards), summed over the confirm team-games.
**Primary statistic.** The mean over the four modified targets of the percent change in confirm loss, **W vs B1** (negative = lower loss), with a season-week cluster bootstrap (4,000 resamples, seed 7), as in `inputs_test.cluster_pct_interval` but averaged over the four targets only.
**Primary verdicts (family of 2, Holm at 0.05, two-sided):** P1 = W1 vs B1; P2 = W2 vs B1. Bootstrap p = 2 x min(share of resamples >= 0, share <= 0), with 1/(reps+1) added to each share. The smaller p is compared with 0.025 and, if it passes, the other with 0.05. **Pass** = point estimate below 0 and p within its Holm threshold. **Worse** = point estimate above 0 and p within the threshold. Otherwise **inconclusive**; no minimum practical size is set, and the result is reported as it is. Intervals shown are at the first Holm step (tail 0.0125).
**Descriptive (reported with the same interval, no verdict, nothing dropped for missing a bar):**
- per target (comp, int, ypc, ypr) for P1 and P2;
- W1 pieces one at a time with the intercept: wind only (x1), temperature only (x2), indoor only (x3);
- B1 vs B0;
- W1 and W2 vs B0;
- per season;
- the same arms with the frozen Part A settings (`data/backtests/gamesim_partA_settings.json`, `teams.factors_by_target`) in place of h = 8, k = 8, r = 0.7, coefficients refit on explore for that base;
- 2026 weeks 2-12 with the frozen explore coefficients.

## Power (before the confirm run)
1. **Minimum detectable change.** From the explore data, the bootstrap standard error of the P1 and P2 statistics at the explore sample, scaled by sqrt(explore clusters / confirm clusters) to the confirm sample (68 season-weeks), giving the smallest mean percent change detectable at the first Holm step with 80% power, as in Part A. The explore standard error uses in-sample coefficients, so it is a rough guide; this is stated next to the number.
2. **Planted-effect check.** On the explore team-games (not confirm), outcomes are simulated from the baseline prediction with a planted weather effect: per 10 knots of wind and per 10°F below 60°F, a change of 0.01, 0.02 or 0.05 on the logit scale (`comp`, `int`) or log-yield scale (`ypc`, `ypr`), applied to all four targets, using the real weather values and trial counts. For each size, 200 repetitions (seed 11) of the whole pipeline (fit on the first half of the seasons, score on the second half) give the share of repetitions that pass P1. If P1 cannot detect a planted effect of a size one would care about, the report says so beside the result.
If a primary statistic cannot detect an effect of a practically meaningful size, an inconclusive result is read as "cannot tell".

## Known answers first (tests written and passing before any real weather or outcome row is used)
- Hand cases: binomial deviance and weighted squared-error loss on small hand-built tables with a known offset; F1 and F2 feature values at hand-computed points (e.g. wind_mph = 23 gives x = 18 and s_w = 0.5; T = 32 gives s_c = 0.5; indoor rows give zeros).
- A planted wind effect on synthetic team-games (e.g. -0.04 log yards per 10 kn on `ypc`) is recovered by the fit within sampling error; with no planted effect all fitted weather coefficients are within sampling error of 0 and the primary statistic's interval includes 0 in at least 90% of 200 null repetitions.
- A planted level shift is absorbed by B1, and the W vs B1 statistic stays within noise of 0.
- With every coefficient set to 0, W1, W2 and B1 losses equal B0 exactly; `sack`, `scr`, `proe` losses equal B0 exactly in all arms.
- The weather join gives both teams of one game the same game's weather; excluded-game counts match a direct count.

## Order of work
1. Commit this file (PR for Will's review). 2. **Ask Will before anything below runs.** 3. Fetch temperature (and 2026 wind through week 12) in Actions by manual dispatch. 4. Known-answer tests. 5. Explore fit, minimum detectable change and planted-effect check, results written to `docs/gamesim_weather_explore.md`. 6. **Confirm run only after Will says so**; the script refuses to run if its output file exists. 7. Results written in `docs/gamesim_weather_results.md` without editorial beyond the criteria above.
Planned files: `src/nflbet/gamesim/weather_test.py`, `scripts/gamesim_weather.py`, `scripts/fetch/game_temp.py` (extends the wind fetch), `tests/test_gamesim_weather.py`, `data/backtests/gamesim_weather_{explore,confirm}.json`. The code reuses `inputs_test.py` and the frozen Part A settings, which live on the unmerged branch `claude/project-thread-x3edr9` (see Amendment 1 for how they are brought in).

## Not included (each would need its own registration)
- Adjusting past games' contributions to team factors for the weather they were played in.
- Weather terms for `sack`, `scr`, `proe`, kicking, or tempo; precipitation or humidity.
- A simulator run (total-points or margin error with weather in the engine) and any use of forecast weather.
- Using the weather terms in the engine; whether anything enters it is Will's decision after the result.

## Disclosures
- Forms, centre values, grids and the Holm family are my choices, made before any weather or outcome data were read. The F2 constants are taken from the 2026-12-16 review of nfelounits, with the temperature orientation chosen here.
- The confirm games were used before (a repeat look).
- Realized weather, not forecast.
- Games with indoor roofs carry no weather; their only term is the indoor indicator.

## Amendment 1 (2026-12-17, before the temperature fetch and before any weather or outcome row was read)
Will asked for the design to be redrafted as an expert in this repo and in football analytics would draft it, and to go with that recommendation. Changes, none of which alters the primary verdicts P1 and P2, the seasons, the forms or the pass rule above:
1. **Source check (non-outcome, reported before the explore fit).** Open-Meteo ERA5 is a gridded reanalysis, not a stadium reading. On 2017-2021 outdoor games where nflverse `wind` and `temp` are also non-null, report for wind (nflverse mph converted to knots) and temperature: n, correlation, mean difference and least-squares slope of Open-Meteo on nflverse. Descriptive; no scores or results are read.
2. **Sensitivity arm S-nflverse (descriptive).** W1 and W2 refit on explore and scored on confirm using nflverse `wind` and `temp` in place of Open-Meteo, on the games where nflverse has both. B1 is recomputed on the same games.
3. **Arm W1h (descriptive, history adjusted).** Removes the weather effect from past games before the team factors are built. Step 1: W1 coefficients b0 are fit on explore as registered. Step 2: each past team-game's observed value is adjusted by b0 for its own weather: for yards, observed yards x exp(-shift); for rates, the observed proportion p becomes p e^(-shift) / (1 - p + p e^(-shift)) (odds scaled; 0 and 1 stay put), with shift = the fitted weather part of that game's term (indoor indicator included, intercept excluded). Step 3: factors are rebuilt from the adjusted history with h = 8, k = 8, r = 0.7. Step 4: coefficients are refit on explore with the rebuilt factors, frozen, and scored on confirm against B1 computed on the unadjusted factors. Reported with the same interval; it joins the family only if Will asks before the confirm run.
4. **Code location.** `claude/project-thread-x3edr9` has no common history with `main`, so it cannot be merged or used as a base. The three pieces this test needs are copied byte-for-byte: `src/nflbet/gamesim/inputs_test.py`, `data/backtests/gamesim_partA_settings.json`, and the `factors_by_target` / `part_a_settings` additions to `src/nflbet/gamesim/teams.py`. No other file from that branch is copied.
5. **Fetch scope.** The temperature fetch re-queries the same stadium-seasons as the wind file and writes `data/weather/game_temp.csv` (game_id, kickoff_utc, temp_f); it also fills 2026 through week 12 for wind and temperature. It runs as a manual workflow dispatch in Actions.
6. **Confirm gate unchanged.** The confirm run is one-shot and stays behind Will's own go after he has seen the explore stage.

## Amendment 2 (2026-12-17, still before any weather or outcome row was read; written while building the code and its known-answer tests)
1. **W1h leaves the completion column unadjusted.** In `teams.py` the completions column is both the success count of the completion rate and the denominator of yards per catch, so adjusting it would change yards per catch. W1h therefore adjusts interceptions (odds scaled), yards on completions and yards on runs only; the completion rate's history is left as observed. Amendment 1 item 3 is read with this exception. W1h stays descriptive.
2. **Null-calibration test.** Amendment-free text above says the primary interval includes 0 in at least 90% of 200 null repetitions. The known-answer test is changed to the property the pass rule depends on: in repeated no-effect data (fit on one half, scored on the other), the share of repetitions whose Holm-level interval lies entirely below 0 (a false pass) is at most 5%. Fitting extra coefficients on one sample and scoring on another adds estimation noise, so the null statistic need not sit at 0; the test is about false passes, not about where the null centres.
3. **Planted-effect check details.** The planted shift is a decrease of the stated size per 10 kn of wind and per 10°F below 60°F (same sign on all four targets, chosen only to have one fixed direction); yard-target noise uses the standard deviation estimated from the explore residuals; each repetition's bootstrap uses 1,000 resamples; fit seasons 2017-2019, scored seasons 2020-2021. Pass = Holm first-step p <= 0.025 and point estimate below 0.
4. **Sample.** Team-games are scored only where the game has a weather row under the rules above; the arms are compared on the same rows. Counts of games kept per season are written to the output files.
5. **Run order.** Run `gamesim_weather.py sourcecheck`, then `explore`; the explore results are written up in `docs/gamesim_weather_explore.md` before the confirm gate is raised to Will.

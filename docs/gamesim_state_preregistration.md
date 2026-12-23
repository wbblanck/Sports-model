# Simulator by game state: pre-registration (2026-12-17; written before any game-state outcome was read)

Will, 2026-12-17: approved all 18 candidate tests from the nfelo review; this is test 18. The question: take real mid-game situations, finish each game 1,000 times in the simulator, and score its win and cover probabilities against what happened. It checks the part of the engine the aggregate counts cannot see, including the late-game rules (timeouts, spikes, kneel-downs, onside kicks, no try after a game-ending overtime touchdown), which so far were checked only through averages. **No outcome is predicted here.**

## Step 0: can the engine start from a mid-game state? (answer to this question, done before this registration)
- **As it stands, no.** `engine.simulate` always begins at the opening kickoff: 3,600 s, 0-0, a random opening receiver, a kickoff start position, and (with `ext`) 3 timeouts each. There is no argument for a different starting state.
- **A small switch makes it possible.** `scripts/gamesim_state_start.patch` adds `simulate(..., start=...)`, a dict of per-element arrays: score (N, 2), seconds left, possession, the opening-kickoff receiver, second-half flag, yard line, down, yards to go, timeouts left (N, 2). It only overwrites the initial values; with `start=None` nothing changes. The patch applies to branch `claude/project-thread-x3edr9` (which holds the engine with `ext`; that branch is not merged to `main`, so the runner for this test builds on it, as the other simulator tests do). *Note 2026-12-23: the switch is now in `src/nflbet/gamesim/engine.py` itself, unchanged and off by default, so the patch file was removed.*
- **Hand cases on synthetic states** (`scripts/gamesim_state_feasibility.py`; 20,000 simulations each, zero team factors, no play-by-play outcomes read, tables `gamesim_league.json` and `gamesim_rules_2025_26_fix.json`). Results, mechanical only:
  - A. One second left, home leads by 3, away has the ball: the margin stays +3 in 99.62% of runs (a single snap can still score).
  - B. Home leads by 7 with 110 s left, home has the ball 1st and 10 on its own 25. Without `ext` (old rule: kneel inside 2:00) the margin stays +7 in 100% of runs. With `ext` and the away team holding 3 timeouts the margin stays +7 in 91.17% (kneels per game 0.84: the rule-based kneel waits because the downs left cannot run the clock out against 3 timeouts). With `ext` and the away team holding 0 timeouts the margin stays +7 in 100% (3.0 kneels per game).
  - C. Tied at the start of the second half (1,800 s, second-half flag set): mean combined points 20.84, against 41.73 for the default full game. (Kickoff pool set to 75 yards from the goal for these hand cases.)
  - D. `start=None` returns exactly the same scores as the unpatched call (same seed): identical.
- **What the switch cannot reproduce** (disclosed limits): whether the clock was running when the state began (spikes are unavailable on the first simulated snap), the drive's earlier plays, and players' in-game injuries. Overtime states are excluded. These limits are part of what this test measures.

## Disclosures
- Seen so far: the repo's code and docs, project memory (including aggregate simulator results and the nfelo review text), and the Step 0 hand cases above. **No game-state outcome, and no state-level simulator output on real games, has been read.**
- Seasons 2022-2025 were already used, in aggregate, in registered simulator tests (margin and total error against the close, inputs tests). The games and their final scores are therefore not fresh; the state-level analysis here is new. The held-out status of **2026 weeks 14-18** (single check after week 18, `docs/gamesim_plan.md`) is not touched by this test.
- No nfelo file is used or committed anywhere in this test.
- The review suggested the nfl_cover_probability 14-feature model as a reference. It is not used: it is not in this repo and its refit needs an xgboost interface change. A reference model that is in this registration (below) takes its place. Adding the 14-feature model needs an amendment before 2022 results are read.

## Season roles
- **Reference-model training:** 2016-2021 (state logistic regressions below; fitted once, frozen).
- **Explore (shakedown and power numbers, descriptive):** 2022, weeks 2-18. Allowed there: fix implementation faults in state extraction or scoring; compute variances for the power analysis. Not allowed: change the arms, hypotheses, marks, pass rule, or any engine table. Every change after the first 2022 look is written as a dated amendment here before 2023-2024 outcomes are read.
- **Confirm (once):** 2023 and 2024, weeks 2-18, pooled. Engine tables in the arms were fitted on 2025 and 2026 weeks 1-12, so these seasons are outside the table fit (out of sample, not out of time).
- **Not used here:** 2025 and 2026 weeks 1-12 (inside the table fit); 2026 weeks 13-18 (reserved). Optional prospective extension to 2026 weeks 14-18 after week 18, only by amendment on Will's word.

## States
Regular-season games with a final result. Per game, up to seven pre-snap states: the first play row with a non-missing down (any play type, so kneels and spikes are not selected out) at or below each game-clock mark, inside the required quarter, and within 90 s of the mark (`m - 90 < seconds left <= m`).

| mark (s left) | 2700 | 1800 | 900 | 600 | 300 | 180 | 120 |
|---|---|---|---|---|---|---|---|
| quarter | 2 | 3 | 4 | 4 | 4 | 4 | 4 |

- **Late stratum:** marks 300, 180 and 120. All other marks form the early stratum.
- Fields from play-by-play at the row's start: scores (`total_home_score`, `total_away_score`), seconds left, possession, `yardline_100`, down, yards to go. **Timeouts left** are recounted from the timeout rows themselves with `rules._timeouts_left` (the file's own remaining-timeouts columns already include a timeout taken right after the row). Second-half flag = quarter >= 3. Opening-kickoff receiver = `posteam` of the game's first kickoff row. A game missing any of these for a mark loses that mark; counts of missing states are reported.
- States with the possessing team's field position, down and distance exactly as the row shows; the clock-running flag is not set (disclosed above).

## Arms (1,000 simulations per state, seed 101, same states and factors for every arm)
Team factors: as in the registered confirm (frozen constants file, h = 8, k = 8, r = 0.7), built from play-by-play using only earlier games, **centered on the 2025 league rates** (`TM.league_rates` on 2025), the centering the 2025-26 tables need (close-compare rows 7-8). No injury or quarterback layer. Home field: the registered constant, none at neutral sites. Kick pools and extra-point rates: season-to-date as in `run.pools_for`.
- **R0, rules off:** `gamesim_league_2025_26_full.json`, `ext=None`, `clock_mult=1.0722` passed to `simulate`.
- **R1, rules on:** same tables, `ext = Ext(gamesim_rules_2025_26_fix.json, fix=None)` (clock multiplier is inside the rules file; do not also pass `clock_mult`). R1 minus R0 is the effect of the rule package (timeouts, spikes, rule-based kneel, onside kick, no try after a game-ending overtime touchdown, and the rule file's seconds-per-snap table).
- **R2, step C frozen configuration:** R1 plus the far-pool fix (`gamesim_fix_2025_26.json`, far on, pshift and fumble off). Descriptive only.

Probabilities per state (home team): `p_win = (wins + 0.5 x ties + 0.5) / (n + 1)` over n = 1,000 runs, where a run's final margin includes overtime. `p_cover = (c + 0.5)/(c + u + 1)` where c = runs with margin > `spread_line` and u = runs with margin < `spread_line`; runs landing exactly on the line are dropped from that state's count. Closing spread `spread_line` is home-favored positive, so the home side covers when result > `spread_line`.

## References (fitted on 2016-2021 states, frozen)
- **Ref-1 (win):** logistic regression on the same state fields. With tau = (seconds left + 30)/3,600 and `poss` = +1 if home has the ball, -1 otherwise: features d/sqrt(tau), spread x sqrt(tau), poss/sqrt(tau), poss x (50 - yardline_100)/(50 sqrt(tau)), plus an intercept; d = home score - away score. Unpenalized, fitted once.
- **Ref-1 (cover):** logistic regression for "home covers" (pushes dropped) on (d - spread)/sqrt(tau), poss/sqrt(tau), poss x (50 - yardline_100)/(50 sqrt(tau)), intercept.
- **Descriptive only, outside the tests:** nflverse's own `home_wp` at the state row (from the pinned cache `/mnt/project-files/data_snapshots/nflverse_cache_2026-12-10/`). Its model was trained on seasons including these, so it is not an independent benchmark.
All probabilities are clipped to [0.0005, 0.9995]. Actual outcome y = 1 home win, 0 home loss, 0.5 tie (win); cover: 1 / 0, pushes dropped.

## Primary hypotheses (family of 4, Holm, family-wise alpha 0.05)
Metric: mean per-state log loss, paired difference, pooled over the confirm seasons; interval by game-cluster bootstrap (4,000 resamples, seed 7; states from one game share a cluster); two-sided bootstrap p-value = 2 x min(share of resamples with difference <= 0, share >= 0), floored at 1/4,001.
- **H1:** win log loss, late stratum, R1 minus R0.
- **H2:** cover log loss, late stratum, R1 minus R0.
- **H3:** win log loss, all marks, R1 minus Ref-1.
- **H4:** cover log loss, all marks, R1 minus Ref-1 (cover).
**Pass for a hypothesis:** Holm-adjusted p < 0.05 and a negative difference (R1 lower log loss). A significantly positive difference is reported as "R1 worse". Anything else is "no difference found" (or "cannot tell" if flagged underpowered below). Each hypothesis is judged on its own; four independent verdicts, no overall pass.

## Power analysis (stated before outcomes)
- Smallest difference of interest: **0.005** in mean per-state log loss.
- From the 2022 explore run: per-stratum SD of the paired per-state differences and the game-cluster bootstrap standard error SE22. Projected confirm standard error = SE22 x sqrt(games in 2022 / games in 2023-2024). Minimum detectable difference at 80% power under the first Holm step (two-sided alpha 0.0125, z = 2.50) = (2.50 + 0.84) x projected SE.
- If that value for a hypothesis exceeds 0.005, a non-significant result for it is labeled **"underpowered: cannot tell"**, not "no effect". The numbers are reported before the confirm run starts.
- Simulation noise: with 1,000 runs a probability has a sampling standard error up to 0.016. It adds the same kind of noise to every arm, so paired differences are affected less than single log losses; it is reported with a split-half check (two seeds, 500 runs each) on 2022.

## Descriptive reporting (no tests)
Log loss and Brier by arm, mark and stratum; reliability table (deciles) and calibration slope for R0, R1, Ref-1; R2 against R1; nflverse `home_wp`; late-game rule counters per state (kneels, spikes, timeouts called, onside kicks) for R1; counts of states and games per mark and of missing states. No betting claim, no pick list, no ROI.

## Known answers first (before any real state is simulated)
1. State extraction on a hand-built mini play-by-play: timeout recount, second-half flag, kickoff receiver, window and quarter rules, missing-state handling.
2. Engine hand cases of Step 0 re-run as tests (A-D above) in `tests/`.
3. Scoring: hand-computed log loss, tie and push handling, probability clipping.
4. Reference model: fitted on synthetic Brownian-motion games with a known drift and noise level recovers the generating win probability within tolerance; a noise-only outcome gives slope near 0.
5. Planted signal found, noise not: an arm whose probability equals the generating probability beats a degraded arm through the bootstrap and Holm code; two arms differing only by noise give no rejection at the stated rate.

## Steps and gates
1. This registration and the Step 0 patch are committed (this PR). Nothing is run on real games.
2. Code and known-answer tests (no outcomes). 
3. **Will's go** -> 2022 explore run, power numbers, amendments if any.
4. **Will's go** -> confirm run on 2023-2024, once. Cost note: about 3.8k states per season-pair per arm at 1,000 runs; three arms; run at most 3 processes at a time (a fourth ran out of memory before).
Output: `docs/gamesim_state_results.md`, files `data/backtests/gamesim_state_*`.

## Amendment 1 (2026-12-17, after Will asked how an expert would draft this test and a recommendation was written; before any run; still no game-state outcome read)
Where this amendment and the text above differ, **this amendment governs**.

**A1. Direct rule-behavior check (new, Family B).** Final-result log loss is an indirect measure of the late-game rules, so the rules are also compared on what happens. For every late-stratum state (marks 300, 180, 120), from the state row to the end of regulation: real counts from play-by-play of kneels (`qb_kneel`), spikes (`qb_spike`), timeouts called (`timeout` = 1, by the trailing / leading / tied team) and onside kickoffs (`desc` contains "kicks onside"); simulated counts of the same events from R1's engine counters (`stats['ext']`; R0 has no such counters and is not compared). Each count is a mean per state; difference = simulated minus real, game-cluster bootstrap (4,000 resamples, seed 7), reported by mark and by possession situation (possessing team leading, trailing, tied). **Family B (Holm, alpha 0.05, 4 tests):** kneels, spikes, timeouts, onside attempts, pooled over the late stratum. A **mismatch** is called when the adjusted interval excludes 0 and |difference| >= 0.05 events per state (my choice of tolerance; Will can change it before the 2022 run). No mismatch is not called "agreement" unless the interval lies inside +/-0.05. Family B is separate from the outcome family below.

**A2. Close-game late stratum replaces the all-late stratum in H1 and H2.** The rules matter where the game is close. **H1 and H2 now use late-stratum states with |home score - away score| <= 8 at the state row** (known before the state is played; not outcome-based). The full late stratum (any score) is reported as a secondary row. Marks, arms and metric are unchanged.

**A3. Outside benchmark.** New **H5: win log loss, all marks, R1 minus nflverse `vegas_home_wp`** (win probability that includes the pregame spread; column present in the pinned 2023 cache; its model was trained on seasons including these, and the pinned cache predates nflverse's 2026-12-11 model rebuild, so it is a non-independent benchmark and said so in the report). The outcome family is now **H1-H5, Holm, family-wise alpha 0.05**. Plain `home_wp` stays descriptive. **A second reference, Ref-2,** built from nflfastR's documented win-probability feature list, is added as a descriptive row once I have opened its source and copied the list into a dated amendment (from memory it includes score difference, seconds left, timeouts, down, distance, field position and a spread-by-time term; **not verified**). Until that amendment exists Ref-2 is not used.

**A4. Clock-running flag set from the data.** `simulate(start=...)` also takes `rc` (clock still running after the previous snap), and `rc_team` is the team in possession. Per state, `rc` = 1 when the previous play row of the game was a pass or run by the same possessing team with no timeout, no penalty, no incompletion, no touchdown and `out_of_bounds` not 1 (the same definition `rules.fit` uses for spikes, plus `out_of_bounds`). This replaces the "not set" statement in the limits above. Step 0 case E (synthetic): trailing by 3, 35 s left, 2nd and 10, no timeouts; spikes per simulated game 0.0117 with the flag false and 0.1299 with it true. Patch and script updated.

**A5. Checks outside my own code.** (a) Tie-out: my timeout recount against nflverse's `posteam_timeouts_remaining` / `defteam_timeouts_remaining` (those columns include a timeout taken in the very next row, so the comparison adds it back); the share of states that agree is reported before the 2022 run, and above 1% disagreement stops the run until explained. (b) A **second, independent extraction** of the state table written by the `adversary` teammate from this document alone, without my code; the two tables are compared row by row, and every difference is resolved in a dated amendment before 2022 outcomes are scored.

**A6. Seasons and power.** **Reference model training changes to 2016-2018** (was 2016-2021), freeing 2019 and 2021 as additional out-of-fit seasons (2020 excluded as in earlier tests). Rule: after the 2022 run, compute the minimum detectable difference for each of H1-H5 (80% power, first Holm step with five tests: two-sided alpha 0.01, z = 2.58, so MDE = (2.58 + 0.84) x projected SE). The confirm set is **2023-2024 if every MDE is at most 0.005; otherwise 2019, 2021, 2023 and 2024.** Decided before any confirm outcome is read. Any hypothesis still above 0.005 is labeled "underpowered: cannot tell". The two-sided Holm step for Family B uses its own four tests.

**Known answers added:** the rule-behavior counters (hand-built games with known numbers of kneels, spikes and timeouts); the closeness filter; the `rc` extraction on a hand-built play sequence.

## Amendment 2 (2026-12-17, after Will's "Go"; implementation clarifications and the 2022 explore look; no 2023-2024 or other confirm outcome read)
Results of the 2022 look are in `docs/gamesim_state_explore_2022.md`. Nothing below changes an arm, a mark, a hypothesis or a pass rule.
- **Tie-out convention (A5a).** nflverse's timeouts-remaining columns include a timeout taken in the very next row for some rows and not for others, so the registered rule "add it back" matched only part of the states (1.3% disagreed in 2022). A state now agrees if the recount equals the column as it stands or with the next-row timeout taken into account. Result on 2022: 0.39% agree with neither, under the 1% stop rule. The remaining disagreements are consistent with failed replay challenges (each costs a timeout; seen in the play-by-play for the six states checked); the recount does not model challenges, so the recount is kept as registered and the limit is disclosed.
- **Second extraction (A5b)** done on 2022: identical to mine on all 1,785 states and 13 fields.
- **Rule-behavior counts (A1)** are to the end of the game, overtime included, on both the real and simulated side (the engine counters run into overtime). Timeouts are counted as the trailing team (offense if tied) and the other team, both in the engine counters (`toA`, `toB`, added to the patch) and in the real counts. The Family B tests use total timeouts; per-side counts are reported descriptively.
- **Bootstrap p-value floor** is 1/4,000 (the repo helper `props.pressure.boot_p`), not 1/4,001.
- **Confirm-set rule (A6) applied.** After the 2022 run the minimum detectable differences are 0.0104 (H1), 0.0111 (H2), 0.0149 (H3), 0.0165 (H4), 0.0162 (H5) with four confirm seasons and 0.0147, 0.0158, 0.0211, 0.0233, 0.0230 with two: all above 0.005. The registered rule therefore sets the **confirm set to 2019, 2021, 2023 and 2024**, and any hypothesis that is not significant there is labeled "underpowered: cannot tell". Reference model Ref-1 was fitted on 2016-2018 as amended and is frozen in `data/backtests/gamesim_state_refs.json`.
- **Run notes.** The first R0 process for 2022 produced no output and was rerun with the same configuration and seed; the other two arms ran once. The split-half noise check used R1 with seeds 201 and 202 at 500 runs each (numbers in the explore document). The explore run changed no code after the numbers were seen except the addition of the noise-check command.
- **Cost of the confirm run.** Not measured precisely; the 2022 arms ran in the background for tens of minutes each, and the confirm run has four seasons per arm. Run at most three processes at a time.

## Amendment 3 (2026-12-17, written after the confirm simulations had finished and before they were scored; no confirm outcome had been read)
- Will's go for the confirm run came through the joint-table thread ("Go for all") and was taken as the go for this test. The joint-Holm table (PR #62) may later apply a shared bar across tests; this document's own Holm family of five (and Family B of four) is as registered.
- The 2019 timeout tie-out came out at 1.07% (18 of 1,680 states), above the 1% stop rule. Will chose on a decision card: include 2019 and add a sensitivity row. The sensitivity row drops every state that agrees with neither convention in all four seasons (44 states), a wider cut than the 18 in 2019, because the same flag is computed for all seasons by one function.
- Report layer: `cmd_report` pools the seasons and states Holm-adjusted verdicts; "underpowered: cannot tell" is applied when the pooled sample's MDE exceeds 0.005 and the Holm test does not reject.
- Three simulations died without output on first launch and were rerun with the same configuration and seed (disclosed in `docs/gamesim_state_results.md`).

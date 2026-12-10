# What FTN charting data could do for the game simulator (2026-12-10)

**Status: exploratory and descriptive. Regular seasons 2022 and 2023 only (the declared exploration seasons). No 2024-2026 data, no lines, prices or market data were read. Everything below is a hypothesis, not a finding.** Code: `scripts/ftn_sim_scan.py` (rerun: `PYTHONPATH=src python scripts/ftn_sim_scan.py`); every number here is in its printed output.

## The answer first

FTN adds flags on each play: play action, screen, blitzers, motion, catchable ball, drop, and so on. The simulator has none of these concepts. After scanning 2022-23:

- **Worth testing (in this order):** (1) the **defense's blitz rate** as a defense number for sack and completion; (2) the offense's **play-action rate** as a stable offense number, aimed at yards per completion, the simulator's least year-to-year stable yardage number; (3) the **catchable-ball rate** as a less noisy stand-in for a team's completion skill; (4) a **screen versus non-screen split** of the pass outcome, for the shape of the distribution rather than its average; (5) **box count** for run yards, but only if the simulator ever gets a formation model.
- **Not worth using:** drop rate and interception-worthy rate as team numbers (pure noise, like the simulator's own interception number); the team screen rate (flips between years); RPO, trick play, throw-away; `read_thrown` (its codes in the data do not match its dictionary, so no conclusions); and every flag recorded after the snap (catchable, drop, interception-worthy, out of pocket, created reception, contested) as a play-level input, because the simulator draws the outcome itself and would be conditioning on the thing it is drawing.
- **Honest caveat on stability:** with 32 teams a correlation must be above about 0.35 to be told apart from zero, and we have two seasons. Several FTN style rates (play action, motion, no-huddle, defensive blitz) are as stable as the simulator's existing team numbers, but **stable is not the same as useful**: nothing here shows that they predict outcomes beyond the numbers the simulator already has. That is what the pre-registered test in section 6 would measure.
- The simulator's own interception number is noise in these two seasons (split-half and year-to-year correlations near zero), consistent with the other analyst's finding (`ftn_flags_t1_diagnosis_2026-12-10.md`).

## 0. Join check

FTN has 89,868 rows for 2022-23. Joined on game_id + play_id (both cast to Int64); the play-by-play was filtered with `league.scrimmage` (regular season, passes, runs, accepted-penalty no-plays; kneels, spikes and two-point tries out).

| item | result |
|---|---|
| scrimmage rows kept | 72,078 (2022: 35,906; 2023: 36,172) |
| of those with an FTN row | 72,078 = 100.0% in both seasons, for dropbacks, runs and penalty no-plays |
| FTN rows not in regular-season play-by-play | 4,101, all week 19 or later (postseason) |

Matched dropbacks used below: 40,903 (36,256 pass attempts). Designed runs: 26,582. A play-by-play row counting as FTN-covered does not mean every field was charted: see non-null shares below.

## 1 and 2. Every FTN column, and what it could touch in the simulator

"Share non-null" is among our matched dropbacks (all columns were 1.000 unless shown; share over all FTN rows is in the script output). Definitions are from the nflverse FTN charting data dictionary (nflreadr.nflverse.com, dictionary_ftn_charting) read this session. "Ignored?" = the simulator has no such concept today.

| Column (type) | Non-null | Definition (dictionary) | Simulator table or probability it could touch | Ignored? |
|---|---|---|---|---|
| ftn_game_id, nflverse_game_id, season, week, ftn_play_id, nflverse_play_id, date_pulled | 1.000 | IDs, season, week, pull date | none (keys and metadata) | n/a |
| starting_hash (text) | 0.998 | hash the ball was placed (L/M/R) | none obvious | ignored |
| qb_location (text) | 0.998 | pre-snap QB position: U under center, S shotgun, P pistol. Data also holds a few stray codes (" S", "0", 38 dropbacks) with no definition: definition not found | pass-versus-run odds (shotgun passes 75.8%, under center 30.1%); yards per completion (U 8.21 yds/att vs S 6.84) | ignored |
| n_offense_backfield (int) | 0.994 | players in the backfield at the snap | run yards (not examined) | ignored |
| n_defense_box (int) | 1.000 | defenders in the box at the snap | run yards (8+ in box 3.53 yds/run vs 6 in box 4.60) | ignored |
| is_no_huddle (bool) | 1.000 | no huddle | pass-versus-run odds (70.4% pass vs 59.6%); clock/tempo (not examined) | ignored |
| is_motion (bool) | 1.000 | motion before or at the snap | pass-versus-run (55.0% pass with motion vs 64.6% without); penalty rate | ignored |
| is_play_action (bool) | 1.000 | play-action pass | completion odds, yards per completion, sack, scramble | ignored |
| is_screen_pass (bool) | 1.000 | screen pass | sack, scramble, interception, completion, yards per completion | ignored |
| is_rpo (bool) | 1.000 | run-pass option | completion, interception | ignored |
| is_trick_play (bool) | 1.000 | trick play | none (0.8% of rows) | ignored |
| is_qb_out_of_pocket (bool) | 1.000 | QB moved out of the pocket (charted after the snap) | scramble, completion: an outcome, not an input | ignored |
| is_interception_worthy (bool) | 1.000 | interception-worthy pass | interception draw (calibration only) | ignored |
| is_throw_away (bool) | 1.000 | QB threw it away | incomplete share | ignored |
| read_thrown (text) | 0.938 | dictionary: 0 first read, 1 second, 2 third+, CHK checkdown, DES designed, SD scramble drill; "0" only coded from 2023, NA in 2022. **The data conflict with this**: "1" is the commonest code in both years (9,303 in 2022), and "0" in 2023 has an 8.1% completion rate. definition not found for what the codes really are, so no conclusions | none | ignored |
| is_catchable_ball (bool) | 1.000 | catchable ball: generally on target, not defended away | completion draw (calibration) | ignored |
| is_contested_ball (bool) | 1.000 | receiver facing physical contact at the catch | yards per completion (not examined) | ignored |
| is_created_reception (bool) | 1.000 | reception only from an exceptional receiver play | completion (calibration) | ignored |
| is_drop (bool) | 1.000 | receiver drop | completion (calibration) | ignored |
| is_qb_sneak (bool) | 1.000 | QB sneak | short-yardage run yards (sneaks 1.61 yds/run vs 4.35 for other runs, n=591) | ignored |
| n_blitzers (int) | 1.000 | number of blitzers | sack, scramble, completion (defense side) | ignored |
| n_pass_rushers (int) | 1.000 | number of pass rushers (1.6% null overall) | same as blitzers | ignored |
| is_qb_fault_sack (bool) | 1.000 | sack that is the QB's fault | sack (not examined here) | ignored |

Not covered by any FTN column: penalties (FTN has no penalty field; the penalty-rate rows below only compare snaps by flag), kicking, fourth-down decisions, clock, timeouts, coverage type, player identities.

## 3. What the simulator's average pass is hiding (2022-23, dropbacks)

Terms: a **dropback** is any play where the QB drops to pass (pass attempts, sacks, scrambles). Completion rate = completions / attempts. Sack rate per dropback. Scramble rate per non-sack dropback. Interception rate per attempt. "Target" = attempt that was not a throw-away. All-pass average (same rows): completion 64.6%, 7.05 yards per attempt, sack 6.6%, scramble 5.1%, interception 2.3%, catchable 76.5% of targets, drop 3.9% of targets.

| Condition | Dropbacks | Comp% | Yds/att | Sack% | Scramble% | Int% | Catchable% | Drop% |
|---|---|---|---|---|---|---|---|---|
| Play action | 8,469 | 66.1 | 8.15 | 6.0 | 3.2 | 2.1 | 78.7 | 3.4 |
| No play action | 32,434 | 64.2 | 6.75 | 6.8 | 5.6 | 2.4 | 75.9 | 4.1 |
| Screen | 3,794 | 84.8 | 5.33 | 0.1 | 0.0 | 0.6 | 91.8 | 3.2 |
| Not a screen | 37,109 | 62.2 | 7.25 | 7.3 | 5.6 | 2.5 | 74.7 | 4.0 |
| RPO | 1,352 | 76.0 | 6.79 | 3.7 | 3.5 | 1.1 | 86.2 | 4.1 |
| Not an RPO | 39,551 | 64.2 | 7.06 | 6.7 | 5.1 | 2.4 | 76.2 | 3.9 |
| Motion | 15,367 | 66.1 | 7.02 | 5.8 | 4.9 | 2.3 | 77.9 | 3.9 |
| No motion | 25,536 | 63.6 | 7.07 | 7.1 | 5.2 | 2.4 | 75.7 | 4.0 |
| 0 blitzers | 30,442 | 65.6 | 7.02 | 6.0 | 5.5 | 2.4 | 77.5 | 3.9 |
| 1 blitzer | 7,963 | 62.6 | 7.20 | 8.0 | 4.2 | 2.1 | 74.9 | 4.1 |
| 2 blitzers | 2,152 | 58.1 | 6.87 | 10.0 | 2.5 | 2.1 | 70.6 | 3.6 |
| 3+ blitzers | 346 | 55.1 | 7.14 | 10.1 | 1.9 | 3.6 | 65.3 | 2.8 |
| No huddle | 4,576 | 65.2 | 6.85 | 6.2 | 5.1 | 2.5 | 76.4 | 3.6 |

Gaps from the all-pass average, in plain terms:
- **Screens** (9.3% of dropbacks) are the biggest hidden group: completion +20 points, yards per attempt -1.72, sack rate -6.5 points. Non-screen passes complete 62.2% and are sacked 7.3% of the time.
- **Play action** (20.7% of dropbacks): +1.1 yards per attempt, scramble -1.9 points, completion +1.5 points. Part of this is depth: within air-yard buckets the play-action edge is largest on deep throws (10-19 air yards: 11.56 vs 9.09 yards per attempt; 20+: 14.51 vs 11.20) and small or reversed on short ones (5-9: 6.50 vs 6.44, completion 61.5% vs 67.7%).
- **Blitz** (25.6% of dropbacks have at least one blitzer): sack rate climbs from 6.0% (none) to 10% (2+), completion falls from 65.6% to 58.1% (2) and 55.1% (3+, only 346 plays), catchable balls fall with it. Yards per attempt barely move (6.87 to 7.20), so blitzing trades completions for sacks without a clear yards effect. Six or more rushers: completion 56.2%, sack 9.7%.
- **RPO** is only 3.3% of dropbacks: completion 76.0% but yards per attempt 6.79.
- **Motion** and **no huddle** barely change pass outcomes (completion +1.5 and +0.6 points; yards per attempt within 0.2). Motion does shift sack rate (5.8% vs 7.1%), likely confounded with shotgun and offense quality.
- **Out of the pocket** (post-snap): completion 49.3% vs 66.7% and scramble rate 27.8% vs 0.6%, which is an outcome description, not something the simulator could condition on.

Air-yards buckets (attempts; all play-by-play air yards present for 36,254 of 36,256): depth drives almost everything. Completion falls from 78.5% (behind the line) to 35.8% (20+ yards); interceptions rise from 0.7% to 6.6%; catchable share from 83.0% to 48.1%; yards per attempt 4.35 to 12.01. Drop rate is flat across depth (3.0% to 4.3%). The simulator draws completion by yard line, not by throw depth, so depth is a hidden mixture variable too.

Runs and formation (pre-snap flags, 26,582 designed runs, mean 4.286 yards):

| Condition | Runs | Yds/run | Diff vs all runs |
|---|---|---|---|
| Box 5 or fewer | 1,888 | 4.80 | +0.51 |
| Box 6 | 10,475 | 4.60 | +0.32 |
| Box 7 | 9,403 | 4.22 | -0.07 |
| Box 8+ | 4,816 | 3.53 | -0.75 |
| Shotgun | 10,893 | 4.51 | +0.22 |
| Under center | 13,887 | 4.13 | -0.16 |
| QB sneak | 591 | 1.61 | -2.68 |
| Motion / no motion | 12,575 / 14,007 | 4.32 / 4.25 | +0.04 / -0.03 |
| RPO | 2,136 | 4.30 | +0.01 |

Accepted-penalty rows are 3.6% of snaps with motion vs 8.2% without motion; 6.2% with no huddle vs 6.4% without. This is not causal (penalty rows may be missing flags on pre-snap fouls), only a description, so it is not a basis for a penalty factor.

## 4. Do FTN team rates carry stable team information?

Method: per team-game ratio of sums; split-half = odd-numbered games vs even-numbered games within a season, correlated across the 32 teams; **Spearman-Brown** converts a half-season correlation into a full-season reliability (2r/(1+r)); year-to-year = 2022 vs 2023 full-season values across the 32 teams. A correlation under about 0.35 cannot be told from zero with 32 teams. The code was checked first on a planted case (true team spread 0.04: measured 0.65 vs theory 0.66; no spread: -0.01) and a hand case.

| Team rate | Split-half 2022 | Split-half 2023 | Full-season reliability | 2022 vs 2023 |
|---|---|---|---|---|
| FTN motion rate (per snap) | 0.87 | 0.90 | 0.94 | 0.68 |
| FTN no-huddle rate (per snap) | 0.89 | 0.83 | 0.93 | 0.55 |
| FTN blitz rate used by defense | 0.66 | 0.84 | 0.86 | 0.53 |
| FTN play-action rate (per dropback) | 0.60 | 0.63 | 0.76 | 0.58 |
| FTN catchable-ball rate (QB's team, per target) | 0.36 | 0.66 | 0.68 | 0.33 |
| FTN screen rate (per dropback) | 0.69 | 0.23 | 0.63 | 0.02 |
| FTN blitz rate faced by offense | 0.32 | 0.09 | 0.35 | 0.42 |
| FTN drop rate (receivers' team, per target) | 0.10 | -0.31 | -0.23 | 0.27 |
| FTN interception-worthy rate (per attempt) | -0.02 | 0.12 | 0.10 | 0.02 |
| *Simulator:* sack rate per dropback | 0.42 | 0.51 | 0.63 | 0.52 |
| *Simulator:* yards per completion | 0.36 | 0.56 | 0.63 | 0.16 |
| *Simulator:* yards per rush (runs + scrambles) | 0.29 | 0.50 | 0.57 | 0.38 |
| *Simulator:* completion rate (non-int attempts) | 0.11 | 0.37 | 0.38 | 0.45 |
| *Simulator:* interception rate per attempt | -0.14 | -0.02 | -0.17 | 0.03 |

(The simulator rows use the definitions in `teams.py`: completion over non-intercepted attempts, scrambles counted as runs for yards per rush. These are raw team rates, not the simulator's recency-weighted factors.)

Plain reading:
- **As stable as the simulator's best numbers or more:** motion, no-huddle, defensive blitz, play action (all four hold year to year at 0.53-0.68). They are team style. Whether they carry information the simulator lacks is **not shown**: they might just restate pass rate (already in proe) or team quality.
- **Possibly more reliable than the number it would help:** catchable-ball rate has full-season reliability 0.68 vs 0.38 for completion rate, and across the 64 team-seasons it correlates 0.65 with completion rate. But its year-to-year value is 0.33 (completion rate 0.45), so the evidence is mixed.
- **Less stable or inconsistent:** screen rate (0.69 and 0.23 within seasons, 0.02 across years); blitz rate faced by the offense (0.35 reliability) even though the same blitzes viewed from the defense side are stable (0.86). A plausible reading is that the offense sees a schedule of different defenses, so blitz faced mostly measures opponents; this is inference.
- **Pure noise (indistinguishable from zero):** drop rate (reliability -0.23) and interception-worthy rate (0.10, year to year 0.02), which behave like the simulator's own interception rate (-0.17, 0.03).
- Two seasons and 32 teams is thin. The difference between 0.55 and 0.68 should not be read as meaningful.

## 5. Could catchable / drop / interception-worthy flags calibrate completion and interception draws?

Described, not tested for betting. Non-sack, non-scramble attempts, 36,256.

What incompletions are (n = 11,995 non-intercepted incompletions, in priority order):

| Cause | Share of incompletions |
|---|---|
| Not catchable (and not a throw-away) | 61.2% |
| Catchable but not a drop (defended or other) | 15.8% |
| Throw-away | 11.9% |
| Drop | 11.2% |

Attempt classes the simulator could split its single completion draw into:

| Class | Share of attempts | Completion within class | Interception within class |
|---|---|---|---|
| Catchable, no drop | 69.8% | 92.2% | 0.37% |
| Not catchable | 22.5% | 1.1% | 8.9% |
| Drop | 3.8% | 0.1% | 2.3% |
| Throw-away | 3.9% | 0.1% | 0.1% |

- The completion rate is almost entirely "was the ball catchable": 99.6% of completions were flagged catchable; 87.5% of catchable balls complete (the rest are mostly drops) vs 0.9% of uncatchable ones. A drop costs about 3.8 points of completion rate (drops are 3.8% of attempts). Drops are flat across throw depth, so they look like a league constant, which fits the finding that team drop rate is noise.
- Interceptions: 7.5% of uncatchable throws are intercepted vs 0.5% of catchable ones. 88.6% of actual interceptions (n=848) are flagged interception-worthy and 44.7% of flagged throws (n=1,679) are intercepted. The flag mostly means "interception or near miss", as the other analyst found.
- Across team-seasons (n=64): team interception rate vs team interception-worthy rate 0.60 (partly the same events); team completion vs catchable rate 0.65; team completion vs drop rate -0.10.
- What this implies for the simulator: a two-stage draw (catchable? then catch?) would reproduce the league completion rate by construction and change nothing on average. It would only matter if team **catchable rate** (the first stage) were a better-measured team input than completion rate, which is the test in section 6, rank 3. The second stage (drop) would stay a league constant.

Share of the flags with usable data: catchable and drop flags are non-null on every attempt in these seasons.

## 6. Recommendation (ranked, at most five)

For all five, the test design would be: **fit season** 2022 (and 2023 as burn-in for recency weights, since FTN has no 2021 to build a prior-season value); **confirm season** one the lead declares in advance that has not been used for this question (2024 and 2025 were explored for other work in this repo, and 2026 is a test season for other rules, so which season to declare for this question, or whether to wait for 2026 weeks as a live test, is the lead's call; I have not looked at any of them); **pass rule** fixed before the data are read: the candidate factor must lower out-of-sample log loss of the relevant per-play outcome versus the current simulator factor, with a game-level bootstrap interval excluding zero, Bonferroni-adjusted for the number of rules carried forward (at most 5 here), and the simulator's team-total and score-spread calibration must not get worse. Rates are measured only from earlier games, as in `teams.py`.

| Rank | FTN input | Exact table or factor it would change | Data needed | What the test would measure | Evidence so far |
|---|---|---|---|---|---|
| 1 | Defense's blitz rate (share of dropbacks faced with at least one blitzer) | Defense numbers for sack and completion (`teams.py` defense side), perhaps scramble | n_blitzers by defensive team, game by game; sack, completion outcomes | does past blitz rate predict next-game defense sack and completion beyond the existing defense sack and comp numbers | stable (0.86 reliability, 0.53 across years); blitzed plays have 8-10% sacks and 58-63% completions vs 6.0% and 65.6% with none; not shown that it adds to the sack number the simulator already has; blitzing is also chosen by game state |
| 2 | Offense play-action rate | Offense yards-per-completion number (and scramble) | is_play_action by offensive team | does PA rate improve prediction of next-game yards per completion over past yards per completion (the least year-stable simulator number, 0.16) | stable (0.76 reliability, 0.58); PA plays gain +1.1 yards per attempt, mostly deep; depth mix is a confound |
| 3 | Team catchable-ball rate | Offense completion number (blend of catchable rate and completion rate) | is_catchable_ball per target by QB's team | does a blend lower log loss of the completion draw vs completion rate alone | reliability 0.68 vs 0.38, but year to year 0.33 vs 0.45; mixed |
| 4 | Screen vs non-screen pass type | New split of the pass outcome: sack, scramble, interception, completion odds and the yards-per-completion pool, by screen share (9.3% of dropbacks, league-wide) | is_screen_pass on all dropbacks; yard pools split by screen | whether the split improves the simulator's distribution (log loss of completion yards, sack counts per game) with the league screen share held fixed; it should not move the average | screens differ enormously from other passes (84.8% completion, 5.3 yards per attempt, 0.1% sacks); but team screen rate does not carry over between years, so this is a league-wide shape fix only |
| 5 | Box count (and shotgun vs under center) | Run yards pools (`ypr`), by box bucket | n_defense_box on runs; a model of box counts, which the simulator lacks | would need a formation sub-model first; test only after it exists | 8+ defenders: 3.53 vs 4.60 for 6 defenders; team-level stability not computed here; set aside until there is a formation model |

**Not worth pursuing from FTN:** team drop rate and interception-worthy rate (noise, section 4); team screen rate; RPO and trick-play flags (rare: 3.3% and 0.8%); motion and no-huddle for outcome calibration (stable but tiny outcome differences; could only feed the pass-rate model, where proe already exists, and that overlap was not tested); `read_thrown` (data contradicts its dictionary); and all post-snap flags as play-level conditioning.

**What FTN cannot do here:**
- No coverage type, pressure flag, route or target identity, or receiver and QB names beyond what pbp has, so no player-level scheme, and nothing for the simulator's no-player design.
- No penalty, kicking, fourth-down, clock, timeout or two-point information, which are most of the simulator's other tables.
- Charted after the snap means usable for team-level calibration only, never as play-level inputs.
- **Limits from 2022+ only:** the simulator's constants (h=8, k=8, r=0.7) were fit on 2016-21, so none of them can be refit with FTN without a different window; 2022 has no prior-season FTN value, so the first season a prior-season-style team number can be built is 2023; only two seasons were allowed here, so stability numbers rest on 64 team-seasons; 2022 has no coded primary reads. FTN is also hand charting, whose consistency between charters and seasons is unknown to me.
- Blitz and play-action splits are descriptive differences between kinds of plays. They are confounded by game state, depth and team quality; no causal claim is made.

## What I computed vs what is from a dictionary vs what is my inference

| Kind | Items |
|---|---|
| **Computed this session** (in `scripts/ftn_sim_scan.py`) | join rates; non-null shares; every table of rates and counts in sections 3, 4, 5; the 0.35 threshold; the self-tests; the correlations across team-seasons |
| **From the dictionary** (nflverse FTN charting data dictionary, read this session) | every column definition in section 1; the read_thrown code meanings (but see the conflict) |
| **My inference** (not computed) | which simulator table each column "could touch"; that offense blitz-faced is unstable because of schedule differences; that depth explains part of the play-action edge (the bucket table supports it but I did not model it); that blitz outcomes are confounded by game state; that the 2022-23 interception noise matches the other analyst's finding; the ranking and the test designs; "definition not found" was written for stray qb_location codes and the real meaning of read_thrown codes |

Files: `/home/user/Sports-model/scripts/ftn_sim_scan.py`, `/mnt/project-files/research/ftn_for_simulator_2026-12-10.md`. Nothing was committed or scheduled; no existing file was edited.

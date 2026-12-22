# Teammate absence and the prop price: pre-registration (2026-12-10)

Requested by Will (2026-12-10, "go with your recommendation", after a third-party list of 2026 role changes). Written and committed
**before any 2024-2025 prop line, injury report or player stat is read for this question**. Nothing here changes any live record,
tracker or engine. No pick list; this is an analysis test (CLAUDE.md).

## What is already known (so this does not repeat it)
`docs/injury_redist_report.md` (train 2019-21, confirm 2022-23, PR #7) tested whether handing a listed-out teammate's usage to the
players left makes the *projection* more accurate. It failed: for receiving markets training chose alpha = 0 (the projection already runs
slightly high for players whose teammate is out); rushing carries leaned positive on 137 rows with an interval spanning 0.
A separate check on 2022-23 (PR #35 in the earlier, now blocked, repository; per project notes, not re-read here) reported no systematic backup shortfall and no gain from a next-man-up rule. **The accuracy question is closed and is not re-run.**
The third-party examples (Smith, Corum, Wallace, Tate, Charbonnet and others) were a hand-picked list of spikes; the 2026 weeks 1-12 spot
check reproduced two of nine numbers. They are hypotheses, not evidence.

## The new question (one question, price only)
**When a pool teammate is listed Out or Doubtful on the final pre-game report, is the DraftKings over price too low for the players left?**
That is: do overs on affected players hit more often than the de-vigged DraftKings probability says? If the book already prices the
absence, the answer is no, whatever the usage change was.

## Definitions (fixed now)
- **Affected prop:** a DraftKings (NJ) two-sided player prop in market m, on a player of the pool for m (receiving markets `rec`, `rec_yds`,
  `rush_rec_yds`: RB, WR, TE; rushing markets `rush_att`, `rush_yds`: RB), whose team has at least one *recent* pool teammate listed Out or
  Doubtful for that game (same recent-player and status definitions as `src/nflbet/props/injury_redist.py`, window 4 weeks, nflverse injury
  report `report_status`). The listed teammate's share of the pool's recent usage must be **at least 10%** (q >= 0.10; q as defined there), so a
  third-string tight end out does not count. Both thresholds are fixed here and not tuned.
- **Unaffected prop:** the same markets and pools with q = 0.
- **Over residual:** (1 if the over won, 0 if the under won) minus the DK de-vigged P(over). Pushes dropped. Junk-quote screen as in
  CLAUDE.md (P(over) 0.35-0.65, hold < 10%), same `props.confirm.screened`.
- **Bet:** one unit on the over at the DraftKings over price, every affected prop. Profit per unit from the posted price.
- **Baseline** for the model comparison is the book itself (de-vigged price), and for the usage rule the proportional-share rule
  (`injury_redist` alpha = 1). The usage-rule accuracy question is not re-tested; the proportional rule is reported only as a descriptive
  comparison of the sign of the predicted shift.

## Step 0: count before any outcome (descriptive, no results read)
Using only the injury reports and the lines files (which props exist, their markets and seasons, never the results), report for 2022-2023 and
2024-2025: number of affected and unaffected props by market and week, and the share of affected props whose line file has a timestamp (known
trap: Action Network lines have none). **Run condition:** a market is tested only if the pooled 2024-25 confirm sample has **at least 400
affected props**; with 400 props a hit rate has a standard error of about 2.5 points, so the smallest real shortfall in the price it can detect is
about 5 points. Below 400 the market is reported "underpowered, not tested", which is a valid result. If 2022-23 prop lines are not
available in the repo, say so and use 2024 as exploration and 2025 as the confirm season instead (rule below).

## Seasons and roles
- **Explore (descriptive only, no rule is tuned): 2022-2023** (lines loader of PR #9). Report the same table as the confirm, nothing is chosen from it.
- **Confirm once: 2024-2025** (Action Network files). Disclosure: these seasons were used for other props questions (R1-R3, mix, engine tuning in
  places); none of them examined prices against teammate absences. No new hypothesis may be added from either sample.
- The 2026 weeks 14-18 live sample is not used for this test (no timestamps in the earlier files; a live timestamped follow-up would need its
  own pre-registration).

## Test (family: the markets that pass the run condition; Holm across them, two-sided alpha 0.05, one-sided direction fixed to the over)
Primary: for each market, the **difference** in mean over residual, affected props minus unaffected props (so a book-wide lean toward or against overs cancels),
with a clustered (season-week) bootstrap interval, 4,000 resamples, seed 7. Also the profit per unit of betting every affected over, same interval.
**A market passes only if** (a) the Holm-adjusted lower limit of the affected-minus-unaffected over residual is above 0, **and** (b) the affected set has at least 30
bets in at least 5 distinct weeks and the profit interval lower limit is above 0 (the repo's standing bet-pass rule). Report hit rate with a
Wilson interval and the break-even hit rate from the average price (52.4% at -110 each side); a hit-rate figure alone is never a pass.
Descriptive, not tested: the affected-only mean residual; residual by q bucket (0.10-0.25, 0.25+) and by position; opportunity
versus production (targets or carries versus yards per target or per carry) for the players left; whether the bigger role lasted the next
game after the teammate returned.

## Timing limit, stated up front
Action Network lines carry no timestamp, so a positive result cannot tell whether DraftKings had already moved after the final report. A pass would
mean only "affected overs beat the posted price in this file". It would **not** be a bet signal. Any live use needs a separate timestamped,
pre-registered test (ParlayAPI snapshots with times, compared with the report time).

## Known answers first (`tests/test_teammate_absence.py`, before any real read)
- Hand case: three props, known over results and de-vigged prices; the residual, bootstrap input and profit match hand values.
- Planted signal: synthetic props where affected overs hit 7 points above the de-vigged price; the test passes at the run-condition sample size.
  Noise: no planted shift; the test does not pass in at least 95% of 1,000 plants.
- Point in time: an injury listing dated after kickoff is never used; Out/Doubtful only, "Questionable" never counts.
- Pushes and screened quotes are dropped before any rate is computed.

## Use and independent check
A pass changes nothing live. It would justify only the timestamped follow-up above. "Nothing passes" and "underpowered" are valid results and are
reported as such. Before any result is used, an independent session reruns the test from the raw injury and line files without this session's code.

## Amendment 1 (2026-12-10, before Will's approval and before any data is read)
Made after Will asked whether an expert sports analyst would change anything. Five changes:
1. **Primary statistic** is the affected-minus-unaffected over residual, not the affected residual alone, because a book-wide lean toward or against overs would otherwise count as an absence effect (text above changed).
2. **Quarterback exclusion:** team-games are dropped from both groups when a QB who took at least half of the team's dropbacks in its previous 4 games is listed Out or Doubtful, since a QB change moves every receiving line at once and is a different question.
3. **Effective sample:** props on one team in one game move together, so the 400-prop run condition is checked as **at least 150 distinct team-games** as well, and the minimum detectable gap is reported from the clustered bootstrap, not the simple binomial figure.
4. **Report completeness check in step 0:** nflverse injury reports have lagged before (CLAUDE.md). For each season, report the share of team-weeks with any Out/Doubtful row; a season with an obviously thin report is flagged and not pooled.
5. **Next-man-up split (descriptive):** among affected props, residual for the player with the largest recent usage among those left versus the other pool players, since volume should go mostly to the next man.
Nothing else changes.

## Amendment 2 (2026-12-10, before Will's approval and before any data is read)
Made after Will asked how a team of sportsbook analysts would change the design. Two additions, both descriptive and neither changes the pass rule:
1. **Game-line control:** report the affected-minus-unaffected over residual again after adjusting for the game's closing spread and total (and wind where the file has it), because books price a player prop off the game line; if the spread or total already moved with the absence, the prop has too.
2. **Sharper-book benchmark:** where Pinnacle prop prices exist for the same prop (2024-25 archive files noted in project memory, their licence limits use to checking, not to the test), report the over residual against Pinnacle's de-vigged price as well as DraftKings'.
Not added: closing-line value as the primary measure. A book's analysts would prefer it (it converges much faster than win and loss), but it needs timestamped prices, which the Action Network files lack. A timestamped, record-only collection for 2027 is a separate decision for Will and would need its own pre-registration.

## Amendment 3 (2026-12-10, before Will's approval and before any outcome is read): data actually in the repo
Will asked whether all of this can be done. Checked file names, columns and row counts only (no outcomes). Corrections:
1. **No 2022-2023 prop prices exist in this repository** (`data/props` holds Action Network files for 2024 and 2025 only; `docs/engine/vacated_role_results.md` says the same). The fallback in Step 0 therefore applies: **2024 is the descriptive exploration season, 2025 is the single confirm season.** 2025 alone must meet the run condition (400 affected props and 150 team-games).
2. **The Pinnacle benchmark in Amendment 2 is withdrawn.** The only Pinnacle files here are PinnRadar snapshots from 2026-11-19 on; the 2023-25 Pinnacle archive named in project notes is an outside, unlicensed repository and is not in this repo.
3. Available and used: nflverse injury reports 2022-2025 (rows with Out or Doubtful by season: 1,234; 1,138; 1,310; 1,502 before matching to players), game spreads and totals (`data/odds`), Action Network `start_time` (game start, not a line timestamp).
4. **Prior evidence on power:** the earlier vacated-role study (`docs/engine/vacated_role_study.md`, 2022-23, accuracy only, no prices) found only 18 and 28 clean lead-back events and 13 and 11 lead-target events per season under a strict definition (50% share, first game out). This test's definition is broader, so it will have more events, but the Step 0 count may still show 2025 is underpowered; that would be reported, not worked around.

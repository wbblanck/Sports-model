# Two data checks: results (2026-12-28)

Rules: `docs/data_checks_preregistration.md`, committed before any input was compared with a result. These check our data.
Nothing here is a betting hypothesis, and no model, frozen test or record was changed.

## Words used

- **Flag:** an input lined up with what the closing line missed by at least four standard errors (|t| >= 4).
- **Uses later information:** the input reads something that was not known before kickoff.
- **Built from earlier information only:** changing the results of that week and later did not move it. The flag is then
  not a leak and is not followed up.
- **Our reading:** our code counts a play differently from the league's own totals.
- **Records differ:** nflverse's totals agree with our count and ESPN's box score does not. nflverse's totals come from
  the same league feed as its plays, so this does not say which source is right.

## Check 1: does any input know the result?

383 game inputs (766 tests, spreads and totals) and 673 prop inputs (13,532 tests, 15 prop markets) were tested.
27 flags: 2 game, 25 prop.

| Flag | Where | t | Verdict |
|---|---|---|---|
| `wx_wind`, two versions of the Market Hawk game table | game totals, r = -0.07 and -0.08 | -5.1, -5.5 | uses later information |
| Engine B-1.1 `active_share` (passing attempts) | pass_att (both measures), pass_cmp, pass_yds, pass_rush_yds | -4.1 to -5.3 | uses later information |
| 12 Engine A passing-history inputs, 4 player-simulator inputs, 2 long-completion history inputs | rush_rec_yds, rec_yds (over chance) | 4.0 to 15.3 | built from earlier information only |
| `log_attempts_pg_std_missing` (B-1.1) | rush_att, actual minus line | 4.1 | built from earlier information only |
| Market Hawk `own_pa_std` | pass_att, actual minus line | -4.1 | built from earlier information only |

Holm-adjusted p is under 0.05 for: both wind flags; `active_share` on pass_att and pass_cmp (actual minus line); and,
on rush_rec_yds, `p_attempts_std`, `p_attempts_w5`, `p_attempts_w8`, `p_completions_std`, `p_passing_yards_std` and the
player simulator's `att_share` and `p_attempts`. The other flags are above 0.05 after correction.

**Wind.** Training and backtests read the wind recorded at the game; a live week reads a forecast. Market Hawk's
`features/weather.py` says so, and says test rows using recorded weather are optimistic. The correlation by itself
cannot separate that from the closing total really missing wind.

**`active_share`.** It is built from who played. Changing whether one quarterback is recorded as playing moves 158 of 335
values. Engine B-1.2 (2026-12) replaced it with a share over listed players, and B-1.2's version is not flagged. B-1.1 is
still the version in Test M and the agreement tracker's B flag.

**What the history flags rest on** (looked at after the results, not part of the rules):
- All 25 prop flags remain when each season's average is removed first.
- The largest ones on rush_rec_yds come from one row, a line on a player listed as a quarterback. Without it the
  attempts and attempt-share flags fall to |t| 1.1 to 2.1; three completion and passing-yard inputs stay at 3.2 to 3.5.
- The rec_yds ones stay at |t| 4.2 to 4.6 without quarterback rows, with r about 0.04.

**Rebuild.** The rebuilt Engine A feature table matches the saved one (22,560 rows, 0 differ). Scrambling later results at
three cut dates moved 0 earlier rows for the engine features, the history inputs, the player simulator and Market Hawk's
points-against input, while later rows did move.

### Can the check find a leak?

- **Planted leaks** (a last-5 average that includes the current game) were flagged for the spread (t = 26.9) and for
  every prop market that could be tested (t = 6.7 to 34.5). No leak was planted for game totals.
- **Known case:** B-1.1's `active_share` was flagged for passing attempts but not for carries or targets (largest |t| 1.7
  and 1.2), and `log_expected`, also built from who played, was not flagged (largest |t| 3.96). So **no flag does not mean
  no leak**.
- **Smallest correlation flaggable 80% of the time** (middle input of each set): game 0.074 to 0.075; props 0.036 (touchdowns)
  to 0.13 (interceptions).

### Not tested

- 52 inputs never varied enough to test: constants (`dproe` is set to 0 in the simulator's team factors), missing-value
  and position flags, and game counts that are the same on nearly every row.
- Longest completion, longest reception and longest rush props have 4, 23 and 8 rows.
- Market Hawk's 2025 season (its locked holdout) was left out of the two Market Hawk game tables (Amendment 1).
- Market Hawk research's 2026 day-ahead forecast weather is not committed, so it could not be rebuilt.
- The research features' quarterback ratings were rebuilt with their frozen settings; the original file is not saved.

### Changed after the first look

The first run treated every alternate line as its own prop (138 flags, mostly season-mix effects). The rules say "the
consensus line", so each prop now uses one line: the one most venues priced, then the fair chance closest to 0.5.

## Check 2: does the simulator read play-by-play the way box scores do?

5,438 regular-season games, 10,876 team-games, 2006 to 2026 week 16. Pass = 99.5% of team-games exactly equal and season
totals within 0.1%.

| Stat | Team-games equal | Result | Cause of the differences (team-games) |
|---|---|---|---|
| completions | 99.52% | pass | records differ 33; our reading 19 |
| interceptions | 99.95% | pass | records differ 5 |
| field goals made / tried | 100% / 99.98% | pass | records differ 2 |
| extra points made / tried | 100% / 99.82% | pass | ESPN does not count a botched snap as a try 19 |
| points | 99.89% | pass | this check's own rule gave a safety to the wrong side 12 |
| pass attempts | 99.32% | fail | records differ 44; our reading 29; unknown 1 |
| passing yards | 99.14% | fail | records differ 61; our reading 32 |
| sacks | 99.35% | fail | records differ 71 |
| rush attempts | 98.88% | fail | records differ 102; our reading 20 |
| rushing yards | 98.96% | fail | records differ 95; our reading 18 |
| punts | 98.21% | fail | ESPN does not count a blocked punt as a punt 191; unknown 2 |
| fumbles lost | 91.80% | fail | our reading 884; records differ 7; unknown 1 |

ESPN has no kicking table for 130 team-games and no punting table for 111; those are not counted as equal or unequal.

**Our reading rules, by cause** (54 team-games, leaving fumbles and points aside):
1. A play that counted, with a penalty added after it, is labelled `no_play` in nflverse, and the simulator drops it.
2. A pass labelled as a scramble is counted as a run.
3. Lateral yards are left out.
4. A pass from a punt or field goal play is left out.
One rushing-yards difference (2006_13_IND_TEN) has no rule pinned down.

**Fumbles lost.** The simulator's rates read fumbles on runs and passes only, so returns and kicks are missing
(862 team-games), and a play with two fumbles counts one loss (22).

**Unknown:** 2009_04_SD_PIT fumbles, 2011_13_DET_NO punts (nflverse lists one punt twice), 2011_14_OAK_GB pass attempts,
2022_03_BUF_MIA punts.

**Also found.** nflverse's schedule carries another game's ESPN id for 2006_11_OAK_KC and 2010_10_HOU_JAX. The check uses
the right ids.

**Fixed in this check's code after the first run:** extra points wiped out by a penalty were counted as tries. The
simulator already ignores them.

## Rerun

`scripts/data_checks_mh_inputs.py`, `data_checks_game_inputs.py`, `data_checks_prop_inputs.py`, `data_checks_leak.py`,
`data_checks_rebuild.py` and `data_checks_mh_qb_table.py` and `data_checks_boxscore.py`; the statistics are in `src/nflbet/audit/datachecks.py`
(`tests/test_data_checks.py`). Each script's docstring lists the files it needs.

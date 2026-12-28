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

863 game inputs (1,726 tests, spreads and totals) and 1,100 prop inputs (21,443 tests, 12 prop markets) were tested.
64 flags: 2 game, 62 prop.

| Flags | Inputs | Where | t | Verdict |
|---|---|---|---|---|
| 2 | `wx_wind` in two versions of the Market Hawk game table | game totals, r = -0.07 and -0.08 | -5.1, -5.5 | uses later information |
| 5 | Engine B-1.1 `active_share` (passing attempts) | pass_att (both measures), pass_cmp, pass_yds, pass_rush_yds | -4.1 to -5.3 | uses later information |
| 40 | passing-history inputs (engine features, player simulator, projection, `tft_v1` games) | rush_rec_yds, over chance | 4.0 to 15.3 | built from earlier information only |
| 10 | past passing and long-completion inputs | rec_yds, over chance, r = 0.02 to 0.04 | 4.2 to 4.6 | built from earlier information only |
| 3 | one quarterback rushing number from two games back, under three names | pass_int, over chance | -4.1 to -4.2 | built from earlier information only |
| 4 | `log_attempts_pg_std_missing` (B-1.1); Market Hawk `own_pa_std`; `tft_v1` pass-plus-rush yards 14 games back and passing touchdowns 15 games back | rush_att, pass_att, pass_td, rush_yds | 4.1 to 4.8 either way | built from earlier information only |

**All 40 rush_rec_yds flags come from one row**, a 6.5 line on a player listed as a quarterback (2025_17_NO_TEN). Without
it none reaches |t| 4. The clustered standard error cannot handle one row that extreme, so their t values and Holm p
values mean nothing.

Holm-adjusted p is under 0.05 for 30 flags: 25 of those rush_rec_yds ones, both wind flags, `active_share` on pass_att and
pass_cmp (actual minus line), and passing touchdowns 15 games back on rush_yds.

### Inputs that use later information

| Input | How it was checked | Flagged |
|---|---|---|
| Recorded wind in the Market Hawk game table | code: training reads the wind at the game, a live week reads a forecast | yes |
| `active_share` in Engine B-1.1 | changing who is recorded as playing moves 158 of 335 values | yes |
| `o_*` (opponent factor) in the player projection | scrambling later results moves earlier values | no |
| `team_factor` in the player projection | scrambling later results and lines moves earlier values | no |
| Recorded weather in the simulator and player tables | code: read at the game | no (largest: simulator wind on totals, t = -3.5) |
| The recorded starting quarterback's number | code: the starter is known after the game | no |
| `log_expected` in B-1.1 | documented as built from who played | no (largest 3.96) |

- **Wind.** Market Hawk's `features/weather.py` says test rows using recorded weather are optimistic. The flag by itself
  cannot separate that from the closing total really missing wind.
- **`active_share`.** Engine B-1.2 (2026-12) replaced it with a share over listed players, and B-1.2's version is not
  flagged. B-1.1 is still the version in Test M and the agreement tracker's B flag.
- **`o_*` and `team_factor`.** The first divides by a league average over every loaded game, the second by the whole
  season's average implied points. A live week has no later games, so this concerns backtests on past seasons. Its size on
  any past result was not measured. S1's live tracker and the edge audit's projection models use this code.

**Rebuild.** For the flagged history inputs, scrambling later results at three or four cut dates moved 0 earlier values:
the 17 engine passing-history columns, the long-completion history column, the player simulator, the projection's `u_*`,
the `tft_v1` games and Market Hawk's points-against input, while later values did move. The 17 rebuilt columns and the
history column match the saved table for 2023 to 2025 (0 rows differ). Not rebuilt: 2026 engine rows; Market Hawk's 2025 rows
(532 of the 1,532 behind `own_pa_std`); and `tft_v1` was rebuilt on a stand-in history, not through the player-week builder.

**Other looks** (after the results, not part of the rules): all 62 prop flags stay at |t| 4 or more when each season's
average is removed first.

### Can the check find a leak?

- **Planted leaks** (a last-5 average that includes the current game) were flagged for the spread (t = 26.9) and for
  every prop market that could be tested (t = 6.7 to 34.5). No leak was planted for game totals.
- **It misses real ones.** The last five rows of the table above read later information and were not flagged. So **no
  flag does not mean no leak**.
- **Smallest correlation flaggable 80% of the time** (middle input of each set): game 0.073 to 0.074; props 0.038
  (touchdowns) to 0.13 (interceptions).

### Not tested

- 52 inputs never varied enough to test: constants (`dproe` is set to 0 in the simulator's team factors), missing-value
  and position flags, and game counts that are the same on nearly every row.
- Longest completion, longest reception and longest rush props have 4, 23 and 8 rows.
- Market Hawk's 2025 season (its locked holdout) was left out of its game tables and team sequences (Amendment 1).
- Market Hawk research's 2026 day-ahead forecast weather is not committed, so it could not be rebuilt.
- The research features' quarterback ratings were rebuilt with their frozen settings; the original file is not saved.

### Where this departs from the rules

- The first run treated every alternate line as its own prop (138 flags, mostly season-mix effects). The rules say "the
  consensus line", so each prop now uses one line: the one most venues priced, then the fair chance closest to 0.5.
- The reviewer found missed inputs (Amendment 2). They added 37 flags and changed none of the first 27.
- The projection and player-simulator inputs were first blank for players who recorded nothing, because they are built
  from stat rows. A blank decided by the outcome skews the test, so those players now get a value from their earlier games.
  That removed one flag and added one.
- 2023 to 2025 prop quotes carry no time, so "last price before kickoff" can only be enforced for 2026.
- Touchdown prices drop the book-weeks found earlier to be another bet's prices (`edge_td_test.WRONG_PRICES`).
- The wind and recorded-weather verdicts come from reading the code; changing results would not move a weather reading.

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

ESPN gives no kicking total for 130 team-games and no punting total for 111; those are not counted as equal or unequal.
We count none in all but 1 (kicking: 2023_15_NYJ_MIA, MIA) and 6 (punts: 2008_07_MIN_CHI MIN, 2009_04_TB_WAS TB,
2021_11_PIT_LAC LAC, 2022_02_ATL_LA LA, 2023_15_NYJ_MIA both teams) of them.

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
`data_checks_extra_inputs.py`, `data_checks_rebuild.py`, `data_checks_mh_qb_table.py` and `data_checks_boxscore.py`; the statistics are in `src/nflbet/audit/datachecks.py`
(`tests/test_data_checks.py`). Each script's docstring lists the files it needs.

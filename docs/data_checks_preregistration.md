# Two data checks: rules written before the data is read (2026-12-28)

Will asked for both on 2026-12-28 ("Sure") after a review of kittyresearchlab/sports-research-skills (classes 201 and 202).
They check our data. Nothing found here becomes a betting hypothesis, and no frozen test, record or model changes.

Already looked at when this was written: column names, row counts and season ranges of the saved tables, one ESPN box
score (2024 week 1, BAL at KC) and the code. No input had been compared with any result or line.

## Check 1: does any input know the result?

**Question.** For each pre-game input, is it correlated with what the closing line missed?

**Residuals.**
- Spreads and totals: `result - spread_line` and `total - total_line` (nflverse schedules, played games).
- Props, two measures: (P) over indicator minus the fair chance of the over (median of each venue's de-vigged last
  price before kickoff at the consensus line; yes-only touchdown prices use the raw implied chance); (L) actual minus
  consensus line, not for `tds`, `pass_td`, `pass_int`. Players who did not play are void. Pushes are dropped.

**Inputs.** Every numeric pre-game column of each table below. Outcome columns are excluded.
- Game: G-A Market Hawk game table (2010-2026). G-B Market Hawk research features (matchup, availability, pace).
  G-C Sports-model rating and XGBoost inputs. G-D simulator team factors and game terms.
- Prop: P-A engine feature table. P-B Engine B's derived inputs, both versions of the share input. P-C Market Hawk game
  columns from the player's side. P-D player-simulator and game-simulator player inputs and team factors. P-E the
  players' own past values of the newer markets (`h_*`).
- A table or column that cannot be rebuilt is named in the report with the reason. It is not counted as passed.

**Seasons.** Game: every season 2010-2026 where the input exists. Prop: every season with saved prop lines (2023-2026).

**Statistic.** Pearson correlation r and the slope t-value with errors clustered by game (props) or season-week (games).
A test is run when it has 200+ rows and 20+ rows that differ from the input's most common value.

**Flag.** |t| >= 4 (the course's four-standard-error bar, clustered). Holm-adjusted p over each family (game, prop) is
reported beside it. Markets and measures are tested separately.

**Verdict for every flag.** Read the code that builds the input, then change the results of that week and every later
week and rebuild it.
- "uses later information": the input moves, or the code reads something not known before kickoff.
- "built from earlier information only": it does not move. The correlation is then not a leak. It is not followed up.
- "unknown": cannot be rebuilt.

**Power and positive controls.** Report the smallest |r| each family can flag with 80% power at its sample size. Report
whether the check flags (a) `active_share` and `log_expected`, documented as built from who played, and (b) planted leaks:
a last-5 average that includes the current game, for team margin and for each prop market's own stat. A check that misses
a planted leak says so, and "no flag" is never reported as "no leak".

## Check 2: does the simulator read play-by-play the way the official box scores do?

**Sample.** Every regular-season team-game with a final score, 2006-2026 (every season the simulator has read).

**Ours.** `nflbet.gamesim.teams.game_stats` on the play-by-play (saved snapshots; 2026 fetched fresh), plus the kneels and
spikes the simulator drops on purpose, counted from the same file. Kicks, punts, fumbles lost and points are read with the
same filters as `nflbet.gamesim.league.fit`.

**Official.** ESPN's box score for the game (`schedules.espn` id).

**Compared.** Completions, pass attempts, gross passing yards, sacks, interceptions, rush attempts, rush yards, field
goals made and tried, extra points made and tried, punts, fumbles lost, points.

**Rule.** A value agrees only if it is exactly equal. A stat passes if 99.5% of team-games agree and the season totals
differ by under 0.1%. Every other stat is investigated, and each cause found is named as: our reading rule (a bug), a
difference between the two sources' records, or unknown. A game ESPN cannot supply is listed, not passed. nflverse and
ESPN both start from the league's official feed, so agreement does not prove that feed is right.

## Code checks

The statistic and the box-score comparison are tested on hand cases first, with a planted signal found and noise not
flagged (`tests/test_data_checks.py`). A fresh reviewer checks the finished results.

## Amendment 1 (2026-12-28, before any input was compared with a result)

Market Hawk's 2025 season is its locked holdout (`config/holdout/nfl_games_2025_v1.json`). Its game tables (G-A, G-B)
are therefore checked against game results on every season except 2025. Adding 2025 needs Will's yes and a logged
holdout read. Prop tables keep 2025: Will allowed finished 2025 games as player-model inputs on 2026-12-22.

## Amendment 2 (2026-12-28, after the first results)

The reviewer found inputs the first run left out. They are added with the same statistic, flag bar and verdict rule, and
Holm is recomputed over each whole family. The first run's 27 flags are unchanged by it.
- **P-F** (prop): `nflbet.props.player_proj`'s `u_*`, `o_*` and `team_factor`; the last 16 games `tft_v1` reads; the game
  simulator's quarterback number.
- **G-E** (game): the last 16 games Market Hawk's research TFT reads for each team (2025 left out, as in Amendment 1).

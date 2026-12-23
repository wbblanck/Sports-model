# Test N: forecast accuracy of the new prop markets on 2024-2025 (pre-registration, 2026-12-22)

Will asked on 2026-12-22 for the newly added prop markets to be backtested. This file is committed before any
2024-2025 forecast or score of these tests is made. After that commit, any change is a dated amendment.

## Question
For each new market: is the engine's predicted distribution more accurate than a simple baseline built from the
player's own past games? Outcomes only. No price is read.

## Engines (nothing is refitted)
- **Engine A-1.0 with the event layer events-0.1**, all eight markets: anytime TD, passing TDs, interceptions thrown,
  longest reception, longest rush, longest completion, passing + rushing yards, rushing + receiving yards.
- **Engine B-1.1**, the two combined yardage markets, its joint runs of the two parts summed run by run.
- Parameters are the saved files the trackers use (`data/backtests/engine_A-1.0_params.pkl.gz`,
  `engine_A-1.0_events_params.pkl.gz`, `engine_B-1.1_params.pkl.gz`), fitted on 2018-2021, refused unless they hash as
  recorded. 4,000 runs per game, seeds fixed (Engine A as `scripts/engine_forecast.py`, whose seed in practice depends
  only on the season, so games of one season share a random stream; B as its Test S).
- The engines are given the game-day active list and data from earlier games, as in Test S. The trackers' live
  forecasts use a projected list instead, so this test does not measure that difference.

## Sample
2024 and 2025 regular seasons, weeks 1-18. A player-game counts when the player took an offensive snap, his position
takes the market (`config/markets.yaml`) and he was eligible from earlier games only (at least 2 of his last 3 games
on record at 15 pass attempts, 5 carries or 3 targets per game: `baselines.eligible`).

| Market | Engine A rows | Engine B-1.1 rows |
|---|---|---|
| anytime TD | QB, RB, WR, TE eligible on targets or carries | |
| passing TDs, interceptions, longest completion | QB eligible on pass attempts | |
| longest reception | RB, WR, TE eligible on targets | |
| longest rush | QB, RB, WR, TE eligible on carries | |
| passing + rushing yards | QB eligible on pass attempts | QB eligible on pass attempts and on carries |
| rushing + receiving yards | RB, WR, TE eligible on targets or carries | RB, WR, TE eligible on carries and on targets |

Outcomes: anytime TD is 1 or more rushing, receiving, special-teams or fumble-return touchdowns (the engines do not
model the last two). Longest reception, rush and completion are the longest single play by yards; a player with no
such play counts as 0 (how a book grades that case is not confirmed).

## Baselines
Seven candidates per test, each giving a whole predicted distribution; all constants fitted on 2018-2021:
B1 last season per game, B2 this season per game, B3 last 8 games, BS this and last season shrunk toward the
fit-season average with 4 games, B5 the fit-season average of the position and usage band (Poisson around these means
for touchdowns and interceptions, negative binomial otherwise); E3 the fit-season outcomes of players in the same
position and tenth of last-8 average; E5 the fit-season outcomes of the position and usage band.
For each test the candidate with the lowest mean score on 2022-2023 is frozen. Every candidate's score is listed in
`docs/engine/test_new_markets_baselines.md`, written and committed with this file
(`data/backtests/engine_test_new_baselines.json`; hashes in `engine_test_new_frozen.json`).

## Statistic and pass rule
- Score per player-game: log loss of "1 or more" for anytime TD; CRPS for the other markets (lower is better).
- Statistic: mean of (engine score minus baseline score); bootstrap that resamples whole weeks, 10,000 resamples,
  two-sided p-value.
- **Family: 10 tests** (8 for Engine A, 2 for Engine B-1.1), Holm step-down at 0.05.
- **PASS:** Holm rejects and the engine's score is lower. **WORSE:** Holm rejects and it is higher. **NOT SHOWN:**
  neither. "No market passes" is a valid result.
- Power: the smallest difference each test can detect, from 2022-2023, is in the baselines report.

Reported, not tested: each season separately, mean forecast against mean outcome, coverage of the central 50% / 80% /
90% intervals, anytime TD calibration, Brier score, 2 or more TDs and position split.

## Run rules
`scripts/engine_test_new.py --run-once` runs the test once. It refuses if a result exists, the working tree has
uncommitted changes, a frozen file does not hash as recorded, the event layer breaks its accounting checks or moves
Engine A's six original markets. A verdict is checked by a fresh reviewer before it is reported.

## What has already been seen (this limits what the test can claim)
- Engine A's event layer has never been scored on 2024-2025. It was built and scored on 2022-2023
  (`docs/engine/engine_a_events.md`), with weaker baselines than the ones here.
- The yards inside the two combined markets (passing, rushing, receiving) were scored on 2024-2025 in Test S for both
  engines. The combined-market results are therefore not fully new evidence.
- 2024 and 2025 have been explored in other work in this repo (CLAUDE.md). Before this file was written, the number of
  2024-2025 Action Network lines per new market was counted; no line was compared with a forecast or an outcome.
- The engines are not changed by any result here. The live paper fills (docs/engine/paper_rules_events.md) go on as
  frozen, and these markets stay `shadow: true`.

## Side look at 2024-2025 prices (added 2026-12-22, before any forecast or price was compared)
Will chose this on a decision card on 2026-12-22 ("Yes, as a side look"). It changes, for this look only, the engine
plan's rule that prices are tested only going forward. **It has no pass or fail** and changes no engine, tracker or
test. It runs after the accuracy test (`scripts/engine_test_new_prices.py --run-once`).
- Lines: DraftKings rows (book 68) in the 2024 and 2025 Action Network files (`props.core.load_lines`, which refuses
  partial-game duplicates), five markets: anytime TD, passing TDs, interceptions thrown, passing + rushing yards,
  rushing + receiving yards. There are no Action Network lines for longest reception, rush or completion. The files
  carry no timestamps, so how close each line is to kickoff is unknown.
- Players: every player with a line whom the engine forecasts, whose position takes the market and who played (not
  the usage filter above; this is what the trackers do). Engine B-1.1: rows where both parts are forecast. Names are
  matched as in Test M (full name, else last name and first initial, within the game). Unmatched lines are counted.
- Two-sided markets: Test M's screens (no-vig P(over) 0.35-0.65, hold under 10%, half-point lines). Reported: log
  loss of the engine's P(over) minus log loss of DraftKings' no-vig P(over), with a week-resampled 95% interval.
- All five markets: a paper side at DraftKings' price when the engine's probability minus the price's implied
  probability is at least 0.03 (the paper fills' bar, not tuned), 1 unit each, no exchange fee. Reported: sides, wins,
  profit, ROI with a week-resampled 95% interval, by market and season.
- Anytime TD has a yes price only, so the book's margin cannot be removed: only the yes side, with the engine's
  average probability, the price's average implied probability and the actual rate.
- Nothing seen here may be used to tune an engine or to add a rule, market or filter to a tracker.

## Addition 2026-12-22 (Test N2): the other models that can forecast the two combined markets as they are
Will, after seeing Test N: "You should have back tested all the models". Test N covered Engine A-1.0 and B-1.1 only; that
limit was Claude's, not Will's. **2024-2025 outcomes for these markets have already been looked at once (Test N, its side
look and the splits after it), so this is a second look at the seasons**, though none of the models below was changed by
it. Test N's verdicts stand as registered. Written before any of these forecasts is scored.

Models and seasons (a model is tested only on seasons its settings were not chosen on):
| Name | Code | Seasons | Why those seasons |
|---|---|---|---|
| Engine B-1.0 | saved parameters, joint runs of the parts summed | 2024-2025 | settings from 2022-2023 |
| Engine B-1.2 | saved parameters, summed; its own rows (listed players, week 2 on) | 2024-2025 | settings from 2022-2023 |
| Prop simulator | `nflbet.props.sim.Simulator`, fit on 2024, no opponent weight | 2025 | designed to fit on 2024 |
| Game simulator, team-volume version (inside the props mix) | `nflbet.gamesim.props`, sizes 8 / 2 / 2 | 2025 | sizes chosen on 2024 |
| Game simulator, player-by-player version | `nflbet.gamesim.players`, c = 10, 10,000 runs | 2025 | c chosen on 2024 |

Known limits, to be read with any result:
- The three simulators build their rows from players who have a stat line in the game being forecast, as their own
  recorded tests did. So they know who recorded a stat that day, which the engines and the baseline do not. The
  player-by-player version also splits team targets and carries over those players and picks the passer from them. This
  can flatter all three, the player-by-player one most. A player who took a snap with no stat line gets no simulator row.
- Seen in the dry run, before any outcome was scored: the player-by-player version forecasts 139 of 154 and 317 of 336
  rows. It skips a whole game when it cannot build a roster for one of its teams, and it gives no passing line to a
  quarterback it does not pick as the passer.
- Not every choice was made blind to 2025 or 2024-2025: B-1.2's week-2-on rule was adopted after its 2024-2025 test
  (week 1 of 2025 broke pass attempts), and the negative binomial and player-by-player simulators were designed after
  the earlier simulator's 2025 results had been seen.

- Markets: passing + rushing yards, rushing + receiving yards. Each model's two parts are added run by run.
- Rows: Test N's Engine B rows (both parts eligible from earlier games, player took a snap), in the model's seasons and
  where the model makes a forecast. Rows it cannot forecast are counted and reported.
- Baseline: the same frozen Test N baseline for those rows (B3 for passing + rushing, E3 for rushing + receiving, with
  the constants in `engine_test_new_baselines.json`). Statistic and p-value as in Test N (CRPS).
- **Family: these 10 tests**, Holm at 0.05, same PASS / WORSE / NOT SHOWN rule. Also reported: whether any verdict changes
  if Holm is taken over all 20 tests of Test N and N2.
- Reported, not tested: every model side by side, with the baseline, on the 2025 rows that all of them forecast.
- Checked before the run on the six original markets (already scored in Test S): B-1.0's saved parameters reproduce its
  recorded 2024-2025 rows and scores exactly. B-1.2's reproduce them when week 1 is included, as it was when Test S ran
  (passing exactly, rushing and receiving within 0.002 CRPS). For that check `scripts/engine_b12_features.py` had to be
  repaired (an import sat above `from __future__`, so it would not start).
- B-1.2 is forecast on its rebuilt feature table with its current rows (week 2 on).
- Run once: `scripts/engine_test_new2.py --run-once`. `--dry-run` runs the same code with every outcome set to zero,
  writes to a scratch folder and prints row counts.
- Not in this addition (they cannot forecast these markets without new work): T-props-1, T-props-2, TabICLv2, CatBoost,
  the P1 projection (a single number, no range), the props mix, and every model for touchdowns, interceptions and longest
  plays other than Engine A-1.0.

# Ten real 2025 games against the simulator (2026-12-09)

Asked by Will: ten real games next to what the simulator produced. **Descriptive only; 2025 is in the simulator's fit sample, so this is not a test.** Script `scripts/gamesim_examples.py`, numbers `data/backtests/gamesim_examples.json`.

How: ten games drawn at random (seed 20261209) from the 272 regular-season games of 2025, not hand-picked. Each was simulated 20,000 times with its two actual teams (pre-game team strengths from 2024-25 play), home field, and the current engine setup (step C). Scores below are shown away-home, as in a box score.

| Week | Game (away at home) | Real score | Simulator average | Simulator 80% range, away / home | Real total vs sim average total | Sim says home wins | One simulated game (away-home) |
|---|---|---|---|---|---|---|---|
| 1 | DAL at PHI | 20-24 | 17.7-24.3 | 7-28 / 13-37 | 44 vs 42.0 | 70% | 24-22 |
| 3 | ATL at CAR | 0-30 | 23.0-20.5 | 12-34 / 10-32 | 30 vs 43.4 | 42% | 17-27 |
| 4 | CIN at DEN | 3-28 | 17.9-24.0 | 7-30 / 13-36 | 31 vs 41.9 | 69% | 36-23 |
| 5 | LV at IND | 6-40 | 19.5-25.5 | 9-31 / 14-38 | 46 vs 45.0 | 69% | 13-7 |
| 7 | ATL at SF | 10-20 | 23.8-21.6 | 13-36 / 10-33 | 30 vs 45.4 | 43% | 23-15 |
| 7 | GB at ARI | 27-23 | 22.3-19.8 | 12-34 / 9-31 | 50 vs 42.1 | 42% | 31-30 |
| 14 | DEN at LV | 24-17 | 22.7-16.6 | 12-34 / 6-27 | 41 vs 39.3 | 30% | 21-22 |
| 14 | HOU at KC | 20-10 | 21.4-21.3 | 10-33 / 10-33 | 30 vs 42.7 | 50% | 13-6 |
| 15 | LV at PHI | 0-31 | 15.7-24.6 | 6-27 / 13-37 | 31 vs 40.3 | 78% | 24-41 |
| 16 | LA at SEA | 37-38 (OT) | 21.6-24.1 | 10-34 / 13-36 | 75 vs 45.7 | 59% | 27-20 |

Ten-game averages: real total 40.8, simulator 42.8. Real total inside the simulator's 80% range in 9 of 10 games.

## How to read it
- A real game is one draw; the simulator gives a spread, so the average column is the middle of its guess and the range says how wild it thinks one game can be. A real score far from the average is normal. Only a pattern across many games says anything.
- Across all 272 games of 2025: real average total 46.0 points, simulator 43.5 (the known scoring shortfall, about 1.2 points per team). Correlation between the simulator's average margin and the real margin 0.38, between totals 0.24; the simulator's favorite won 61% of the time (ties left out). Descriptive.
- The simulator's one sample game is just a single draw to show what one run looks like; most draws look nothing like the real score, which is expected.
- Setup note: the first two runs of this script were wrong (the clock multiplier was applied twice, then team factors were centered; the latter made no difference). Fixed before anything was reported.

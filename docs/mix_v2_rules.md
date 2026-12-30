# Props mix v2: rules (2026-12-24)

Will asked for a second Props mix that runs on the simulator's next version (2026-12-24: "Yes I want a v2"). It is a record
beside the first one, which stays frozen (docs/mix_live_rules.md). **Unvalidated. Tracker records, not recommendations.**

This file was committed before the check below was run and before any v2 pick existed.

## What changes
Only the source of each team's pass attempts and carries in the player layer:

- **v1:** the older simulator with the quarterback and injury layer.
- **v2:** the next version (docs/gamesim_next_version.md).

Lines, screens, the seven markets, the negative binomial player layer and its sizes, 10,000 simulations per game, the 55% rule
and grading are the same. The blend weights are fitted again the same way (2024 DraftKings props, one set of three weights per
market group), because the volumes changed. They are saved in `data/backtests/mix_v2_coefs.json` and not fitted again before
the judgment.

## Check before any v2 pick (descriptive: every season here had been used before)
- **A. Team volumes, 2022-2025, weeks 2-18, 1,000 simulations per game.** Each version's pass attempts and carries per team
  and game against nflverse player-stat totals: average miss, the spread-aware score CRPS, and the average over or under.
- **B. The blend.** Fit each version's weights on 2024 and score both on the same 2025 DraftKings props: log loss, v2 minus
  v1, resampling whole weeks.
- **Both lean toward v2:** the next version's league tables and rules are fitted on 2025 (and 2026 weeks 1-12), and its
  play-action coefficient on 2022-2023.
- **Use:** Will asked for v2, so it starts whatever A shows. If B says v2 is more likely worse than v1 (chance better below
  50%), he is told before anything is recorded.

## Recording
- Runs in the same step as v1, after it, from the first run after this reaches `main`. A v2 failure does not change v1.
- Each prop is saved with both versions' probability. A pick is a side v2 gives 55% or more, at DraftKings' price.
- The official record for a game is the last run before kickoff.
- Each run also saves both simulators' margin and total for each game not yet started (`mix_v2_games_2026.csv`). Grading puts the
  final score and nflverse's closing spread and total beside the last one (`mix_v2_results_2026.csv`). Shown on the dashboard's
  Simulator page; no line is shown beside an unplayed game and no side is picked.
- A game FTN has not charted yet is left out of the play-action rates.
- **Inputs:** play-by-play 2015 on; schedules; injury reports; snap counts; players; FTN charting 2022 on; preseason win
  totals (`nfelosrs/Manual Data/win_totals.csv`, greerreNFL/nfelosrs commit `8f0503703c6d199368352407acab974cf2d66d3b`,
  SHA-256 `f8806756ab873564398c74b38006ec939d64372e803323c406e1dd5d707fa360`, never committed). League level from 2025.
- A game whose schedule names no starting quarterback gets no quarterback adjustment, as in v1.
- **Nothing is recorded** by a run if the win totals fail their checksum or FTN charting has no 2026 game. FTN can lag a few
  days; each run notes the last week it held.

## Amendment, 2026-12-28: where the quarterback and the Out list come from
From the first run after this reaches `main`, version 2 takes each not-started game's starting quarterback from ESPN's depth
chart, and where ESPN says a player is Out, Doubtful, Questionable or Active, that replaces the injury report's status
(docs/sim_starters.md has the exact rule). Why: in week 16 nflverse's schedule
named Kyle McCord for MIA and Malik Willis started. Version 1 is frozen and still reads nflverse, so from that run on, version 2
minus version 1 covers this change as well as the simulator. Rows already recorded are not changed. The 55% rule, the blend
weights, the grading and the judgment are unchanged. This replaces the inputs line's "schedules" for the quarterback only; a
game ESPN cannot answer for still uses the schedule's name.

## Judgment: once, after the 2027 regular season
On every official prop that has both probabilities (2026 from the first v2 run through week 18, and 2027 weeks 1-18):

1. log loss, v2 blend minus v1 blend;
2. log loss, v2 blend minus DraftKings' de-vigged price.

Outcomes are settled as picks are (snaps and no stat row count 0, neither is void). Week-resampled bootstrap, two-sided, Holm over these two at 0.05. Report first the estimate, the chance v2 is better, the range
and the sample. Nothing switches without Will's word. Units at DraftKings prices are reported, described only.

2027 needs its own season inputs (win totals, league level) set by a dated amendment before 2027 week 1.

## Result of the check (2026-12-24, after the runs; nothing above changed by it)
`data/backtests/mix_v2_check.json`. Older means the older simulator with the quarterback and injury layer (v1's).

| Measure (smaller is better) | Older | Next version | Chance the next version is better |
|---|---|---|---|
| A. Team pass attempts, average miss, 2022-2025 (2,046 team-games) | 6.264 | 6.107 | over 99% |
| A. Team pass attempts, CRPS | 4.444 | 4.389 | 96% |
| A. Team carries, average miss | 5.887 | 5.871 | 79% |
| A. Team carries, CRPS | 4.178 | 4.186 | 27% |
| B. Blend log loss on 2025 (8,960 props) | 0.68870 | 0.68875 | 17% |

- Average over (+) or under (-) per team-game: pass attempts +1.22 older, -0.74 next; carries -0.76 older, -1.28 next.
- DraftKings' de-vigged price on the same props: 0.68987.
- **B says v2 is more likely slightly worse than v1** (+0.00005, range -0.00006 to +0.00016), so Will is told before anything is
  recorded.
- The blend gives the simulator little weight (receiving -0.05, rushing +0.15, passing -0.02 for v2), so the two versions sit
  close: on the rehearsal of 2026 week 16 (544 props) both picked 118 sides, 116 of them the same.
- Refitting v1's weights on today's data reproduces the frozen ones to within 0.0044.

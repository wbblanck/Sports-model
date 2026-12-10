# Simulator vs closing spread and total, 2022-2025: pre-registration (2026-12-10; written before this comparison was run)

Will, 2026-12-10: "Rerun on the 2022-2025 games and tell me the results of the comparison." The question is whether the simulator's spread and total predictions beat or add to the closing lines. **No outcome is predicted here.**

## Disclosures
- These 2022-2025 games and their closing spreads were already used for the registered simulator confirm (`docs/gamesim_confirm.md`; spreads only) and for the earlier totals test (`docs/batch5_report.md`). Closing totals for these games were used in that earlier test. This is a repeat look, not fresh data, so **no new pass or fail is claimed**; everything is reported descriptively with 95% intervals. The fresh test remains 2026 weeks 14-18.
- The engine configurations that use tables fitted on 2025 and 2026 weeks 1-12 (rows 5 and 6 below) have 2025 games in their fit sample, so 2025 is reported separately from 2022-2024 for those rows.

## Configurations (1,000 simulations per game, seed 101, weeks 2-18, the same games for every row)
1. **G2**: the registered confirm configuration (team factors only, original tables, h = 8, k = 8, r = 0.7, hfa 0.0452).
2. **G2 + Part A**: row 1 with `teams.factors_by_target(gs, lg, part_a_settings())`.
3. **G3**: row 1 plus the QB and injury layer exactly as in `scripts/gamesim_confirm.py`.
4. **G3 + Part A**: row 3 with the Part A factors.
5. **Step C engine**: 2025-26 league tables (`gamesim_league_2025_26_full.json`), rules extensions with the far-pool fix and clock 1.0722 (`gamesim_rules_2025_26_fix.json`), team factors as in row 1, no personnel layer.
6. **Step C engine + Part A**.
Kick pools and extra-point rates as in the registered confirm. Factors for all rows are built from play-by-play through 2025 using only earlier games for each game's inputs.

## Spread comparison (closing spread `spread_line`, home favored positive; result = home margin)
- MAE of the simulator's fair margin vs actual, and MAE of the closing spread vs actual, per season and pooled.
- T1: coefficient b on (fair - close) in `result = a + c x close + b x (fair - close)`, season-week cluster bootstrap interval. A coefficient above 0 with an interval above 0 would mean the simulator adds information beyond the close.
- T3: bet the side the simulator prefers at the closing spread price (`home_spread_odds` / `away_spread_odds`, -110 if missing) whenever |fair - close| >= t, for t in {0.5, 1.0, 1.5, 2.0, 3.0}. Report bets, cover rate (pushes excluded) and ROI with a cluster bootstrap interval. t = 1.5 is the threshold registered originally.

## Total comparison (closing total `total_line`; actual total = `total` in the schedule)
- Mean simulated total and mean closing total and mean actual total.
- MAE of the simulated total vs actual and of the closing total vs actual.
- T1-total: coefficient b on (sim total - close total) in `actual total = a + c x close total + b x (sim total - close total)`, cluster bootstrap interval.
- T3-total: bet over when the simulated total exceeds the closing total and under otherwise, whenever |sim - close| >= t, for t in {1.0, 1.5, 2.0, 3.0}, at the closing over/under price (`over_odds` / `under_odds`, -110 if missing). Report bets, win rate (pushes excluded) and ROI with a cluster bootstrap interval.

## Method details
- Cluster = season-week; 4,000 resamples, seed 7, 95% intervals (2.5% each tail). Ties (pushes) are excluded from rates and return 0 in ROI.
- Profit per bet uses `nflbet.props.core.profit` on the quoted American price.
- Rows 1 and 3 must reproduce the registered confirm figures (MAE 10.098 and 9.983 against the close 9.537; T3 49.2% / 49.6% at t = 1.5) before any other row is read; if they do not (nflverse data revisions are possible) the difference is reported.
- Known answers first: a hand-built set of games where fair = close gives no bets; hand-computed pushes, wins and profits at -110 and +150; a planted case where the "simulator" equals the actual margin shows T1 coefficient near 1 and a 100% cover rate.

## Output
`docs/gamesim_close_compare.md` with every table above for every row, no editorial beyond the pre-registered definitions, and no betting claim.

## Amendment 1 (2026-12-10, after rows 1 and 5 had finished simulating; I had seen their printed mean simulated total and spread MAE, nothing else)
Row 5 (step C engine) printed a mean simulated total of 41.1 against 43.4 for row 1. The step C engine's league tables are fitted on 2025-26, but rows 5 and 6 as registered build team factors relative to the frozen 2016-2020 league rates, which mis-centers them for that engine (the earlier independent review noted this, `sim-and-column-review-2026-12-04`; `scripts/gamesim_examples.py` and `scripts/ftn_pa_effect.py` center on the 2025 league). Two rows are added, **7: step C engine and 8: step C engine + Part A, with factors centered on the 2025 league rates** (`TM.league_rates` on 2025 play-by-play, h = 8, k = 8, r = 0.7 or the Part A settings). **Rows 5 and 6 are kept exactly as registered and reported alongside.** Everything else (games, simulations, seed, metrics) is unchanged. In-sample note: 2025 games are in the fit sample of the engine tables, reported separately as for rows 5 and 6.

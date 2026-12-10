# Engine paper fills: weeks 11-13 record (2026-12-10)

Descriptive only. This is the paper record of docs/engine/paper_rules.md (unvalidated, no orders), not a test: nothing
here changes a rule, and no verdict is drawn before week 18. Numbers come from `python scripts/engine_paper_tally.py`
on the committed `data/live/engine_paper/*/fills.csv`. "Range" is the dashboard's game-clustered 95% bootstrap
(`ui/proptypes.py`, 4,000 resamples); with 27 games it is wide, and a range that spans zero means no difference from a
coin-flip return can be claimed. Fills are $10 of payout each; ROI = profit / cost. "Main lines" = the fill is the
player's main line for that stat, the Engine tab's definition (`ui/mainline.py`).

## What was graded, and what could not be
- **Week 11** (13 games): fills as already saved on 2026-11-24; not touched.
- **Week 12** (16 games, Nov 25-30): **no fills exist and none can be made.** The Novig recorder's last run before the
  gap (2026-11-24 11:13 UTC) saved 0 order books, and the next run was 2026-12-03 23:25 UTC, so no week-12 contract has
  a pre-kickoff book. Week 12 also has no Test M forecast folder. Nothing was backfilled (docs/engine/paper_rules.md
  takes the last book recorded before kickoff; a later or reconstructed price would not be a fill).
- **Week 13** (14 games with a book): graded on 2026-12-10 with `scripts/engine_paper.py 13` and the unchanged code,
  against nflverse player stats (all 14 games final). Two forecast runs were needed because the games' last books
  followed different injury snapshots (2026-12-03 23:00Z, 12-06 17:29Z, 12-07 21:46Z). HOU@PIT and DAL@SEA had no Test M
  forecast (no injury snapshot within 72h at the time); their paper fills use the snapshot at or before each book's
  fetch time, as the rules say. The Dec 1 pregame Novig fee (amendment 2026-12-03) applies to these books and not to
  week 11's, so the two weeks are priced slightly differently.

## Records (W-L = graded fills, voids excluded)

| | Week 11 | Week 13 | Weeks 11 + 13 |
|---|---|---|---|
| Engine A, all lines | 1339-1372, ROI +0.9% [-8.6%, +10.4%] | 1328-1603, ROI -3.0% [-14.3%, +11.7%] | 2667-2975, ROI -1.1% [-9.0%, +7.5%] |
| Engine B, all lines | 808-910, ROI -0.5% [-12.6%, +14.5%] | 905-1145, ROI -2.8% [-17.9%, +13.7%] | 1713-2055, ROI -1.7% [-11.9%, +9.5%] |
| Engine A, main lines | 206-180, ROI +3.9% [-6.5%, +14.5%] | 186-205, ROI -7.1% [-15.6%, +1.8%] | 392-385, ROI -1.7% [-9.1%, +5.9%] |
| Engine B, main lines | 112-111, ROI -1.1% [-12.9%, +12.8%] | 132-114, ROI +4.2% [-11.0%, +19.5%] | 244-225, ROI +1.7% [-8.3%, +12.5%] |

Dollar profit, weeks 11 + 13: A all lines -$301 on $26,971 cost; B all lines -$304 on $17,434; A main lines -$67; B main lines +$41.

## Per prop, weeks 11 + 13 (W-L, ROI, range)

| Prop | A all | B all | A main | B main |
|---|---|---|---|---|
| Receptions | 450-496, +2.8% [-6.9, +13.0] | 312-339, +4.4% [-6.7, +14.9] | 130-134, -2.8% [-13.3, +7.3] | 87-72, +9.0% [-6.6, +24.3] |
| Receiving yds | 1196-1210, +0.3% [-8.7, +10.3] | 629-760, +0.7% [-14.3, +16.8] | 121-112, +0.6% [-11.2, +12.6] | 63-54, +4.7% [-13.0, +22.8] |
| Rush attempts | 72-74, -4.3% [-28.6, +20.5] | 56-58, -3.7% [-32.1, +23.5] | 41-37, +2.4% [-23.3, +29.0] | 30-25, +4.9% [-20.9, +30.8] |
| Rush yds | 631-708, -2.7% [-18.6, +14.0] | 331-544, -16.1% [-35.1, +4.1] | 69-61, +2.1% [-13.4, +17.8] | 26-43, -27.0% [-46.0, -5.2] |
| Pass attempts | 43-69, -22.7% [-53.0, +8.1] | 49-49, -5.7% [-33.5, +23.4] | 16-24, -20.9% [-52.1, +10.3] | 19-17, +2.9% [-27.1, +34.0] |
| Passing yds | 275-418, -4.5% [-41.3, +26.7] | 336-305, +6.4% [-16.7, +31.5] | 15-17, -10.6% [-46.3, +23.8] | 19-14, +9.8% [-19.8, +37.5] |

Per-week per-prop lines are printed by the script. The only prop cell whose range sits wholly off zero is Engine B
rush yards on main lines (-27.0%, [-46.0%, -5.2%]); with 24 prop cells shown here, one such cell is within what chance
alone produces, and nothing was pre-registered on it.

## Reading it
- Week 11 showed Engine A ahead of B on main lines (206-180 vs 112-111, +3.9% vs -1.1%); week 13 reversed it (A 186-205,
  -7.1%; B 132-114, +4.2%). Over both weeks neither engine is distinguishable from break-even, and A and B are not
  distinguishable from each other on ROI (ranges overlap almost entirely).
- A and B bet different numbers of props (A fills more; B fills only where it forecasts), so W-L counts are not
  comparable between them; ROI is the comparable figure.

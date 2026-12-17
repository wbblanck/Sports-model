# Kickoff time and time zone: confirm results (2026-12-17)

Registered in `docs/kickoff_timezone_preregistration.md` (Amendments 1-5). Each confirm ran once; outputs `data/backtests/kickoff_tz_confirm_p1.json` and `..._p2.json` (the scripts refuse to run again). Pinned nflverse cache 2026-12-10; fair margins from branch x3edr9 (G2 files).

## Primary results
**P1, literature replication vs the nflverse closing spread, 2012-2025 regular season** (Eastern-zone versus Pacific-zone teams, non-neutral; x positive = Pacific team beat the spread; 9 pushes removed; no missing results or spreads). Evening = kickoff clock 20:00 or later; day = 12:30-17:00. t intervals (Amendment 5).

| | n | mean x | 95% interval | p |
|---|---|---|---|---|
| Evening | 69 | +1.08 | [-1.90, +4.06] | 0.473 |
| Day (control) | 346 | -0.05 | [-1.51, +1.40] | 0.941 |
| Evening minus day | | +1.13 | [-2.18, +4.44] | 0.498 |

Pass rule (both intervals entirely above zero): **not met; inconclusive.** P1's p-value (the larger of the two) = 0.498. Smith's published evening mean (5.26) is outside the evening interval. Season-cluster bootstrap sensitivity (14 seasons): evening [-1.90, +4.27], difference [-2.81, +5.36].

**P2, body-clock term on the simulator fair margin, 2022-2025 weeks 2-18** (1,023 games, 68 season-weeks; frozen explore c = -0.9243, t = -0.2655 per hour): MAE change of adding t x X over c alone **+0.0050 [-0.0118, +0.0225]**, p = 0.562. Pass rule (interval entirely below zero): **not met; inconclusive.**

**Holm over the family of two (P1 p = 0.498, P2 p = 0.562): adjusted p = 0.996 for both.** Neither passes.

## Descriptive (reported whatever they show)
- **Power:** at the observed sizes, the detectable effect (80% power, two-sided 0.05) was about 4.6 points for P1's evening mean and 5.0 for the evening-minus-day difference (from Step 0 counts and Smith's implied SD 13.69), and about 0.025 MAE for P2.
- **P1 variants:** excluding the one 20:00 kickoff: evening +0.93 [-2.08, +3.95] (n = 68), difference +0.99 [-2.35, +4.33]. Fixed-EST reading of "after 8 pm" (n = 44): evening +1.77 [-2.15, +5.69], difference +1.83 [-2.34, +6.00].
- **Smith-style regression on the 69 evening games** (x on year since 2012, Pacific team at home, kickoff clock, absolute spread; coefficient, SE): year +0.14 (0.54), Pacific home -3.99 (3.20), kickoff clock +7.80 (19.26), absolute spread -0.03 (0.51). Evening mean x by Pacific team at home: home n = 45, -0.29; away n = 24, +3.65.
- **Evening by weekday:** Monday n = 32, +0.94; Sunday 30, +1.52; Saturday 4, -1.13; Thursday 3, +1.17.
- **Rest control** (x on evening, Pacific home, rest-day difference, n = 415): evening +1.98 (1.80), Pacific home -4.14 (1.35), rest difference -0.16 (0.24). Denver-home control not applicable (not in the sample).
- **Same exposure vs the simulator fair margin, 2022-2025 weeks 2-18:** Pacific margin minus fair, evening n = 29: +1.67; day n = 96: -0.68.
- **2026 (pinned cache has results through week 13, none for week 14):** evening n = 5, mean x +4.9; day n = 14, mean x -3.0. P2 on 2026 weeks 2-12 (n = 163): MAE change +0.030 [-0.020, +0.082].
- **P2 by season (MAE change vs c only):** 2022 +0.023, 2023 +0.005, 2024 -0.023, 2025 +0.015. MAE: raw fair 10.094, c only 10.076, adjusted 10.081, closing spread on the same games 9.537. Adjusted vs raw fair: -0.013.
- **P2 variants (MAE change vs c only, frozen explore fits):** 12:00 reference +0.0016; 16:00 +0.0135; 18:00 +0.0092; rounded X (refit on explore) +0.0049; separate home and visitor distances -0.0105.
- The within-team table, the direction-by-zones table and per-season P1 rows are in the JSON.

## Not run (Amendment 4)
Second close from lines.csv, P2 signed-zones-only and neutral-site X variants, P2 + venue term B1. The 1999-2011 consistency check (33 evening games, at most 42) was a Step 0 item.

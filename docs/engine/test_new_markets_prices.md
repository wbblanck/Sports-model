# Test N side look: engines against 2024/2025 DraftKings lines

Descriptive only: **no pass or fail**. Pre-registration: docs/engine_newmarkets_preregistration.md. The line files
carry no timestamps. No exchange fee. Paper side: engine probability at least 0.03 above the price's, 1 unit.

## Forecast against the price

| Engine | Market | Lines compared | Engine's average P(over) | Price's average P(over) | Actual over rate | Log loss, engine minus DraftKings no-vig (95% interval) |
|---|---|---|---|---|---|---|
| Engine A-1.0 (events-0.1) | anytime TD | 12,387 | 17.7% | 20.0% | 17.3% | yes price only (price includes the book's margin) |
| Engine A-1.0 (events-0.1) | passing TDs | 884 | 44.9% | 48.7% | 50.1% | +0.0206 (+0.0046 to +0.0401) |
| Engine A-1.0 (events-0.1) | interceptions thrown | 1,020 | 46.5% | 50.4% | 48.1% | +0.0238 (+0.0058 to +0.0429) |
| Engine A-1.0 (events-0.1) | passing + rushing yards | 933 | 48.0% | 50.0% | 50.8% | +0.0638 (+0.0372 to +0.0925) |
| Engine A-1.0 (events-0.1) | rushing + receiving yards | 2,433 | 44.1% | 50.0% | 47.8% | +0.0385 (+0.0281 to +0.0480) |
| Engine B-1.1 | passing + rushing yards | 281 | 49.2% | 50.0% | 46.6% | +0.0076 (-0.0190 to +0.0355) |
| Engine B-1.1 | rushing + receiving yards | 646 | 46.2% | 50.1% | 47.4% | +0.0253 (+0.0087 to +0.0428) |

## Paper sides at DraftKings' price

| Engine | Market | Season | Sides | Won | Profit (units) | ROI (95% interval) |
|---|---|---|---|---|---|---|
| Engine A-1.0 (events-0.1) | anytime TD | both | 2,303 | 287 | -297.3 | -12.9% (-24.6% to -0.4%) |
| Engine A-1.0 (events-0.1) | anytime TD | 2024 | 1,003 | 133 | -148.5 | -14.8% (-32.2% to +4.0%) |
| Engine A-1.0 (events-0.1) | anytime TD | 2025 | 1,300 | 154 | -148.7 | -11.4% (-26.7% to +5.3%) |
| Engine A-1.0 (events-0.1) | passing TDs | both | 465 | 234 | -1.4 | -0.3% (-8.5% to +8.1%) |
| Engine A-1.0 (events-0.1) | passing TDs | 2024 | 212 | 109 | -0.9 | -0.4% (-11.3% to +11.5%) |
| Engine A-1.0 (events-0.1) | passing TDs | 2025 | 253 | 125 | -0.5 | -0.2% (-12.0% to +11.5%) |
| Engine A-1.0 (events-0.1) | interceptions thrown | both | 361 | 167 | -28.2 | -7.8% (-20.2% to +5.1%) |
| Engine A-1.0 (events-0.1) | interceptions thrown | 2024 | 187 | 80 | -27.1 | -14.5% (-27.2% to -2.2%) |
| Engine A-1.0 (events-0.1) | interceptions thrown | 2025 | 174 | 87 | -1.1 | -0.6% (-21.7% to +22.2%) |
| Engine A-1.0 (events-0.1) | passing + rushing yards | both | 471 | 236 | -28.1 | -6.0% (-13.0% to +0.9%) |
| Engine A-1.0 (events-0.1) | passing + rushing yards | 2024 | 247 | 124 | -15.2 | -6.2% (-15.9% to +3.1%) |
| Engine A-1.0 (events-0.1) | passing + rushing yards | 2025 | 224 | 112 | -12.8 | -5.7% (-15.6% to +4.2%) |
| Engine A-1.0 (events-0.1) | rushing + receiving yards | both | 1,565 | 776 | -109.2 | -7.0% (-11.3% to -2.6%) |
| Engine A-1.0 (events-0.1) | rushing + receiving yards | 2024 | 1,128 | 547 | -103.6 | -9.2% (-14.3% to -4.5%) |
| Engine A-1.0 (events-0.1) | rushing + receiving yards | 2025 | 437 | 229 | -5.6 | -1.3% (-8.5% to +6.2%) |
| Engine B-1.1 | passing + rushing yards | both | 137 | 69 | -7.4 | -5.4% (-19.8% to +8.7%) |
| Engine B-1.1 | passing + rushing yards | 2024 | 68 | 39 | +5.0 | +7.3% (-15.1% to +29.2%) |
| Engine B-1.1 | passing + rushing yards | 2025 | 69 | 30 | -12.4 | -18.0% (-34.3% to -2.7%) |
| Engine B-1.1 | rushing + receiving yards | both | 351 | 179 | -14.8 | -4.2% (-14.3% to +6.0%) |
| Engine B-1.1 | rushing + receiving yards | 2024 | 192 | 88 | -27.0 | -14.1% (-25.1% to -3.5%) |
| Engine B-1.1 | rushing + receiving yards | 2025 | 159 | 91 | +12.2 | +7.7% (-7.2% to +23.0%) |

Lines left out: fails the price screens 132; one side missing 4; prop: player has no forecast (not on the active list) 2,006. Lines of players without a forecast or who did not play: Engine A-1.0 (events-0.1) anytime TD 605; Engine A-1.0 (events-0.1) passing TDs 0; Engine A-1.0 (events-0.1) interceptions thrown 0; Engine A-1.0 (events-0.1) passing + rushing yards 0; Engine A-1.0 (events-0.1) rushing + receiving yards 1; Engine B-1.1 passing + rushing yards 652; Engine B-1.1 rushing + receiving yards 1,788.

## Checks after the run (added 2026-12-22)
- A fresh reviewer reproduced the sides, wins, profit, ROI and log-loss differences from the rows file.
- **12 anytime TD rows are another player's line.** A player not on the active list was matched by last name and first
  initial to a teammate or opponent (for example Jermar Jefferson's line on Justin Jefferson). Without them Engine A's
  anytime TD is 2,295 sides, -289.3 units, -12.6% (table: 2,303, -297.3, -12.9%). The other fallback matches in this look
  are nicknames. Test M uses the same name rule; its 27 fallback matches in the saved weeks are all nicknames.

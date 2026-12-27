# Dashboard redesign inventory

Written before the new interface was built (2026-12-23). It lists what the current page (`src/nflbet/dashboard.py`, `src/nflbet/ui/`)
renders, the committed file each part reads, and where it lands in the new one (`src/nflbet/site/`). The old page is still built, as `classic.html`.
Nothing is dropped unless this file says so and why. All paths are under `data/live/` unless a full path is given.

## Shell

| Today | Source | New home |
|---|---|---|
| Title, season line, build stamp, last official run | build time, `s1_runs_2026.csv` | Header |
| "Unvalidated trackers..." notice | fixed text | Badge in the header of every tab, full sentence at the foot of every tab |
| Live page banner, Refresh now, Redraw only, how the page updates, grading note | build time, `parlay/` snapshot name | Info panel ("How this page updates"), opened from the header |
| Ten tabs | none | Rail on a computer, tracker sheet on a phone. Same `#` links |
| Search (`/`, Ctrl+K), theme button | page content | Kept; search also opens a pick's details |
| Footer rules list for S1 | fixed text | "Runs and sources" on Player props |
| (new) Board | S1, Props mix, Spreads and Outliers records | Index of sides those trackers already recorded for games still to come, by kickoff. No new rule |

## Player props (S1), `#props` (old `#s1`)

| Today | Source | New home |
|---|---|---|
| Record, win rate, units, ROI, week-clustered interval, two progress meters, evidence note | `s1_record_2026.csv` | Evidence row |
| S1 on ParlayAPI lines record; 2025 same rule | `s1pa_record_2026.csv`; `docs/simulator_confirm.md` constants | Secondary evidence, marked not pooled |
| This week's picks by game, filters, games with no picks | `s1_record`, `s1_runs`, `s1_bestprice`, `s1_yv` | Pick rows and details |
| Injury and depth flags, coverage context, Your venues, best price, ProphetX, ParlayAPI and OpenMarkets quotes, Why this pick | same files, `data/external/coverage_*`, nflverse stats | Pick details; flags also on the row |
| S1 on ParlayAPI lines, picks | `s1pa_record_2026.csv` | Separate dashed section |
| Cumulative units, units by week | `s1_record_2026.csv` | Season charts |
| Model against price | open picks | The strip on every pick row (same three marks, same scale) and its caveat |
| Record by prop, news flag, over/under, week | `s1_record_2026.csv` | Record tables |
| Pick stability, line sources, best price, prediction markets, Polymarket one look, run log | `s1_picks`, `parlay_compare`, `s1_bestprice`, `openmarkets_compare`, `docs/polymarket_compare.json`, `s1_runs` | Runs and sources |
| Earlier weeks | `s1_record_2026.csv` | Week picker on the pick list |

## Spreads (ATS), `#ats`

| Today | Source | New home |
|---|---|---|
| Label counts and meanings | `ats_yv_runs`, `ats_runs` | Label key |
| One card and number line per game (fair, best, consensus, exchanges, edge, key numbers) | same | One shared number-line chart for all games; row opens details |
| Facts, reason, QB news, venue lines, official five-book pick | same | Game details |
| No Value games, kicked-off games | same | Same list, quieter |
| Season record by label with closing-line value | `ats_record_2026.csv` | Record table |

## Props mix, `#mix`

| Today | Source | New home |
|---|---|---|
| Record, ROI, ROI at best price, log loss, CLV | `mix_record`, `mix_props`, `mix_clv` | Evidence row |
| Seven filter groups | row data | Checks passed, best price at, sort, game. "Min edge" and "venues quoting" become sorts and details: both numbers are still shown |
| Picks, venue strip, venue prices, EV, market EV, ProphetX, Pinnacle, CLV chips, live now | `mix_props`, `mix_bestprice`, `close/pinnacle_runs`, `mix_clv`, build-time venue prices | Pick rows, a map of model EV against market EV, pick details |
| Who has the best price | `mix_bestprice_2026.csv` | Venue table |
| Explanations of model EV, market EV, Pinnacle, CLV | fixed text | "How to read this" |

## Engine, `#engine`

| Today | Source | New home |
|---|---|---|
| Sides before kickoff, both views, skipped games and why | `engine_paper/*/preview.csv`, `engine_paper_b12t2/*/preview.csv`, `preview_run.json` | Status line and tables |
| Test M totals, by week, by market | `engine_forecasts/interim.json` | Gap-to-DraftKings chart and table |
| Paper fills totals and latest week | `engine_paper/summary.json`, `*/fills.csv` | Evidence rows and ledger |

## TabPFN, `#tabpfn`

| Today | Source | New home |
|---|---|---|
| Two forecast tables | `tabpfn_forecasts/*/forecasts.parquet` | Range chart per player with the same five numbers. Forecast only: no line, price, side or result |

## Outliers, `#outliers`

| Today | Source | New home |
|---|---|---|
| Newest poll, tiles, donut, cards, table | `outliers/current.csv` | Price gap rows. The donut goes: every closing value is a dot on the line, and the three counts are text |
| CLV totals, by week, latest rows | `outliers/summary.json`, `records_2026.csv` | Evidence row, dot plot of every graded row, ledger |
| "Could not be judged in 2026" | fixed text | Kept in full above the record |

## Agreement, `#agreement`

| Today | Source | New home |
|---|---|---|
| Upcoming and finished cards (up to 200), overlap grid, filters | `agreement/ledger_2026.csv` | Overlap chart (counts per exact group) and a compact matrix of sides by tracker |
| Does agreement pay (heat map, two price views) | same | First on the tab |
| Sample, new markets, descriptive boards | `agreement/summary.json` | Tables, one per phase |
| Does agreement help, comparison cards | same | Progress table |

## Prop types, `#proptypes`

| Today | Source | New home |
|---|---|---|
| Heat map, 13 tables with ranges and closing-line value | every tracker's record | Matrix, then one panel of ranges per tracker, chosen from a list |
| Log loss next to ROI, notes | `engine_forecasts/interim.json` | Same panel |

## Weather totals, `#weather`

| Today | Source | New home |
|---|---|---|
| Two trackers: record, units, ROI, picks | `wind/records_2026.csv`, `windrain/records_2026.csv`, nflverse scores | Two evidence rows, wind against points chart, table |

## Trends, `#trends`

| Today | Source | New home |
|---|---|---|
| Mix wins and losses, units at two prices, K vs Mo, Test M, CLV, venue share, all trackers, E-value | tracker files | Small multiples and a ranges chart |
| Week range picker | page state | Kept, and a reversed range corrects itself |
| D1 / D2 | `docs/dkfd_rules_report.md` | Table, labeled interim |
| Data freshness | newest time in each file | Table here, and in the info panel |

## Differences between the brief and the repository

- The brief says prices are fetched when the page loads. They are fetched when the page is **built**; the page makes no network call. "Live now" shows that build time.
- TabPFN rows carry no line by rule (Will, 2026-12-04, forecasts only), so the forecast chart has no line marked.
- Forecast accuracy for TabPFN is judged once after week 18, so there is no calibration chart yet.
- The engine fills are not sealed in the hash chain (`docs/PROVENANCE.md` covers other records), so no "verified" badge is shown for them unless the seal ledger names them.
- Weather files hold forecast wind and the total; the chart plots points against the total taken.

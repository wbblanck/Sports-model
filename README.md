# nfl-betting-model (repository: Sports-model)

Research on NFL player props and game lines: pre-registered tests, a player-prop engine, and live trackers that
record sides before kickoff and grade them afterwards. **Analysis only.** Nothing here places an order
(`engine.LIVE_EXECUTION` stays False). Every tracker is labeled unvalidated; the only pick lists allowed are the ones
Will approved one by one, named in `CLAUDE.md`, each with frozen rules in `docs/`.

This repository is the continuation of `wbblanck/nfl-betting-model`, which GitHub blocked on 2026-11-25. Its code was
restored from a snapshot without the old git history (`BACKUP_README.md`).

## How it runs today

**Nothing runs by itself.** No workflow has a `schedule:` trigger, and nothing polls or pings this repository
(`docs/scheduler.md` says why and lists the rules that stay in force). Every run is one of:

- a **manual dispatch** of a workflow from the Actions tab (or `gh api`), or
- a **cron-job.org dispatch** that Will creates and holds himself: one `workflow_dispatch` call per game window, never a
  loop (the list of jobs and times is in `docs/scheduler.md`; the token is never written in the repo or in a session).

A game with no run before its kickoff has no recorded pick, close or poll, and it is never filled in later.

| What | Workflow | Notes |
|---|---|---|
| Props S1, props mix, ATS spreads | `live-s1.yml` (`step=run`, `step=grade`) | ParlayAPI DraftKings and FanDuel lines, ESPN injuries, exchange prices; the run also grades finished games |
| Wind unders (8-15 knot) | `wind-live.yml` (`step=record`) | records and grades |
| Wind and/or rain unders C1 | `wind-rain-live.yml` | rules `docs/wind_rain_rules.md` |
| Novig books, then engine paper fills | `novig-books.yml`, which dispatches `engine-preview.yml` once | takes its own ESPN injury snapshot first |
| Outliers | `outliers-live.yml` | one poll per dispatch |
| Agreement ledger | `agreement-live.yml` | rebuilt from the other trackers' saved files |
| Props closing-line value | `props-close.yml` | one snapshot per dispatch |
| Everything above in one run | `refresh-all.yml` | by hand (tick "manual"), or one limited cron-job.org job per game window (`docs/scheduler.md`) |
| Dashboard | `pages.yml` | builds from `main` and deploys to GitHub Pages |
| Engine Test M forecasts | `engine-test-m.yml` | inside Refresh all after each week (or by hand); verdict after week 18 |
| Other feeds | `starter-prob-log.yml`, `injury-snapshot.yml`, `sharp-coverage.yml`, `endzone-props.yml`, `fetch-props.yml` | manual |
| Probes (`*-probe.yml`, docs and comparison jobs) | | one-off checks of a data source; not part of any tracker |

The dashboard is a static site at https://wbblanck.github.io/Sports-model/. It shows what the last `pages` run saw in
the committed files (plus live exchange prices at load), so run `pages.yml` after a window's jobs have finished.

Tabs (each linkable as `#name`): Player props (S1), Spreads (ATS), Props mix, Engine, TabPFN, Outliers, Agreement,
Prop types, Weather totals, Trends. The TabPFN tab shows forecasts only, never picks. Design commitments are in `PRODUCT.md`.

## What is tracked

Each tracker's frozen rules are in its `*_rules.md`; the record is the matching committed file under `data/live/` and
the page `docs/<name>_live.md` where one exists.

| Tracker | Rules | Record |
|---|---|---|
| S1 (props where four signals agree) | `docs/s1_live_rules.md` | `docs/s1_live.md` |
| Props mix M1 (55%+ sides at DraftKings' price; K vs Mo test) | `docs/mix_live_rules.md` | `docs/mix_live.md`, `docs/props_clv.md` |
| ATS labels (Bet Now / Wait / Monitor / No Value) | `docs/ats_declaration.md`, `docs/ats_live_rules.md` | Spreads tab |
| Wind unders 8-15 knots | `docs/wind_live_rules.md` | `docs/wind_live.md` |
| Wind and/or rain unders C1 | `docs/wind_rain_rules.md` | `docs/wind_rain_live.md` |
| Engine A-1.0 and B-1.1 paper fills at Novig | `docs/engine/paper_rules.md` | Engine tab |
| Engine A events-0.1 and combined-yardage paper fills at Novig (TD, passing TD, interception, longest, combos) | `docs/engine/paper_rules_events.md` | Engine tab (columns added in step 3) |
| Engine B-1.2 and T-props-2 paper fills (shadow) | `docs/engine/paper_rules_b12_t2.md` | Prop types and Engine tabs |
| Outliers (best price beats the next best by 5%+) | `docs/outliers_live_rules.md` | Outliers tab |
| Agreement (which trackers flagged the same side) | `docs/agreement_rules.md` | Agreement tab |
| D1 / D2 (DraftKings vs FanDuel rules) | `docs/dkfd_rules_preregistration.md` | `docs/dkfd_rules_report.md` (interim; refreshed only when `fetch-props.yml` is dispatched) |

Forecast-only records with no side or price: TabPFN for pass and rush attempts and B-1.1 for the other four prop
markets (`docs/props_tracking_rules.md`), engine Test M (`docs/engine_preregistration.md`), and the starter-probability
log. The game simulator and Elo are backtested only; the simulator's only live use is as an input to the props mix.

Retired for 2026: R1-R3, P1 and the Action Network version of S1. Action Network stopped serving prop lines after week 4, so they
could not be graded as registered (`docs/an_props_outage.md`). Official S1 now reads ParlayAPI DraftKings and FanDuel
lines from week 9.

## Layout

- `src/nflbet/`: one package in layers (`tests/test_foundation.py` checks the rules: `quant` and `execution` import no
  project code, `sources` import no research code, `props` and `ats` never import each other)
  - `quant/` odds and fee arithmetic (implied probability, de-vig, American/decimal, profit, taker fee)
  - `execution/` run clock, run/record files, and the refresh runner for the live trackers (runs pipelines; places no bets)
  - `sources/` one reader per feed (ParlayAPI, OpenMarkets, Polymarket US, Novig, Kalshi, ESPN, nflverse team stats,
    Action Network archives, SBRO and ASB odds files), the HTTP client, and team/name keys (`ids.py`)
  - `props/` player-prop research and the S1, mix, CLV and Agreement logic; `propsml/` the TabPFN, TabICL and CatBoost
    props arms
  - `ats/` spread rating, Elo and the other margin models, and the live ATS tracker
  - `gamesim/` the play-level game simulator and the props mix
  - `engine/` the player-prop engine (`docs/engine/README.md`): Engine A (`replication/`) and Engine B (`challenger/`) never
    import each other, a price or a research layer; Novig contract matching, pricing, paper fills, hash-chained records
  - `ui/` and `dashboard.py` the dashboard pages
- `scripts/` entry points: live trackers, fetchers (`scripts/fetch/`), pre-registered test runners, `refresh_all.py`,
  `pages_build.py`
- `data/live/` saved snapshots and tracker records (committed by the workflows); `data/backtests/` test outputs and frozen
  engine parameters; `data/seals/` the record seal
- `config/markets.yaml` the engine's market registry
- `docs/` pre-registrations, exploration output, reports and the operating notes above; `docs/PROVENANCE.md` for where and
  when each was committed. Pre-registrations and reports are historical records: they are not edited when later work
  changes how something runs, and older ones name modules by their former flat paths (`src/nflbet/props.py` is now
  `props/core.py`; `git log --follow` keeps each file's history)

## Standing rules

`CLAUDE.md` holds them: never state a number that was not computed in the session, pre-register every test before the
data it runs on is read, explore on a declared season and confirm once on a held-out one, "nothing survives" is a valid
result. It also lists the data traps that each already caused a bug.

```bash
pip install -e ".[dev]" && pytest -q        # Python 3.11+; the TabPFN/TabICL/CatBoost arms need ".[ml]" and their tests skip without it
```

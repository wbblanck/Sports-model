# Engine paper fills for the event and combined markets: rules (frozen 2026-12-17, before any covered game)

Will asked for these markets on the trackers on 2026-12-17 and, on the decision card that day, allowed paper fills on all eight
(CLAUDE.md tenth exception). This is a **paper record, not a test and not advice**: no order is placed,
`engine.LIVE_EXECUTION` stays False, and every page that shows it says "unvalidated". Nothing here may change because of a result;
a change is a new dated section below, made before the week it first applies to.

All rules of docs/engine/paper_rules.md apply unchanged except where this file says otherwise: Novig contracts matched exactly
(engine/contracts.py, half-point lines, full game, player resolved on the game's two rosters), the last book recorded before
kickoff, 1,000 contracts ($10 of payout), the cost of a side read from the other side's resting orders plus the market's own
pregame fee, a side filled only if the edge (engine probability minus all-in cost per $1) is at least 0.03, one fill per contract
per engine, forecasts rebuilt with the latest ESPN injury snapshot at or before the book's fetch time.

## Which games
From the first game that kicks off after this file reaches `main`, through week 18 of 2026. Games before that, and weeks 11-14,
are not recorded for these markets. The merge time is written in the pull request.

## Which markets and engines
- Engine A-1.0 with its event layer events-0.1 (docs/engine/engine_a_events.md; fitted on 2018-2021 and frozen in
  `data/backtests/engine_A-1.0_events_params.pkl.gz`, SHA-256 in `engine_params_sha256.json`, refit reproduces the recorded
  parameters to 1e-12): `tds` (Novig TOUCHDOWNS, strikes 0.5, 1.5 and 2.5; 0.5 is anytime TD; QB, RB, WR, TE), `pass_td`
  (PASSING_TOUCHDOWNS, QB), `pass_int` (INTERCEPTIONS_THROWN, QB), `long_rec` (LONGEST_RECEPTION, RB/WR/TE), `long_rush`
  (LONGEST_RUSH), `long_cmp` (LONGEST_COMPLETION, QB), `pass_rush_yds` (PASSING_AND_RUSHING_YARDS, QB) and `rush_rec_yds`
  (RUSHING_AND_RECEIVING_YARDS, RB/WR/TE).
- Engine B (B-1.1, as live): only `pass_rush_yds` and `rush_rec_yds`, summed run by run from its joint draws, for players whose
  two parts it forecasts (its Test S eligibility rows). No other market. Engine B-1.2 and T-props-2 are not part of this record.
- The forecaster refuses to run (exit 1) unless the events file hashes as recorded, and records
  `events_six_markets_unchanged` (A's six Test S markets bit-identical with the layer on; first 40 team-games checked).
- Registry: these six markets keep `shadow: true` (never an input to a test or price comparison); `paper: true` is the only
  switch this exception adds (`config/markets.yaml`, `engine.registry.paper_markets`).

## Grading
- `tds` = rushing + receiving + special-teams + fumble-recovery touchdowns (as books grade anytime TD; the engine does not model
  special-teams or fumble-recovery touchdowns, a known limit). `pass_td`, `pass_int`, `pass_rush_yds`, `rush_rec_yds` come from the
  nflverse player-week table as the six Test S markets do. A fill on a player with no stat row and no offensive snap is void.
- Longest markets come from play-by-play (regular season, no two-point tries; yards on the play). A longest market on a player who
  played but had no catch, carry or completion is **not graded**: how a book grades it is not confirmed, so the fill is recorded
  as void and listed in `unconfirmed.json` for that week. It is not guessed.
- Novig's overtime and `voids: FMV` rules are still unconfirmed (docs/engine/NOVIG_INTEGRATION.md); the record follows paper_rules.md.

## Known limits (stated before any fill)
- The event layer was scored on 2022-2023 only (no 2024-2025 outcome and no price read) and is reported, not tested. It failed one
  gate at 2,000 runs (1 of 4,948 probabilities at 4.29 Monte Carlo errors) and passed a pre-declared 20,000-run re-check
  (docs/engine/seed_recheck.md). The three longest markets have no baseline. A 2024-2025 confirm is a separate pre-registration.
- Novig lists LONGEST_COMPLETION, INTERCEPTIONS_THROWN and LONGEST_RUSH thinly (10, 21 and 27 markets in the 2026-12-16 catalog), so
  few of those contracts will fill 1,000 contracts.
- Quarterbacks' rushing touchdowns count in `tds`; first-touchdown and alternate markets are not covered.

## Reporting
Weekly, per engine and market: fills, cost, profit, ROI, mean edge, and the list of fills not graded. After week 18 a week-clustered
bootstrap interval is shown as a description. There is no pass/fail.

## Amendment 2026-12-18 (before any covered game): where these fills are shown
Will asked that the pre-game view, the weekly tally and the Agreement tab show all markets. The pre-game view (`scripts/engine_preview.py`) and
the tally (`scripts/engine_paper_tally.py`) now cover the eight markets and every week with fills; the Agreement tab takes them under the
amendment of 2026-12-18 in docs/agreement_rules.md. No fill rule changes.

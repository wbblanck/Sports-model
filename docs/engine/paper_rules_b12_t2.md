# Paper fills for Engine B-1.2 and T-props-2 at Novig: rules (frozen 2026-12-11, before the MIN at NE kickoff)

Will asked for this on 2026-12-11 ("What about a separate paper test table for b1.2 and the refit?", then "All markets.
Start this week. Try to include tonight's game."). CLAUDE.md carries the ninth exception. This is a **paper record, not a
test and not advice**: no order is placed, `engine.LIVE_EXECUTION` stays False, and every page that shows it says
"unvalidated". Nothing here may change because of a result; a change is a new dated section below, made before the
game it first applies to, and the games before it are kept as they were.

Everything not stated here is exactly as in `docs/engine/paper_rules.md` (contracts, book choice, size, fee, edge bar,
grading, reporting), including its amendment of 2026-12-03 (Novig pregame fee). The existing A-1.0 and B-1.1 portfolios
are not touched.

## What is filled
- Games: 2026 regular season, weeks 14-18, starting with MIN at NE (kickoff 2026-12-10 20:15 ET, 2026-12-11 01:15 UTC).
  Week 14's Thursday game is included only because this file is committed before its kickoff.
- Two separate portfolios, no blend, no Engine A:
  - **B12**: Engine B-1.2 (`engine_B-1.2_params.pkl.gz`, loaded only if it hashes as recorded and reproduces the frozen
    record, as in `scripts/engine_forecast.py`). It fills only where B-1.2 forecasts: the Test S eligibility rows
    (`baselines.eligible`) that are also on the projected active list (`design.list_share`), weeks 2 and later.
  - **T2**: T-props-2, TabPFN v2 on the B-1.2 inputs (frozen context `data/backtests/props_tabpfn_T-props-2_context.npz`,
    4,000 rows, seed 1, hash-checked, docs/props_tabpfn_b12_preregistration.md). It fills only on rows where its
    pre-registered sample rule holds (`propsml.b12.sample_mask`: eligible, listed, week 2 or later).
- Markets: all six (passing attempts, passing yards, rushing attempts, rushing yards, receptions, receiving yards), both
  portfolios. T2 and B12 are recorded in every market even where they failed or tied in the confirm runs; the markets
  are labelled, not dropped (Will: "all markets").

## Book, forecast, side, size, grading
As in `docs/engine/paper_rules.md`: the **last** accepted Novig book recorded before kickoff per contract; the forecast is
rebuilt from nflverse rows before the target week with the latest ESPN injury snapshot at or before that book's fetch
time; 1,000 contracts; fill the side with the larger edge if it is at least 0.03 after the all-in cost (pregame fee
included); void if the player did not play; profit $10 - cost if it wins, -cost if it loses. The T2 probability of Over is
read from its predictive distribution on the integer grid at the line, the same way the saved T-props-1 forecasts are read.
Fills are computed after the games from these pre-game inputs, as the existing portfolios are; no result enters a
forecast or a choice.

## Reporting
Per portfolio and week: fills, cost, profit, ROI, mean edge, per market, with a week-clustered bootstrap interval once
two weeks exist (a description only: there is no pass or fail and nothing is concluded from it alone). Beside the
existing Engine B-1.1 table, on the Prop types tab, on the same games. A paired view lists the contracts where the
portfolios chose different sides or only one filled. Weeks 14-18 give five weeks, so ranges will be wide.
Nothing here is expected or predicted; the tables are shown as recorded.

## What this does not do
It does not replace B-1.1 in Test M or the paper fills, it does not regenerate any saved forecast, and it does not
decide the B-1.2 switch (docs/engine/best_model_by_market.md; Will decides). The prospective DraftKings price test for
B-1.2 and T-props-2 (docs/props_tabpfn_b12_price_preregistration.md) is separate and unchanged.

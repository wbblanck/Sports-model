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

## Amendment 2026-12-11 (Will: "I agree" to shadow mode and closing-line value), made before any fill of these portfolios was graded
- **Shadow mode.** `ENGINE_B_VERSION` (src/nflbet/engine/challenger/model.py) selects the Engine B version in a process. The default is
  **B-1.1, the live version**: Test M, the weekly job, the preview and Refresh all are unchanged, and the frozen record and parameter
  hash checks pass for B-1.1 (and for B-1.2 when the variable is set). This paper script and the B-1.2 research scripts set B-1.2 at the
  top. It changes no rule above and no forecast already saved (the week-14 B-1.2 and T-props-2 run reproduced the same 161 and 177
  candidate fills as before the switch).
- **Closing-line value.** `scripts/engine_paper_b12t2_clv.py` writes `data/live/engine_paper_b12t2/clv.csv`: for each fill, Pinnacle's
  closing fair price (power de-vig) of the side over the fill's all-in cost, minus 1, with the Agreement tab's own close rules
  (`agreement.find_close`: last quote within 30 minutes of kickoff, same line, hold under 10%). No close, no CLV. It is shown on the
  new Prop types rows. The Agreement ledger and its seventh exception are untouched: B12 and T2 are not flags in it.

## Amendment 2026-12-11 (2) (Will: "Go" on the pre-game view), made before the view was first run
Pre-game view, as in `docs/engine/paper_rules.md` ("Pre-game view"): `scripts/engine_preview_b12t2.py` applies the rules above to the
**latest** Novig book recorded so far for every game not yet started, with forecasts rebuilt from nflverse fetched at that run and the
latest injury snapshot at or before the book's fetch time, for B12 and T2. It writes `data/live/engine_paper_b12t2/2026_wNN/preview.csv`
(the current view; a started game keeps its last pre-game rows), `preview_log.csv` (every run) and `preview_run.json`, and the dashboard's
Engine tab shows it under the existing pre-game view as **provisional**. It is not graded and changes nothing above: the official fills still
use the last book before kickoff and are computed and graded after the games by `scripts/engine_paper_b12t2.py`. T-props-2 needs the TabPFN
setup, so the view is refreshed by running the script in a Claude session after a Novig recorder run (Refresh all does not run it). No
order is placed. Books are saved only within `novig_hours` of a kickoff (Refresh all input, default 6), so a game's sides appear from then.

## Amendment (2026-12-23): where the fills and the pre-game view run
This replaces "it is run in a Claude session" and "Refresh all does not run it" above. Both scripts now run inside Refresh all
on GitHub, with the same pinned versions: the fills and the closing-line value in the first run after a week ends (from week
15), the pre-game view after each run's Novig books. T-props-2 numbers made on GitHub are not identical to ones made in a
session (see docs/props_tracking_rules.md, amendment 2026-12-23, measured on T-props-1); week 14's fills were made in a
session. No other rule changes.

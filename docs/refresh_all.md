# Refresh all (one button)

`.github/workflows/refresh-all.yml` (Actions tab > "Refresh all" > Run workflow) runs every dashboard feed that can run on
GitHub Actions, in order, then rebuilds and deploys the page. Its only trigger is `workflow_dispatch`: no schedule, no push
trigger, no loop and no wait. The cron-job.org timers of docs/scheduler.md start it, one per game window.
**Starting it by hand: tick "manual".** Without the tick it is treated as a timer run and docs/scheduler.md's limits apply
(it does nothing unless a game starts within 90 minutes).
The logic is `src/nflbet/execution/refresh.py` (started by `scripts/refresh_all.py`); the workflow only sets up Python, commits and deploys.
It changes no tracker rule and no saved record: each feed is the same script, run the same way, as its own workflow.

## What runs, in order

| Stage | Feed | Tab it feeds | Source and cost |
|---|---|---|---|
| 1 main | S1 run (also ATS spreads and best prices) | Player props, Spreads | ParlayAPI (about 3 of 1,000 monthly requests), OpenMarkets, ESPN injuries, exchange prices (free) |
| | S1 + ATS grading | Player props, Spreads | nflverse (free) |
| | Props mix scoring | Props mix | the snapshot S1 just saved, no new request |
| | Props mix grading | Props mix | nflverse |
| | Pinnacle board | Props mix, Player props | PinnRadar, 1 call |
| | Close snapshot | Props mix (CLV) | PinnRadar 1 call + ParlayAPI about 3 requests, only if a game kicks off within 60 minutes |
| | Props CLV per pick | Props mix (CLV) | saved files |
| | Outliers poll and grading | Outliers | PinnRadar 1 call, own cadence rule and 55-call daily cap |
| | Wind-unders tracker | Weather totals, Trends (chart) and `docs/wind_live.md` | Open-Meteo, ESPN, nflverse (free) |
| | Wind/rain tracker C1 | Weather totals and `docs/wind_rain_live.md` | Open-Meteo, ESPN, nflverse (free) |
| | Weekly recap (tick "recap") | Player props | saved files |
| 2 engine | ESPN injury snapshot | Engine | free |
| | Novig books | Engine | Novig public catalog, no key. `novig_hours` (default 6) applies to the six engine markets only; other prop types stay at 6 h. Type 120 for an early look at the weekend (about 4,700 books, about 50 minutes; this step gets a 55-minute limit, every other step 25) |
| | DraftKings once more, after Novig | none (test N1) | ParlayAPI, about 3 of 1,000 monthly requests; runs only if the Novig step ran. Saved in `data/live/parlay_after_novig/`, which only N1 reads: D1, D2, Test M, the T-props price test and the Agreement tab's TabPFN sides take the last file in `data/live/parlay/`, so a second file there would change their prices. Not made (EMPTY) if that Novig run saved no books, or if the trackers last recorded fewer than 200 requests left in the month |
| | Engine paper pre-game view | Engine | saved books and nflverse; runs only if the Novig step ran |
| 3 agreement | Agreement ledger (after stages 1 and 2, so it sees the engine preview) | Agreement | saved records only, no fetch |
| | This week's props that match a charted model pair (`scripts/pairs_week.py`) | Agreement | saved prices and forecasts; downloads only nflverse's schedule and player list; overwritten each run, no record |
| | Paper records of prop rules F1, F2 and F4, of the anytime touchdown rule and of how many models agree (after-week jobs until 2026-12-31) | Backtests, Agreement, `docs/` | saved prices and forecasts, nflverse (free); no quota |
| 4 pages | Rebuild and deploy | all tabs | live exchange prices (free), no secrets |
| beside 2-4 (tabpfn) | TabPFN forecasts (ESPN injury snapshot first) | Prop types, TabPFN | games starting within 6 hours, weeks 16-18, each saved once. About 13 minutes; no quota |
| beside 3-4 (late) | B-1.2 and T-props-2 pre-game view | Engine | saved books and nflverse; runs only with the engine stage |
| then (late) | After-week jobs, in the first run after a week ends: engine Test M, engine paper fills, recap, D1/D2 and E1/E2 interim reports, B-1.2 and T-props-2 fills, and from week 16 every model graded on every prop for the Prop types chart (`scripts/grid_week.py`, saved in `data/live/model_grid/` with the bets behind each square in `data/live/model_grid/bets/`), from forecasts saved before the games, and the picks of the Agreement page's model pairs with their results (`scripts/pairs_graded.py`, saved in `data/live/model_pairs/graded_2026_w<week>.json`) | Engine, Prop types, Agreement, `docs/` | nflverse (free); no quota. 26 minutes for week 15 in a test |
| last (finish) | Agreement ledger again, then rebuild and deploy again | all tabs | |

Not in it: the one-time final grades after week 18 (started once by hand), and all probe/test workflows.

## After-week jobs and TabPFN (added 2026-12-23)
`scripts/after_week.py` decides, in the gate job, what is due. A week is due a day after its last kickoff, from week 15 on;
its jobs wait until nflverse has stats, snap counts and play-by-play for every game (and the recap until every S1 pick is graded). Finished
jobs are marked in `data/live/after_week/done.json`; a failed one is tried again at the next run. No timer run follows week 18
(no game starts), so start week 18's run by hand: tick "manual". The "engine" tick also covers the TabPFN forecasts and the
B-1.2/T-props-2 view. The dashboard does not wait for the slow jobs; it is deployed a second time when they finish, so a run can take about an hour in
all. The pre-game view skips games that have already kicked off when it gets there.
The weights are downloaded from Hugging Face without a key and cached; the forecasters check their hash and the pinned versions.

## Guards

* A feed that finished OK less than 15 minutes ago is skipped. A feed that spends a quota (ParlayAPI, PinnRadar) is also
  skipped 15 minutes after a failed attempt, because the calls were spent. The newest saved ParlayAPI snapshot counts as a
  ParlayAPI run, even one made by another workflow. The close snapshot's guard is 10 minutes (its two marks are 14 minutes apart).
* PinnRadar: optional calls (board, close snapshot) stop at 90 calls in the UTC day, counted from the saved files of all jobs.
  The outliers tracker keeps its own 55-call cap and cadence, and a poll it declines shows as skipped.
* The close snapshot makes no call unless a game kicks off within 60 minutes (the script's own rule); click about 20 minutes
  before kickoff for the T-20 mark and again about 6 minutes before for T-6.
* A missing secret skips the feed and says so. A feed that needs another (props mix needs the S1 run; the engine preview needs
  the Novig books) is skipped if that one did not run.
* **force** removes the 15-minute guards only. It never lifts the PinnRadar daily cap, a missing secret or a dependency.
* **plan_only** prints what would run or skip and spends nothing, commits nothing and deploys nothing.

## Failures and reporting

A feed that ran but came back with nothing (the Pinnacle board, close snapshot and Outliers poll with no player props in the answer) shows as **EMPTY**, with
what the answer held instead. It does not turn the run red. A save that fails after 4 tries does.

Each feed is run on its own; a failure never stops the next one. A feed counts as failed if it exits non-zero, writes the S1
alert file, or prints `::error::` or one of its known "unavailable" lines. The stage then ends red (GitHub emails) after
the commit and the page deploy still happen. Each stage writes a table (feed, tab, ran / skipped / FAILED, note) to the run's
summary page. Runs are logged in `data/live/refresh/ledger.csv` (feed, time, ok/fail); that file only drives the guards.

The repository and its Actions logs are public, so the runner hides usage lines ("requests left", rate-limit headers) and
e-mail addresses from everything it prints. It never prints account output.

## Timing, honestly

Closing prices, the Outliers poll and the 30-hour wind records are only useful near kickoff; a game with no run near its
kickoff has none, and it is never filled in later. The timers of docs/scheduler.md start one run about 25 minutes before each
window. By hand: tick "manual" and start it 15 to 25 minutes before kickoff, and on Tuesday also tick "recap".

## Commit step and same-minute snapshots (2026-12-11)
On 2026-12-11 (run 48865412578) the main stage's commit step failed and the stage's data was lost: another job had pushed an ESPN injury snapshot
with the same name (`data/live/injuries/20261211T2008Z_w14.json.gz`, stamped to the minute) a few seconds earlier, which is an add/add conflict that
`git pull --rebase` cannot resolve. All three commit steps now call `scripts/ci_commit_push.sh`: on a conflict only in snapshot folders
(`injuries`, `novig_books`, `novig_quotes`, `depth`) it keeps the copy already on the branch and continues; a conflict in any other file still
fails the step. Checked on a scratch repository: a same-name snapshot collision pushes the rest of the commit and keeps the upstream snapshot;
a conflict in a records file still exits 1 and leaves the clone clean.

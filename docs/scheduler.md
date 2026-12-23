# Scheduler: one limited "Refresh all" run per game window (owner decision 2026-12-22)

History: an outside job once started a `scheduler.yml` workflow every 5 minutes (2,016 runs a week) on the old repository, on top
of GitHub `schedule:` triggers, and the old `pages.yml` slept and rebuilt for about 5 hours per start. GitHub blocked that
repository for a terms-of-service violation; it did not say which. Will believes frequency caused it (not confirmed).
A first setup (2026-12-17, `window.yml`, 7 runs per window) is replaced by this one and was never switched on.

## What a timer may do
cron-job.org (jobs and token created and held by Will; the token is never written here, in a commit, a log or a Claude session)
sends exactly one request, the same for every job:

    POST https://api.github.com/repos/wbblanck/Sports-model/actions/workflows/refresh-all.yml/dispatches
    {"ref":"main"}

That is one run: a gate job, then the feeds, the engine stage, the Agreement ledger and one Pages build (docs/refresh_all.md).
No workflow has a `schedule:` trigger, nothing polls or sleeps, and nothing else may be pointed at a timer.

Since 2026-12-22 no workflow except CI runs on a push (38 did, with path filters), and CI runs on pull requests and main only.
The probes and fetch jobs are dispatched when wanted, on a branch with `gh workflow run <file> --ref <branch>` (the workflow must
already be on main). `tests/test_timer_gate.py` fails if a schedule or push trigger comes back. A branch cut before this change
keeps its old triggers until it takes main. The one-off `pinnradar-harvest.yml` (four chained jobs of about 6 hours) was removed.

## Limits in the repository (`scripts/timer_gate.py`)
Every run is a timer run unless the "manual" box (or "plan only") is ticked. A timer run:
1. **Cap.** More than 6 timer runs in 24 hours, or 18 in 7 days: the run switches the Refresh all workflow off and turns red.
   GitHub does not start a disabled workflow, so later calls create no run. To recover: stop the timer that repeated, then
   Actions > Refresh all > Enable workflow (the count starts again from that moment).
2. **Game.** Nothing happens unless a game of the current week starts within 90 minutes (ESPN; if ESPN cannot be read, it goes on).
3. **Gap.** Nothing happens if another timer run refreshed in the last 2 hours. To retry a failed window, start it by hand.

A timer run on any branch but main is refused. If GitHub's own run list cannot be read, the run goes on with a warning (a
window's prices cannot be fetched later), so the cap and gap are off for that run.

A skipped run still appears in the Actions list; it lasts seconds. A run started by hand has none of these limits and does not
count. These limits cover only Refresh all: the timer's token can start any workflow, so a mistyped address is not stopped by them.

**What this does not fix.** GitHub's terms bar using its hosted runners for activity "unrelated to the production, testing,
deployment, or publication of the software project", however rarely it runs. Whether collecting prices here counts is not known.

## The six jobs (time zone America/New_York)

| Job | When | Covers |
|---|---|---|
| 1 | Thu, Sun, Mon at 7:55 PM | 8:15 and 8:20 PM games |
| 2 | Sun at 12:35 PM | 1:00 PM games |
| 3 | Sun at 3:55 PM | 4:05 and 4:25 PM games |
| 4 | Fri 2026-12-25 at 12:35 PM | GB at CHI (1:00 PM) |
| 5 | Dec 25 and 26 at 4:05 PM | BUF at DEN, CIN at IND (4:30 PM) |
| 6 | Dec 25 and 26 at 7:45 PM | LA at SEA (8:15 PM), WAS at MIN (8:00 PM) |

Kickoffs: nflverse `games.csv` and ESPN's scoreboard, read 2026-12-17. Week 18 (Sun 2027-01-10) times were not final then:
re-read them; a Saturday game or a non-1:00 PM slot needs a one-off job about 25 minutes before kickoff. Jobs 4-6 repeat every
year unless disabled after they fire; jobs 1-3 should be disabled after week 18 (Sun 2027-01-10), since playoff games would pass
the game check. Every test run counts toward the caps; if tests use them up, Disable then Enable the workflow to reset.
Do not start a run by hand in the half hour before a timer: GitHub holds only one waiting run, and a second one replaces it.

Runs per week from these jobs: 5 in a normal week, 10 in week 16.

## What runs when
Each run starts about 25 minutes before kickoff. A close counts for closing-line value only if it was saved 30 minutes or less
before kickoff (docs/props_clv_rules.md, docs/agreement_rules.md), and in runs of 12-16 to 12-20 the main stage finished 4 to 8
minutes after starting, so an earlier start records no close. The same run takes the Novig books, nearest game first. A run that
GitHub or cron-job.org delays by more than about 20 minutes can miss its window. Job 3 is set for the 4:25 games; a 4:05 game
keeps its close and Novig books only if that run is not delayed.
Recent hand-run Refresh all runs took 14 to 27 minutes on game
days. Grading happens inside each run; there is no separate grading or first-look run. The starter probability log runs inside
the first run of weeks 16-18. The TabPFN forecasts and the after-week jobs (Test M, paper fills, recap, D1/D2, E1/E2, B-1.2 and
T-props-2) run inside it too (added 2026-12-23, docs/refresh_all.md); no extra job is needed. Those slow parts run after the
dashboard is deployed, so a run now takes longer to finish. After week 18, start one run by hand for week 18's after-week jobs,
and grade once by hand.

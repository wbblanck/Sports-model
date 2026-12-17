# Scheduler: dispatch-only cron-job.org jobs for the live trackers (owner decision 2026-12-17)

Replaces the 2026-12-04 "retired" note. History: an outside job once started `scheduler.yml` every 5 minutes, and `scripts/scheduler.py`
read each workflow's `schedule:` crons; both are gone (the workflow was deleted 2026-12-03, the script with it). Heavy Actions use is the
suspected cause of the GitHub block on the old repository (BACKUP_README.md). The rule that follows from it stays.

## Decision (Will, 2026-12-17)
The live trackers are started by cron-job.org, **one `workflow_dispatch` call per game window and nothing else**:
- `live-s1.yml` with `{"ref":"main","inputs":{"step":"run"}}` (the run step also grades what has finished). It saves the
  ParlayAPI DraftKings/FanDuel snapshot (`data/live/parlay/`) and an ESPN injury snapshot (`data/live/injuries/`), the two files
  engine Test M reads for each game (docs/engine_preregistration.md), so no separate job is needed for them.
- `wind-live.yml` with `{"ref":"main","inputs":{"step":"record"}}` (it also grades).
- `novig-books.yml` with `{"ref":"main"}` (input `hours` defaults to 6). Records Novig's books for games starting within 6 hours,
  which the engine paper fills need (docs/engine/paper_rules.md); it takes its own fresh injury snapshot and, as its last step,
  dispatches `engine-preview.yml` once (no loop, no wait). Added 2026-12-17 at Will's word.
All three are `POST https://api.github.com/repos/wbblanck/Sports-model/actions/workflows/<file>/dispatches`. Will creates and holds the
jobs and the token; the token is never written here, in a commit, a log, or a Claude session.

Limits that stay in force:
- **No pinger.** Nothing polls, nothing runs every few minutes, and no job calls anything but those three dispatch URLs
  (not `refresh-all.yml`, not any probe, not a loop that waits for a result).
- **No `schedule:` triggers** in any workflow, and no workflow that sleeps or polls for hours.
- A job fires once per window. A late or failed dispatch is not retried by a loop; a person re-dispatches by hand.
- Other workflows stay manual: `props-close.yml`, `outliers-live.yml`, `agreement-live.yml`, `refresh-all.yml`, `pages.yml`
  (docs/refresh_all.md). Games with no snapshot or poll near their kickoff have no close or no record; the tracker shows that as
  missing and never fills it in later.

## Dispatch times (America/New_York; ~75 min before kickoff, after the inactives list, before kickoff)
Standard weekly jobs, each firing all three workflows:

| Day | Dispatch (ET) | Covers |
|---|---|---|
| Thu | 7:05 PM | Thursday night game (8:15 PM) |
| Sun | 11:50 AM | 1:00 PM games |
| Sun | 3:05 PM | 4:05 / 4:25 PM games |
| Sun | 7:05 PM | Sunday night game (8:20 PM) |
| Mon | 7:05 PM | Monday night game (8:15 PM) |

One-off jobs for kickoffs the standard times miss, weeks 16-18 of 2026 (kickoffs from nflverse `games.csv` and ESPN's scoreboard,
both read 2026-12-17; December and January are EST, UTC-5):

| Date | Kickoff (ET) | Game | Dispatch (ET) |
|---|---|---|---|
| Fri 2026-12-25 (Christmas) | 1:00 PM | GB at CHI | 11:45 AM |
| Fri 2026-12-25 | 4:30 PM | BUF at DEN | 3:15 PM |
| Fri 2026-12-25 | 8:15 PM | LA at SEA | 7:00 PM |
| Sat 2026-12-26 | 4:30 PM | CIN at IND | 3:15 PM |
| Sat 2026-12-26 | 8:00 PM | WAS at MIN | 6:45 PM |

Covered by the standard times, no extra job: Thu 12-24 (HOU at PHI, 8:15 PM), Sun 12-27, Mon 12-28 (NYG at DET), Thu 12-31
(BAL at CIN), Sun 1-3 (13:00, 16:05, 16:25, 20:20 slots), Mon 1-4 (HOU at GB). No international games and no Monday doubleheader
fall in weeks 16-18.

Week 18 (Sun 2027-01-10) is not final: nflverse lists all 16 games at 1:00 PM and ESPN lists them with no time. Re-read both once
ESPN shows kickoff times; any Saturday game or non-1:00 PM slot then needs a one-off job at kickoff minus 75 minutes. Week 17 has
four 1:00 PM games (DEN at NE, KC at LAC, LA at TB, WAS at JAX) that ESPN still lists with no time; nflverse has them at 1:00 PM.

## What was dropped
The Monday-morning grade run and the Tuesday/Wednesday "first look" runs. Grading now happens inside each dispatched run
(`live_s1.py run` is followed by `grade`; `wind_live.py record` by `grade`), and the dashboard grades finished games in memory at
page build. The last Monday night game is graded by the next Thursday run. After week 18, dispatch `live-s1.yml` with `step=grade`
once by hand for the final grade and weekly recap.

## Dashboard
`pages.yml` publishes the dashboard (Pages source: GitHub Actions) at https://wbblanck.github.io/Sports-model/. It builds from the
files committed on `main` and only runs when dispatched, so run it after a window's two jobs have finished (a person, or one more
dispatch-only cron-job.org job ~10 minutes after the window job). The Claude artifact copy of the S1 dashboard is no longer
republished.

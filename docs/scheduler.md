# Scheduler: dispatch-only cron-job.org jobs for the live trackers (owner decision 2026-12-17, bundled the same day)

Replaces the 2026-12-04 "retired" note. History: an outside job once started `scheduler.yml` every 5 minutes, and `scripts/scheduler.py`
read each workflow's `schedule:` crons; both are gone (the workflow was deleted 2026-12-03, the script with it). Heavy Actions use is the
suspected cause of the GitHub block on the old repository (BACKUP_README.md). The rule that follows from it stays.

## Decision (Will, 2026-12-17)
cron-job.org starts **one workflow, `window.yml`, once per game window, and nothing else**. `window.yml` runs ~10 seconds, waits for
nothing, polls nothing, and starts the window's workflows together, but only if an NFL game of the current week kicks off within the
next 2 hours (ESPN's scoreboard with no week parameter; if ESPN cannot be read it fires anyway). A job that lands on a day with no game
(for example a Thursday or Sunday-night job in week 18) therefore costs nothing but that 10-second check, including no ParlayAPI requests:
- `live-s1.yml` (`step=run`, `pages=true`): S1 and props mix. It saves the ParlayAPI DraftKings/FanDuel snapshot (`data/live/parlay/`)
  and an ESPN injury snapshot (`data/live/injuries/`), the two files engine Test M reads for each game (docs/engine_preregistration.md).
  Its last step starts one `pages.yml` build.
- `wind-live.yml` (`step=record`): wind unders, which also grades.
- `novig-books.yml`: Novig books for games starting within 6 hours (engine paper fills, docs/engine/paper_rules.md). It takes its own fresh
  injury snapshot and, as its last step, starts `engine-preview.yml` once, which in turn starts one more `pages.yml` build when it has
  committed. Pages' concurrency group replaces a build still running, so the page that ends up live always includes everything that had
  committed when the last build started.
- `starter-prob-log.yml`, only on the first window of weeks 16, 17 and 18 (Thu 12-24, Thu 12-31, Sun 1-10 before 1 PM ET) and only once that
  workflow is on main.

The request is `POST https://api.github.com/repos/wbblanck/Sports-model/actions/workflows/window.yml/dispatches` with body
`{"ref":"main"}`, the same for every job. Will creates and holds the jobs and the token; the token is never written here, in a commit,
a log, or a Claude session.

Limits that stay in force:
- **No pinger.** Nothing polls, nothing runs every few minutes, and cron-job.org calls only the `window.yml` dispatch URL (not
  `refresh-all.yml`, not any probe, not a loop that waits for a result).
- **No `schedule:` triggers** in any workflow, and no workflow that sleeps or polls for hours.
- A job fires once per window. A late or failed dispatch is not retried by a loop; a person re-dispatches by hand.
- Other workflows stay manual: `props-close.yml`, `outliers-live.yml`, `agreement-live.yml`, `refresh-all.yml` (docs/refresh_all.md). Games
  with no snapshot or poll near their kickoff have no close or no record; the tracker shows that as missing and never fills it in later.

## The cron-job.org jobs (America/New_York; 75 min before kickoff or later, after the inactives list)
Eight jobs, same URL and body:

| Job | When (ET) | Covers |
|---|---|---|
| W1 | Thu, Sun, Mon at 7:05 PM | Thu and Mon 8:15 PM games, Sun 8:20 PM game |
| W2 | Sun at 3:05 PM | 4:05 and 4:25 PM games |
| W3 | Sun at 11:50 AM | 1:00 PM games |
| O1 | Sat 2026-12-19 at 3:45 PM | SEA at PHI (5:00 PM, week 15) |
| O2 | Sat 2026-12-19 at 7:05 PM | CHI at BUF (8:20 PM, week 15) |
| O3 | Fri 2026-12-25 at 11:45 AM | GB at CHI (1:00 PM) |
| O4 | Fri 12-25 and Sat 12-26 at 3:15 PM | BUF at DEN (4:30 PM), CIN at IND (4:30 PM) |
| O5 | Fri 12-25 and Sat 12-26 at 7:00 PM | LA at SEA (8:15 PM), WAS at MIN (8:00 PM; 60 min before kickoff, after inactives) |

Kickoffs are from nflverse `games.csv` and ESPN's scoreboard, both read 2026-12-17; December and January are EST. Weeks 16-18 need
no other jobs: Thu 12-24 and Mon 12-28 (8:15 PM), Thu 12-31 and Mon 1-4, and the Sundays 12-27 and 1-3 fall in W1-W3. No international
games and no Monday doubleheader fall in weeks 16-18.

Week 18 (Sun 2027-01-10) is not final: nflverse lists all 16 games at 1:00 PM and ESPN lists them with no time. Re-read both once ESPN
shows kickoff times; any Saturday game or non-1:00 PM slot then needs a one-off job at kickoff minus 75 minutes. Week 17 has four
1:00 PM games (DEN at NE, KC at LAC, LA at TB, WAS at JAX) that ESPN still lists with no time; nflverse has them at 1:00 PM.

## What was dropped
The Monday-morning grade run and the Tuesday/Wednesday "first look" runs. Grading now happens inside each dispatched run
(`live_s1.py run` is followed by `grade`; `wind_live.py record` by `grade`), and the dashboard grades finished games in memory at
page build. The last Monday night game is graded by the next Thursday run. After week 18, dispatch `live-s1.yml` with `step=grade`
once by hand for the final grade and weekly recap.

## Dashboard
`pages.yml` publishes the dashboard (Pages source: GitHub Actions) at https://wbblanck.github.io/Sports-model/. A window starts it
twice, from the end of `live-s1` (about 5 minutes after the dispatch; S1, mix and wind are in by then) and from the end of
`engine-preview` (Novig books and the engine preview, which finish later on big slates; recent runs 40-500 s plus about 60 s). The
Claude artifact copy of the S1 dashboard is no longer republished.

# Scheduler: retired (2026-12-04)

This page described an outside job (cron-job.org) that started `.github/workflows/scheduler.yml` every 5 minutes, and
`scripts/scheduler.py`, which read each workflow's `schedule:` times. Both are gone: the workflow was deleted on
2026-12-03, and the script and its test were removed with this change. Nothing in this repository runs by itself.
Do not point cron-job.org or any other pinger at it, and do not add `schedule:` triggers or workflows that sleep or
poll for hours: heavy Actions use is the suspected cause of the GitHub block on the old repository (BACKUP_README.md).

Live trackers now run only when someone dispatches them by hand, once per run:
- `props-close.yml`: one close snapshot for games kicking off within the next hour (`scripts/props_close.py snapshot`).
- `outliers-live.yml`: one poll and one grading pass (`scripts/outliers_live.py run`, then `grade`).
- `agreement-live.yml`: rebuild and grade the agreement ledger from the records on main (`scripts/agreement_live.py build`). It fetches
  nothing; start it after the two jobs above have run around a kickoff window.
Dispatch from the Actions tab, or `gh workflow run props-close.yml` / `gh workflow run outliers-live.yml`.
Games with no snapshot or poll near their kickoff have no close or no record; the tracker shows that as missing and
never fills it in later.

One button for all of these (and the other feeds): `.github/workflows/refresh-all.yml`, see docs/refresh_all.md. It is manual
only too.

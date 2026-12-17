# Backup of wbblanck/nfl-betting-model and NFL_ATS (2026-12-02)

GitHub blocked wbblanck/nfl-betting-model on 2026-11-25 (reason "tos"). It cannot be cloned.

## Files

| File | What it is |
|---|---|
| `nfl-betting-model_snapshot_69c4406.bundle` | **Use this one.** A clean single-commit repo of the newest code I could recover (tip of branch `claude/project-thread-1a805w`, commit 69c4406, 2026-11-25 07:06 UTC, "Add Novig's 0.03 pregame taker fee"). About 2,500 files including data/ and the 45 workflows. Clones normally. |
| `nfl-betting-model_novigfees.bundle` | Raw bundle from the Novig-fees thread. History is **truncated**: it came from a shallow clone, so `git clone` fails ("Failed to traverse parents"). Objects are still readable; main = 676a5c4, branch tip = 69c4406. |
| `nfl-betting-model_evpct.bundle` | Same problem. Holds origin/main ded930c (2026-11-23), local main 4e6bb04, branch `claude/project-thread-inj1k8` 6f51f0d (K vs Mo pre-registration). |
| `NFL_ATS_all.bundle` | NFL_ATS, full history (963 commits on the default branch), all 47 branches. Not blocked. |
| `/mnt/project-files/patches/prophetx_6bfc150.patch` | ProphetX best-price work that was never pushed. |

## What is lost for nfl-betting-model

- Full git history before the shallow cut (the old repo's complete history is gone unless GitHub restores it).
- Anything pushed after 2026-11-25 07:13 UTC (the last push before the block). Mostly scheduled data commits.
- Open PRs and their branches that were never merged (#36, #37, #39, #40, #47), the ProphetX work except the patch above, Actions run history, Pages site, repo secrets.
- Large `data/` files only if they were gitignored.

## Restore to a new remote

```
git clone nfl-betting-model_snapshot_69c4406.bundle nfl-betting-model
cd nfl-betting-model
git remote set-url origin https://github.com/<you>/<new-repo>.git   # create the empty repo first
git push -u origin main
```
NFL_ATS: `git clone NFL_ATS_all.bundle NFL_ATS`, then `git branch -r` lists the branches; push with `git push origin --all`.
Python 3.11+, `pip install -e .[dev]`, `pytest` to check.

## Secrets to re-enter (GitHub repo settings, Actions secrets)

Names used by the workflows: `PINN_API`, `PARLAY_API_KEY`, `OPENMARKETS_API_KEY`, `ENDZONEAPI_API_KEY`, `X_BEARER_TOKEN`, `XAI_API_KEY`, `POLYMARKET_US_API_KEY`, `ODDSPAPI_API_KEY`. The SportsGameOdds key (`SPORTSGAMEODDS`) was only in the unmerged PR #39. Values are not stored anywhere in this backup.

## Workflows to turn back on (written 2026-12-02; superseded, see the updates below and docs/scheduler.md)

This list describes the old repository. Do not follow it for Sports-model: nothing is turned back on as a timer here.

- `scheduler.yml` was driven every 5 minutes by a cron-job.org job that used Will's fine-grained GitHub token. Point it at the new repo with a new token.
- `pages.yml` for the dashboard (set Pages source to GitHub Actions).
- Weekly/live jobs: `outliers-live`, `live-s1`, `wind-live`, `props-close`, `endzone-*`, `engine-test-m`, `sharp-coverage`, `fetch-props`, `novig-*`.
- Probe workflows can stay off. `pinnradar-*` is moot (demo ended 2026-11-20).
- NFL_ATS has its own workflows and secrets (check its `.github/workflows`).

No emails or keys are in these files (snapshot checked for email addresses).

## Update 2026-12-03: automatic runs removed

To avoid another GitHub block, every `schedule:` trigger was removed from the workflows, the `workflow_run` trigger on
`pages.yml` was removed, and `scheduler.yml` (the 5-minute dispatcher) was deleted. Remaining triggers: manual
`workflow_dispatch` on some workflows, `push` on non-main branches for probes (they never run from `main`), and CI on
push/pull_request. Nothing runs by itself on `main`. Do not point cron-job.org or any external pinger at this repo.

## Update 2026-12-04: scheduler retired, long jobs made one-shot

`scripts/scheduler.py`, its test and `docs/scheduler.md` (now a short retirement note) are gone from use; the script
still named the blocked repository. `props-close.yml` (was a 355-minute sleeping job) and `outliers-live.yml` (was a
350-minute polling loop with a push every poll) now do one snapshot or one poll per manual dispatch and have a
15-minute timeout.

## Update 2026-12-17: dispatch-only cron-job.org jobs (Will's decision)

The "do not point cron-job.org at this repo" rule above is narrowed, not dropped: Will creates and holds cron-job.org jobs that
send **one `workflow_dispatch` per game window** to `live-s1.yml`, `wind-live.yml` and `novig-books.yml`, and nothing else.
No `schedule:` trigger, no polling pinger and no 5-minute scheduler exist or may be added. The token stays with Will and is never
written in the repo, a log or a session. Times and limits: `docs/scheduler.md`. The "Workflows to turn back on" list and the
"Secrets to re-enter" names above describe the old repository; which secrets are set on Sports-model was not checked for this note.

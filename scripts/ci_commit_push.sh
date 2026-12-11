#!/usr/bin/env bash
# Push the commit just made on a workflow runner: rebase on the branch, then push, retrying a few times.
#   scripts/ci_commit_push.sh <branch>
# Two jobs can write a snapshot with the same name when they start in the same minute (an ESPN injury list or a Novig book is stamped to the
# minute). That is an add/add conflict, and the Refresh all main stage lost a whole run's data to it on 2026-12-11. For files under the
# snapshot folders below the copy already on the branch is kept; any other conflict still fails the step, as before.
set -u
branch="$1"

resolve() {
  for _ in 1 2 3 4 5; do
    files=$(git diff --name-only --diff-filter=U)
    [ -n "$files" ] || return 0
    for f in $files; do
      case "$f" in
        data/live/injuries/*|data/live/novig_books/*|data/live/novig_quotes/*|data/live/depth/*)
          git checkout --ours -- "$f" && git add "$f" || return 1;;      # during a rebase, "ours" is the branch already pushed
        *) return 1;;
      esac
    done
    GIT_EDITOR=true git rebase --continue >/dev/null 2>&1 && return 0
  done
  return 1
}

for i in 1 2 3 4; do
  if ! git pull --rebase origin "$branch"; then
    if ! resolve; then
      git rebase --abort 2>/dev/null
      sleep $((2**i))
      continue
    fi
  fi
  git push origin "HEAD:$branch" && exit 0
  sleep $((2**i))
done
exit 1

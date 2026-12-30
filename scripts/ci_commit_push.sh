#!/usr/bin/env bash
# Push the commit just made on a workflow runner: rebase on the branch, then push, retrying a few times.
#   scripts/ci_commit_push.sh <branch> [ours]
# "ours": where two jobs changed the same lines of a text file, keep the lines already on the branch (git's -X ours during a
# rebase). Used by the jobs that already worked that way (S1 live, Novig books). Without it such a conflict fails the step.
# If that drops rows this job added to a CSV record, everything else is still pushed and the step then turns red and names the file.
# Exits 1 when nothing was pushed, so the job turns red: a run whose data was not saved must never look green (2026-12-21 audit).
# Two jobs can write a snapshot with the same name when they start in the same minute (an ESPN injury list or a Novig book is stamped to the
# minute). That is an add/add conflict, and the Refresh all main stage lost a whole run's data to it on 2026-12-11. For files under the
# snapshot folders below the copy already on the branch is kept; any other conflict still fails the step, as before.
set -u
branch="$1"
merge=()
[ "${2:-}" = ours ] && merge=(-X ours)

mine=$(git rev-parse HEAD)

lost_rows() {      # rows this job added to a CSV record that are not in the pushed version (the refresh ledger only drives skip guards)
  local base f n lost=0
  base="$mine^"                                    # every caller makes one commit
  while IFS= read -r f; do
    n=$(git diff --no-color -U0 "$base" "$mine" -- "$f" | grep '^+' | grep -v '^+++' | cut -c2- | sort -u |
        comm -23 - <(git show "HEAD:$f" 2>/dev/null | sort -u) | wc -l)
    if [ "$n" -gt 0 ]; then
      echo "::error::$f: $n rows from this run were NOT saved, because another job changed the same lines first. The rest of the run was saved."
      lost=1
    fi
  done < <(git diff --name-only "$base" "$mine" -- '*.csv' ':!data/live/refresh/*')
  return $lost
}

resolve() {
  for _ in 1 2 3 4 5; do
    files=$(git diff --name-only --diff-filter=U)
    [ -n "$files" ] || return 0
    for f in $files; do
      case "$f" in
        data/live/injuries/*|data/live/novig_books/*|data/live/novig_quotes/*|data/live/depth/*|data/live/sim_replays/*)
          git checkout --ours -- "$f" && git add "$f" || return 1;;      # during a rebase, "ours" is the branch already pushed
        *) return 1;;
      esac
    done
    GIT_EDITOR=true git rebase --continue >/dev/null 2>&1 && return 0
  done
  return 1
}

for i in 1 2 3 4; do
  if ! git pull --rebase "${merge[@]}" origin "$branch"; then
    if ! resolve; then
      git rebase --abort 2>/dev/null
      sleep $((2**i))
      continue
    fi
  fi
  if git push origin "HEAD:$branch"; then
    [ ${#merge[@]} -eq 0 ] || lost_rows || exit 1
    exit 0
  fi
  sleep $((2**i))
done
echo "::error::nothing was pushed after 4 tries: this run's data is NOT saved"
exit 1

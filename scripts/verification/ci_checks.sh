#!/usr/bin/env bash
# Overlap independent checks with cache downloads on one Linux runner.
set -euo pipefail
: "${GITHUB_SHA:?}"
case "$1" in
  start)
    checks=$(cat)
    test -n "$checks"
    dir=$(mktemp -d "$RUNNER_TEMP/ci-$2.XXXXXXXX")
    # Acquire the lock before returning to Actions. The background shell
    # inherits the descriptor, so even a killed worker releases the lock.
    exec 9>"$dir/lock"
    flock 9
    (
      # The step output file is only valid until the launching step ends.
      unset GITHUB_OUTPUT
      bash -eo pipefail -c "$checks" || exit "$?"
      printf 'Check group %s passed in %ss\n' "$2" "$SECONDS"
      printf '%s %s\n' "$2" "$GITHUB_SHA" > "$dir/passed"
    ) </dev/null >"$dir/log" 2>&1 &
    printf 'dir=%s\n' "$dir" >> "$GITHUB_OUTPUT"
    ;;
  wait)
    dir=${3:?}
    test -f "$dir/lock"
    flock "$dir/lock" cat "$dir/log"
    # An interrupted worker, missing output or result for another check
    # must fail, including when the last command in the group succeeded.
    if [[ ! -f "$dir/passed" || $(<"$dir/passed") != "$2 $GITHUB_SHA" ]]; then
      printf 'Required %s checks did not pass for %s\n' "$2" "$GITHUB_SHA" >&2
      exit 1
    fi
    ;;
  *) exit 2 ;;
esac

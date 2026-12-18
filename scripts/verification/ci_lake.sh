#!/usr/bin/env bash
# Private launcher for the proofs and PR gates at one commit. Keep the
# locks beside this job's copy of the launcher, outside the checkout.
set -eu
lake=${CNLAW_CI_LAKE:?}
exec 8>"$0.lock"
if [[ $1 == env ]]; then
  # The callers run Lean on targets already checked by Lake.
  flock -s 8
else
  # One writer, including checks of the build traces. Readers can continue
  # while Lake validates an already up-to-date graph without compilation.
  exec 9>"$0.writer"
  flock -x 9
  status=0
  flock -n -x 8 || status=$?
  if (( status )); then
    # Only contention (flock's default exit 1) permits the read-only path.
    if (( status != 1 )); then exit "$status"; fi
    targets=()
    case "$1" in
      build) targets=("${@:2}") ;;
      exe) targets=("$2") ;;
      -q) if [[ $2 == query ]]; then targets=("${@:3}"); fi ;;
    esac
    if (( ${#targets[@]} )); then
      # Keep diagnostics from a cache miss out of machine-readable stdout.
      # Never run the executable or query twice. A real error stays fatal.
      if "$lake" --no-build --no-cache -q build "${targets[@]}" >"$0.check" 2>&1; then
        if [[ $1 == build ]]; then cat "$0.check"; exit 0; fi
        exec "$lake" --no-build --no-cache "$@"
      else
        status=$?
        if (( status != 3 )); then cat "$0.check" >&2; exit "$status"; fi
      fi
    fi
    # A missing or stale target requires exclusive access for the rebuild.
    flock -x 8
  fi
fi
exec "$lake" "$@"

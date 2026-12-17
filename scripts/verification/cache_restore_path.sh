#!/usr/bin/env bash
# Scope this PATH to cache restores. GNU tar passes -d to unzstd. On the
# Linux runners pzstd overlaps reading and writing even for existing archives.
set -eu
if [[ -x /usr/bin/pzstd && -x /usr/bin/unzstd ]]; then
  bin=$(mktemp -d "$RUNNER_TEMP/cache-tools.XXXXXXXX")
  cat > "$bin/unzstd" <<'DECODER'
#!/bin/sh
if [ "$#" -eq 1 ] && [ "$1" = -d ]; then
  exec /usr/bin/pzstd -d -p4
fi
# Keep the system decoder for options such as --long.
exec /usr/bin/unzstd "$@"
DECODER
  chmod 700 "$bin/unzstd"
  PATH="$bin:$PATH"
fi
printf 'path=%s\n' "$PATH"

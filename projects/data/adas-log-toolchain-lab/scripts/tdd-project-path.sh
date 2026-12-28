#!/usr/bin/env bash
set -eu

commit="${1:?commit is required}"
for path in projects/data/adas-log-toolchain-lab adas-log-toolchain-lab; do
  if git cat-file -e "$commit:$path" 2>/dev/null; then
    printf '%s\n' "$path"
    exit 0
  fi
done
exit 1

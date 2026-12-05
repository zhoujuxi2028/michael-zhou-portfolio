#!/usr/bin/env bash
# PR Gate decision (REQ-REPO-03).
# Usage: pr-gate-decision.sh <changes_result> <dvp_changed> <job>=<result> [...]
#   dvp_changed=true  -> every job must be success
#   dvp_changed=false -> jobs may be skipped (or success), never failure/cancelled
set -euo pipefail

if [ $# -lt 3 ]; then
  echo "usage: $0 <changes_result> <dvp_changed> <job>=<result> [...]" >&2
  exit 2
fi

changes_result=$1
dvp=$2
shift 2

echo "changes:     $changes_result"
echo "dvp_changed: ${dvp:-<empty>}"

if [ "$changes_result" != "success" ]; then
  echo "::error::change detection did not succeed ($changes_result)"
  exit 1
fi

case "$dvp" in
  true)  allowed='^success$' ;;
  false) allowed='^(success|skipped)$' ;;
  *)     echo "::error::invalid dvp_changed '$dvp'"; exit 1 ;;
esac

rc=0
for kv in "$@"; do
  job=${kv%%=*}
  result=${kv#*=}
  printf '%-15s %s\n' "$job" "$result"
  if ! [[ $result =~ $allowed ]]; then
    echo "::error::$job is '$result' (dvp_changed=$dvp)"
    rc=1
  fi
done

if [ "$rc" -eq 0 ]; then
  echo "✅ PR gate passed (dvp_changed=$dvp)"
fi
exit "$rc"

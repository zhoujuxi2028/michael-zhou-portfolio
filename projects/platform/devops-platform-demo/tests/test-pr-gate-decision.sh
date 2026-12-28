#!/usr/bin/env bash
# PR Gate decision truth table for REQ-REPO-03.
# Run: bash tests/test-pr-gate-decision.sh
set -euo pipefail

SCRIPT="$(cd "$(dirname "$0")/.." && pwd)/scripts/pr-gate-decision.sh"
passed=0
failed=0

# expect <description> <want-exit> <args...>
expect() {
  local desc=$1 want=$2 got=0
  shift 2
  bash "$SCRIPT" "$@" >/dev/null 2>&1 || got=$?
  if [ "$got" = "$want" ]; then
    echo "PASS $desc"; passed=$((passed + 1))
  else
    echo "FAIL $desc (exit $got, want $want)"; failed=$((failed + 1))
  fi
}

expect "dvp=true, all success -> pass"        0 success true  lint=success build=success
expect "dvp=true, one failure -> fail"        1 success true  lint=success build=failure
expect "dvp=true, one skipped -> fail"        1 success true  lint=success build=skipped
expect "dvp=true, one cancelled -> fail"      1 success true  lint=success build=cancelled
expect "dvp=false, all skipped -> pass"       0 success false lint=skipped build=skipped
expect "dvp=false, one failure -> fail"       1 success false lint=skipped build=failure
expect "changes failed -> fail"               1 failure true  lint=success
expect "changes skipped -> fail"              1 skipped ''    lint=skipped
expect "invalid dvp value -> fail"            1 success maybe lint=success
expect "missing job results -> usage error"   2 success true

echo "---"
echo "passed=$passed failed=$failed"
[ "$failed" -eq 0 ]

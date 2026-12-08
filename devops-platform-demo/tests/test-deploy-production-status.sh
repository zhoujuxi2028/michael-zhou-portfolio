#!/usr/bin/env bash
# Truth table for scripts/deploy-production-status.sh (REQ-DVP-020, Bug #12).
# Needs: jq. Run: bash tests/test-deploy-production-status.sh
set -euo pipefail

SCRIPT="$(cd "$(dirname "$0")/.." && pwd)/scripts/deploy-production-status.sh"
passed=0
failed=0

check() {  # check <description> <got> <want>
  if [ "$2" = "$3" ]; then
    echo "PASS $1"; passed=$((passed + 1))
  else
    echo "FAIL $1 (got '$2', want '$3')"; failed=$((failed + 1))
  fi
}

# status <result> [approvals-json] -> "<stdout>|rc=<exit code>"
status() {
  local out rc
  out=$(bash "$SCRIPT" "$1" <<<"${2:-[]}" 2>/dev/null) && rc=0 || rc=$?
  echo "$out|rc=$rc"
}

rejected='[{"state":"rejected","user":{"login":"alice"},"environments":[{"name":"production"}]}]'
approved='[{"state":"approved","user":{"login":"alice"},"environments":[{"name":"production"}]}]'
staging_rejected='[{"state":"rejected","user":{"login":"bob"},"environments":[{"name":"staging"}]}]'

check "success → success" "$(status success)" "success|rc=0"
check "skipped → skipped" "$(status skipped)" "skipped|rc=0"
check "cancelled → superseded" "$(status cancelled)" "superseded|rc=0"
check "failure + production rejected → rejected:<reviewer>" "$(status failure "$rejected")" "rejected:alice|rc=0"
check "failure + approved → failure" "$(status failure "$approved")" "failure|rc=0"
check "failure + no approvals → failure" "$(status failure '[]')" "failure|rc=0"
check "failure + only staging rejected → failure" "$(status failure "$staging_rejected")" "failure|rc=0"
check "failure + malformed approvals → failure (alert, never hide)" "$(status failure 'not-json')" "failure|rc=0"
check "unknown result → exit 2" "$(status bogus)" "|rc=2"

missing=$(bash "$SCRIPT" </dev/null >/dev/null 2>&1 && echo 0 || echo $?)
check "missing argument → exit 2" "$missing" "2"

echo "---"
echo "passed=$passed failed=$failed"
[ "$failed" -eq 0 ]

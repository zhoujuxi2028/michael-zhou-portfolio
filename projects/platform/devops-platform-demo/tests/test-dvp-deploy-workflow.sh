#!/usr/bin/env bash
# Structural assertions on .github/workflows/dvp-deploy.yml (REQ-DVP-020: Bug #11 approval backlog, Bug #12 rejection status).
# Needs docker (yq) ; actionlint local binary or docker image.
# Run: bash tests/test-dvp-deploy-workflow.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../../../.." && pwd)"
WF="$ROOT/.github/workflows/dvp-deploy.yml"
YQ_IMAGE="${YQ_IMAGE:-mikefarah/yq:4.54.3}"
ACTIONLINT_IMAGE="${ACTIONLINT_IMAGE:-rhysd/actionlint:1.7.12}"
passed=0
failed=0

yq() { docker run --rm -i "$YQ_IMAGE" "$1" <"$WF"; }

check() {  # check <description> <got> <want>
  if [ "$2" = "$3" ]; then
    echo "PASS $1"; passed=$((passed + 1))
  else
    echo "FAIL $1 (got '$2', want '$3')"; failed=$((failed + 1))
  fi
}

# Bug #11: a workflow-level serial group holds the queue while production waits for approval.
check "no workflow-level concurrency" "$(yq '.concurrency')" "null"
for j in deploy-staging smoke-test-staging; do
  check "$j serial staging group" "$(yq ".jobs[\"$j\"].concurrency.group")" "dvp-deploy-staging"
  check "$j never cancels in-flight staging" "$(yq ".jobs[\"$j\"].concurrency[\"cancel-in-progress\"]")" "false"
done
check "production has its own group" "$(yq '.jobs["deploy-production"].concurrency.group')" "dvp-deploy-production"
check "newer production approval supersedes older" \
  "$(yq '.jobs["deploy-production"].concurrency["cancel-in-progress"]')" "true"
check "production still gated by environment" "$(yq '.jobs["deploy-production"].environment.name')" "production"

# Bug #12: a reviewer rejection must not look like (or alert as) a deployment failure.
check "summary can read approvals" "$(yq '.jobs["deploy-summary"].permissions.actions')" "read"
check "summary uses status script" \
  "$(yq '.jobs["deploy-summary"].steps[].run' | grep -c 'scripts/deploy-production-status.sh')" "1"
check "summary exposes rejected output" "$(yq '.jobs["deploy-summary"].outputs.rejected | . != null')" "true"
check "notify-failure waits for summary" \
  "$(yq '[.jobs["notify-failure"].needs] | flatten | contains(["deploy-summary"])')" "true"
check "notify-failure skips rejections" \
  "$(yq '.jobs["notify-failure"].if' | grep -c "needs.deploy-summary.outputs.rejected != 'true'")" "1"

if command -v actionlint >/dev/null 2>&1; then
  lint_out=$(actionlint "$WF" 2>&1) && lint_rc=0 || lint_rc=$?
else
  lint_out=$(docker run --rm -v "$ROOT:/repo" -w /repo "$ACTIONLINT_IMAGE" -color=false \
    .github/workflows/dvp-deploy.yml 2>&1) && lint_rc=0 || lint_rc=$?
fi
[ "$lint_rc" -eq 0 ] || echo "$lint_out"
check "actionlint clean" "$lint_rc" "0"

echo "---"
echo "passed=$passed failed=$failed"
[ "$failed" -eq 0 ]

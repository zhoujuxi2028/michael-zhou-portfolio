#!/usr/bin/env bash
# Structural assertions on .github/workflows/dvp-pr.yml for REQ-REPO-03.
# Needs docker (yq) ; actionlint local binary or docker image.
# Run: bash tests/test-dvp-pr-workflow.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../../../.." && pwd)"
WF="$ROOT/.github/workflows/dvp-pr.yml"
YQ_IMAGE="${YQ_IMAGE:-mikefarah/yq:4.54.3}"
ACTIONLINT_IMAGE="${ACTIONLINT_IMAGE:-rhysd/actionlint:1.7.12}"
GATED_IF="needs.changes.outputs.dvp == 'true'"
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

check "no workflow-level paths filter" "$(yq '.on.pull_request.paths')" "null"
check "changes job exposes dvp output" "$(yq '.jobs.changes.outputs.dvp | . != null')" "true"

filters=$(yq '.jobs.changes.steps[] | select(.id == "filter") | .with.filters')
for p in "projects/platform/devops-platform-demo/**" ".github/workflows/dvp-*.yml" "README.md" "docs/REQUIREMENTS-INDEX.md"; do
  check "dvp filter includes $p" "$(grep -cF "'$p'" <<<"$filters")" "1"
done

all_jobs=$(yq '.jobs | keys | .[]')
gated_jobs=$(grep -vxE 'changes|pr-gate|push-metrics' <<<"$all_jobs")
for j in $gated_jobs; do
  check "$j needs changes" "$(yq "[.jobs[\"$j\"].needs] | flatten | contains([\"changes\"])")" "true"
  check "$j gated on dvp" "$(yq ".jobs[\"$j\"].if")" "$GATED_IF"
done

want_needs=$(grep -vxE 'pr-gate|push-metrics' <<<"$all_jobs" | sort | tr '\n' ' ')
got_needs=$(yq '[.jobs["pr-gate"].needs] | flatten | .[]' | sort | tr '\n' ' ')
check "pr-gate aggregates every job" "$got_needs" "$want_needs"
check "pr-gate always runs" "$(yq '.jobs["pr-gate"].if')" "always()"
check "pr-gate uses decision script" \
  "$(yq '.jobs["pr-gate"].steps[].run' | grep -c 'scripts/pr-gate-decision.sh')" "1"
check "push-metrics skipped when dvp=false" \
  "$(yq '.jobs["push-metrics"].if')" "always() && $GATED_IF"

if command -v actionlint >/dev/null 2>&1; then
  lint_out=$(actionlint "$WF" 2>&1) && lint_rc=0 || lint_rc=$?
else
  lint_out=$(docker run --rm -v "$ROOT:/repo" -w /repo "$ACTIONLINT_IMAGE" -color=false \
    .github/workflows/dvp-pr.yml 2>&1) && lint_rc=0 || lint_rc=$?
fi
[ "$lint_rc" -eq 0 ] || echo "$lint_out"
check "actionlint clean" "$lint_rc" "0"

echo "---"
echo "passed=$passed failed=$failed"
[ "$failed" -eq 0 ]

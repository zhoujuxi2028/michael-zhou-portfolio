#!/usr/bin/env bash
# Doc contract tests for REQ-DVP-014 — capability matrix + README sync.
# Run: bash tests/test-capability-matrix.sh
set -euo pipefail

DVP="$(cd "$(dirname "$0")/.." && pwd)"
ROOT="$(cd "$DVP/../../.." && pwd)"
MATRIX="$DVP/docs/CAPABILITY-MATRIX.md"
DVP_README="$DVP/README.md"
ROOT_README="$ROOT/README.md"
INDEX="$ROOT/docs/REQUIREMENTS-INDEX.md"
REQS="$DVP/docs/requirements/REQUIREMENTS.md"
passed=0
failed=0

check() { # check <description> <expected> <actual>
  if [ "$2" = "$3" ]; then
    echo "PASS $1"; passed=$((passed + 1))
  else
    echo "FAIL $1 (want '$2', got '$3')"; failed=$((failed + 1))
  fi
}

broken_links() { # broken_links <file> — relative markdown link targets that do not exist
  [ -f "$1" ] || { echo "missing:$1"; return; }
  local dir; dir="$(dirname "$1")"
  grep -oE '\]\([^)#[:space:]]+' "$1" | sed 's/^](//' | grep -vE '^(https?|mailto):' |
    while read -r target; do [ -e "$dir/$target" ] || echo "$target"; done | sort -u | paste -sd, -
}

section() { # section <file> <heading> — body of a markdown section up to the next heading of same or higher level
  awk -v h="$2" '$0 == h { on = 1; lvl = index($0, " "); next }
    on && /^#+ / && index($0, " ") <= lvl { exit } on' "$1"
}

has() { grep -qE "$2" "$1" 2>/dev/null && echo yes || echo no; }

# --- capability matrix ---
check "matrix exists" "yes" "$([ -f "$MATRIX" ] && echo yes || echo no)"
rows=$(grep -cE '^\| \*\*' "$MATRIX" 2>/dev/null || true)
check "matrix has >= 13 capability rows" "yes" "$([ "${rows:-0}" -ge 13 ] && echo yes || echo no)"
for kw in 'CI/CD' 'Terraform' 'Kubernetes' 'Dev Container' 'Prometheus' 'Loki' 'Elastic' 'Cypress' 'Trivy' \
          'Dependabot' 'External Secrets' 'RBAC' 'Kyverno' 'pg_dump' 'Postmortem'; do
  check "matrix mentions $kw" "yes" "$(has "$MATRIX" "$kw")"
done
check "matrix has known-limits section" "yes" "$(has "$MATRIX" '^## 已知边界')"
links=$(grep -oE '\]\([^)]+\)' "$MATRIX" 2>/dev/null | grep -cvE '\]\(https?:' || true)
check "matrix cites >= 20 evidence links" "yes" "$([ "${links:-0}" -ge 20 ] && echo yes || echo no)"

# --- links resolve ---
for f in "$MATRIX" "$DVP_README" "$ROOT_README"; do
  check "no broken relative links in ${f#"$ROOT"/}" "" "$(broken_links "$f")"
done

# --- README sync ---
check "DVP README links matrix" "yes" "$(has "$DVP_README" '\(docs/CAPABILITY-MATRIX\.md\)')"
check "root README links matrix" "yes" "$(has "$ROOT_README" '\(\./projects/platform/devops-platform-demo/docs/CAPABILITY-MATRIX\.md\)')"
followup=$(section "$DVP_README" '### Follow-up Work')
check "Follow-up no longer lists done Kyverno" "no" "$(grep -qi kyverno <<<"$followup" && echo yes || echo no)"
check "Follow-up no longer lists done Key Vault" "no" "$(grep -qi 'key vault' <<<"$followup" && echo yes || echo no)"
check "Follow-up no longer lists done REQ-DVP-015" "no" "$(grep -q 'REQ-DVP-015' <<<"$followup" && echo yes || echo no)"
check "matrix known limits no longer lists team routing" "no" "$(has "$MATRIX" '^\| 告警路由 \|')"
check "BUG-LIST records Bug #5" "yes" "$(has "$DVP/docs/fixes/BUG-LIST.md" '^## .*Bug #5')"
check "SECRETS-RBAC no longer lists routing TODO" "no" "$(has "$DVP/docs/guides/SECRETS-RBAC.md" '恢复按 team 路由')"
check "ALERT-RUNBOOK documents team routing" "yes" "$(has "$DVP/docs/guides/ALERT-RUNBOOK.md" 'slack-security')"
for f in docs/guides/ALERT-RUNBOOK.md docs/CAPABILITY-MATRIX.md docs/fixes/BUG-LIST.md CLAUDE.md; do
  check "$f mentions simulated delivery test" "yes" "$(has "$DVP/$f" 'test-alertmanager-delivery\.sh')"
done
check "matrix has a network security capability row" "yes" "$(has "$MATRIX" '^\| \*\*网络安全 / 防火墙即代码\*\* \|')"
check "matrix links NETWORK-SECURITY guide" "yes" "$(has "$MATRIX" '\(guides/NETWORK-SECURITY\.md\)')"
check "known limits no longer says NetworkPolicy only" "no" "$(has "$MATRIX" '仅 K8s NetworkPolicy')"
check "NETWORK-SECURITY guide maps AWS SG to Azure NSG" "yes" "$(has "$DVP/docs/guides/NETWORK-SECURITY.md" 'Application Security Group')"
check "CLAUDE.md lists network LocalStack test" "yes" "$(has "$DVP/CLAUDE.md" 'test-network-localstack\.sh')"
check "matrix logging row cites the Elastic demo" "yes" "$(has "$MATRIX" '\(guides/ELASTIC-DEMO\.md\)')"
check "ELASTIC-DEMO guide documents the stack test" "yes" "$(has "$DVP/docs/guides/ELASTIC-DEMO.md" 'test-elastic-stack\.sh')"
check "Loki vs Elastic doc has measured Elastic section" "yes" "$(has "$DVP/docs/guides/LOGGING-LOKI-VS-ELASTIC.md" '^### §4b Elastic 实测')"
check "Loki vs Elastic §4 rows point to §4b" "6" "$(grep -c '未在同一数据集实测，见 §4b' "$DVP/docs/guides/LOGGING-LOKI-VS-ELASTIC.md" || true)"
check "CLAUDE.md lists Elastic stack test" "yes" "$(has "$DVP/CLAUDE.md" 'test-elastic-stack\.sh')"
check "matrix known limits states real Slack delivery is unverified" "yes" "$(has "$MATRIX" '^\| Slack 投递 \|')"
# shellcheck disable=SC2016 # literal backticks
check "REQ-DVP-015 done in index" "yes" "$(has "$INDEX" '^\| `REQ-DVP-015` .*\| ✅ \|$')"
caps=$(section "$DVP_README" '### Implemented Capabilities')
for kw in 'Kyverno' 'External Secrets' 'Dependabot' 'pg_dump'; do
  check "Implemented Capabilities mentions $kw" "yes" "$(grep -q "$kw" <<<"$caps" && echo yes || echo no)"
done

# --- requirements registry ---
for id in REQ-DVP-014 REQ-DVP-015 REQ-DVP-016 REQ-DVP-017; do
  check "index registers $id" "yes" "$(has "$INDEX" "^\| \`$id\`")"
  check "DVP REQUIREMENTS registers $id" "yes" "$(has "$REQS" "^\| \`$id\`")"
done
# shellcheck disable=SC2016 # backticks are literal markdown
n_rows=$(grep -cE '^\| `REQ-DVP-[0-9]+`' "$INDEX")
# shellcheck disable=SC2016
n_stat=$(grep -E '^\| `DVP` ' "$INDEX" | awk -F'|' '{ gsub(/ /, "", $4); print $4 }')
check "index DVP count matches rows" "$n_rows" "$n_stat"
# total row = sum of per-project counts (stats table rows between header and **合计**)
# shellcheck disable=SC2016
n_sum=$(awk -F'|' '/^\| `[A-Z]+` /{ gsub(/ /, "", $4); s += $4 } END { print s }' "$INDEX")
n_total=$(grep -E '^\| \*\*合计\*\*' "$INDEX" | grep -oE '[0-9]+')
check "index total equals sum of project counts" "$n_sum" "$n_total"

# --- no employer-specific content in the public repo ---
# pattern is base64-encoded so the employer name never appears in plain text
leak_re=$(printf '%s' 'RFNWfDEyODE4MQ==' | base64 -d)
leaks=$(git -C "$ROOT" grep -liwE "$leak_re" -- . ':!**/node_modules/**' || true)
check "no employer-specific references tracked" "" "$(paste -sd, - <<<"$leaks")"

echo "---"
echo "passed=$passed failed=$failed"
[ "$failed" -eq 0 ]

#!/usr/bin/env bash
# Alertmanager team routing tests for REQ-DVP-015 (#112) — amtool + yq via docker.
# Run: bash tests/test-alertmanager-routes.sh   (AM_IMAGE / YQ_IMAGE override the images)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VALUES="$ROOT/monitoring/prometheus-values.yaml"
RULES_DIR="$ROOT/monitoring/alertrules"
AM_IMAGE="${AM_IMAGE:-prom/alertmanager:v0.35.1}"
YQ_IMAGE="${YQ_IMAGE:-mikefarah/yq:4.54.3}"
TEAMS="qa infra platform security"
passed=0
failed=0

check() { # check <description> <expected> <actual>
  if [ "$2" = "$3" ]; then
    echo "PASS $1"; passed=$((passed + 1))
  else
    echo "FAIL $1 (want '$2', got '$3')"; failed=$((failed + 1))
  fi
}

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

yq() { docker run --rm -i "$YQ_IMAGE" --yaml-fix-merge-anchor-to-spec=true "$@" <"$VALUES"; }
amtool() {
  docker run --rm --user "$(id -u):$(id -g)" -v "$tmp:/w:ro" -w /w --entrypoint amtool "$AM_IMAGE" "$@"
}
route() { amtool config routes test --config.file=am.yml "$@" 2>&1 | tr -d '\r'; }

yq 'explode(.) | .alertmanager.config' >"$tmp/am.yml"

check "config passes amtool check-config" "ok" \
  "$(amtool check-config am.yml >/dev/null 2>&1 && echo ok || echo invalid)"

for team in $TEAMS; do
  for sev in critical warning; do
    check "team=$team severity=$sev -> slack-$team" "slack-$team" "$(route team="$team" severity="$sev")"
  done
done
check "unknown team falls back to slack-default" "slack-default" "$(route team=unknown severity=critical)"
check "missing team label falls back to slack-default" "slack-default" "$(route severity=warning)"

# Drift guard: every team label used by alert rules must have its own route.
rule_teams=$(grep -hoE '^[[:space:]]+team:[[:space:]]+[a-z0-9_-]+' "$RULES_DIR"/*.yaml | awk '{print $2}' | sort -u)
check "alert rules use at least one team label" "yes" "$([ -n "$rule_teams" ] && echo yes || echo no)"
for team in $rule_teams; do
  check "rule team '$team' is routed (not default)" "slack-$team" "$(route team="$team" severity=warning)"
done

for team in $TEAMS; do
  sel=".alertmanager.config.route.routes[] | select(.matchers[0] == \"team=\\\"$team\\\"\") | .routes[] | select(.matchers[0] == \"severity=\\\"critical\\\"\")"
  check "team=$team critical group_wait 10s" "10s" "$(yq "$sel | .group_wait")"
  check "team=$team critical repeat_interval 1h" "1h" "$(yq "$sel | .repeat_interval")"
done

channels=$(yq '.alertmanager.config.receivers[].slack_configs[0].channel')
check "5 receivers" "5" "$(grep -c . <<<"$channels")"
check "receiver channels are unique" "" "$(sort <<<"$channels" | uniq -d | paste -sd, -)"

echo "---"
echo "passed=$passed failed=$failed"
[ "$failed" -eq 0 ]

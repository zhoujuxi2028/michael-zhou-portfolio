#!/usr/bin/env bash
# Simulated Slack delivery test for REQ-DVP-015 — real Alertmanager + mock webhook sink (docker).
# Run: bash tests/test-alertmanager-delivery.sh   (VALUES / AM_IMAGE / YQ_IMAGE / PY_IMAGE override)
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
VALUES="${VALUES:-$ROOT/monitoring/prometheus-values.yaml}"
SINK="$ROOT/tests/fixtures/slack-sink.py"
AM_IMAGE="${AM_IMAGE:-prom/alertmanager:v0.35.1}"
YQ_IMAGE="${YQ_IMAGE:-mikefarah/yq:4.54.3}"
PY_IMAGE="${PY_IMAGE:-python:3.13-alpine}"
passed=0
failed=0

check() { # check <description> <expected> <actual>
  if [ "$2" = "$3" ]; then
    echo "PASS $1"; passed=$((passed + 1))
  else
    echo "FAIL $1 (want '$2', got '$3')"; failed=$((failed + 1))
  fi
}

[ -f "$SINK" ] || { echo "FAIL mock Slack sink missing: ${SINK#"$ROOT"/}"; exit 1; }

id="am-delivery-$$"
tmp=$(mktemp -d)
mkdir -p "$tmp/out" && chmod 777 "$tmp/out"
cleanup() {
  docker rm -f "$id-am" "$id-sink" >/dev/null 2>&1 || true
  docker network rm "$id" >/dev/null 2>&1 || true
  rm -rf "$tmp"
}
trap cleanup EXIT

# Test copy only: point the webhook at the sink and shorten grouping timers.
# Receivers, channels and the route tree stay exactly as in prometheus-values.yaml.
docker run --rm -i "$YQ_IMAGE" --yaml-fix-merge-anchor-to-spec=true '
  explode(.) | .alertmanager.config
  | .global.slack_api_url_file = "/w/url"
  | (.. | select(tag == "!!map" and has("group_wait"))).group_wait = "1s"
  | .route.group_interval = "1s"' <"$VALUES" >"$tmp/am.yml"
printf 'http://%s-sink:8080/\n' "$id" >"$tmp/url"

docker network create "$id" >/dev/null
docker run -d --name "$id-sink" --network "$id" -v "$SINK:/sink.py:ro" -v "$tmp/out:/out" \
  "$PY_IMAGE" python /sink.py >/dev/null
# --user: mktemp dirs are 0700 on Linux; the image default user (nobody) cannot read them
docker run -d --name "$id-am" --network "$id" --user "$(id -u):$(id -g)" -v "$tmp:/w:ro" "$AM_IMAGE" \
  --config.file=/w/am.yml --storage.path=/tmp/am >/dev/null

am_ready=no
for _ in $(seq 1 30); do
  if docker exec "$id-am" amtool --alertmanager.url=http://localhost:9093 alert query >/dev/null 2>&1; then
    am_ready=yes; break
  fi
  sleep 1
done
check "alertmanager starts with the extracted config" "yes" "$am_ready"
[ "$am_ready" = yes ] || { docker logs "$id-am" 2>&1 | tail -20; exit 1; }

# alertname|team|severity|expected channel
cases="DeliveryQa|qa|warning|#qa-alerts
DeliveryQaCritical|qa|critical|#qa-alerts
DeliveryInfra|infra|warning|#infra-alerts
DeliveryPlatform|platform|warning|#platform-alerts
DeliverySecurity|security|critical|#security-alerts
DeliveryUnknown|unknown|warning|#alerts"

while IFS='|' read -r name team sev _; do
  docker exec "$id-am" amtool --alertmanager.url=http://localhost:9093 alert add \
    "alertname=$name" "team=$team" "severity=$sev" project=qa-portfolio \
    --annotation=summary="$name" >/dev/null
done <<<"$cases"

want=$(grep -c . <<<"$cases")
got=0
for _ in $(seq 1 60); do
  got=$(cat "$tmp/out/requests.jsonl" 2>/dev/null | grep -c . || true)
  [ "$got" -ge "$want" ] && break
  sleep 1
done
check "sink received one Slack request per alert" "$want" "$got"

# One line per request: <alertname> <channel> <firing?> <team in text?>
summary=$(docker run --rm -i "$PY_IMAGE" python -c '
import json, re, sys
for line in sys.stdin:
    p = json.loads(line); a = p["attachments"][0]
    name = a["title"].split()[-1]
    team = re.search(r"\*Team:\* (\S+)", a.get("text", ""))
    print(name, p.get("channel", ""), "[FIRING]" in a["title"], team.group(1) if team else "-")
' <"$tmp/out/requests.jsonl" 2>/dev/null || true)

while IFS='|' read -r name team _ channel; do
  line=$(awk -v n="$name" '$1 == n' <<<"$summary")
  check "$name delivered to $channel" "$channel" "$(awk '{ print $2 }' <<<"$line")"
  check "$name message is FIRING with team=$team" "True $team" "$(awk '{ print $3, $4 }' <<<"$line")"
done <<<"$cases"

echo "---"
echo "passed=$passed failed=$failed"
[ "$failed" -eq 0 ]

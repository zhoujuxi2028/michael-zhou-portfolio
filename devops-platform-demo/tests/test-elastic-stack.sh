#!/usr/bin/env bash
# REQ-DVP-016 — Elasticsearch + Filebeat minimal demo: ship a fixed newman log fixture and query it.
# Run: bash tests/test-elastic-stack.sh   (needs docker; ~1–2 min, ES needs ~1 GB RAM)
# Isolated: own compose project, random host port, temp log dir, `down -v` on exit.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
COMPOSE="$ROOT/docker-compose.elastic.yml"
FIXTURE="$ROOT/elastic/fixtures/newman-sample.ndjson"
passed=0
failed=0

check() { # check <description> <expected> <actual>
  if [ "$2" = "$3" ]; then
    echo "PASS $1"; passed=$((passed + 1))
  else
    echo "FAIL $1 (want '$2', got '$3')"; failed=$((failed + 1))
  fi
}

for f in "$COMPOSE" "$FIXTURE"; do
  [ -f "$f" ] || { echo "FAIL missing ${f#"$ROOT"/}"; exit 1; }
done

project="es-test-$$"
logs=$(mktemp -d)
cp "$FIXTURE" "$logs/"
chmod -R a+rX "$logs"
export LOG_DIR="$logs" ES_PORT="" # empty -> random host port, avoids clashing with a local 9200
dc() { docker compose -p "$project" -f "$COMPOSE" "$@"; }
cleanup() { dc down -v --remove-orphans >/dev/null 2>&1 || true; rm -rf "$logs"; }
trap cleanup EXIT

es() { dc exec -T elasticsearch curl -s "http://localhost:9200$1" "${@:2}"; }
jq_py() { python3 -c "import json,sys; d=json.load(sys.stdin); print($1)"; }

dc up -d elasticsearch filebeat >/dev/null 2>&1 || { dc logs --tail 30; exit 1; }

health=none
for _ in $(seq 1 90); do
  health=$(es /_cluster/health 2>/dev/null | jq_py 'd["status"]' 2>/dev/null || echo none)
  case "$health" in green|yellow) break ;; esac
  sleep 2
done
check "cluster health is green or yellow" "ok" "$(case "$health" in green|yellow) echo ok ;; *) echo "$health" ;; esac)"
[ "$health" = green ] || [ "$health" = yellow ] || { dc logs --tail 30 elasticsearch; exit 1; }

want=$(grep -c . "$FIXTURE")
got=0
for _ in $(seq 1 60); do
  got=$(es '/filebeat-*/_count' 2>/dev/null | jq_py 'd.get("count", 0)' 2>/dev/null || echo 0)
  [ "$got" -ge "$want" ] && break
  sleep 2
done
check "all fixture lines indexed" "$want" "$got"
[ "$got" -ge "$want" ] || { dc logs --tail 30 filebeat; exit 1; }

q() { es '/filebeat-*/_search?size=0' -H 'Content-Type: application/json' -d "$1"; }

want_errors=$(python3 -c "import json,sys; print(sum(json.loads(l)['response']['status'] >= 400 for l in open(sys.argv[1]) if l.strip()))" "$FIXTURE")
check "range query: status >= 400" "$want_errors" \
  "$(q '{"track_total_hits":true,"query":{"range":{"response.status":{"gte":400}}}}' | jq_py 'd["hits"]["total"]["value"]')"

check "term query on added field service=newman" "$want" \
  "$(q '{"track_total_hits":true,"query":{"term":{"service":"newman"}}}' | jq_py 'd["hits"]["total"]["value"]')"

want_max=$(python3 -c "import json,sys; print(max(json.loads(l)['response']['time_ms'] for l in open(sys.argv[1]) if l.strip()))" "$FIXTURE")
check "max aggregation on response.time_ms" "$want_max" \
  "$(q '{"aggs":{"slowest":{"max":{"field":"response.time_ms"}}}}' | jq_py 'int(d["aggregations"]["slowest"]["value"])')"

check "per-status terms aggregation has 404 bucket" "yes" \
  "$(q '{"aggs":{"by_status":{"terms":{"field":"response.status"}}}}' | jq_py '"yes" if any(b["key"] == 404 for b in d["aggregations"]["by_status"]["buckets"]) else "no"')"

check "data stream is managed by an ILM policy" "filebeat" \
  "$(es '/_data_stream/filebeat-*' | jq_py 'd["data_streams"][0].get("ilm_policy", "none")')"

echo "---"
echo "passed=$passed failed=$failed"
[ "$failed" -eq 0 ]

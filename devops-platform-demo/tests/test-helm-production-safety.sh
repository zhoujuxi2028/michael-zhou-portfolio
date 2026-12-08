#!/usr/bin/env bash
# Helm render semantics for production safety
# (REQ-DVP-018: Bug #7 NetworkPolicy, Bug #8 HPA replicas; REQ-DVP-019: Bug #9 optional PVC/NOTES, Bug #10 RWX guard).
# Needs: helm, jq, docker (yq). Run: bash tests/test-helm-production-safety.sh
set -euo pipefail

CHART="$(cd "$(dirname "$0")/../helm/qa-portfolio" && pwd)"
YQ_IMAGE="${YQ_IMAGE:-mikefarah/yq:4.54.3}"
passed=0
failed=0

# render_json [helm args...] -> JSON array of every rendered manifest
render_json() {
  helm template qa-portfolio "$CHART" --namespace qa-portfolio "$@" \
    | docker run --rm -i "$YQ_IMAGE" ea -o=json -I=0 '[.]'
}
# q <json-array> <jq-expr>
q() { jq -r "$2" <<<"$1"; }

check() {  # check <description> <got> <want>
  if [ "$2" = "$3" ]; then
    echo "PASS $1"; passed=$((passed + 1))
  else
    echo "FAIL $1 (got '$2', want '$3')"; failed=$((failed + 1))
  fi
}

prod=$(render_json -f "$CHART/values-production.yaml")
default=$(render_json)
netpol_no_ns=$(render_json --set networkPolicy.enabled=true)

NP='.[] | select(.kind == "NetworkPolicy")'
DEP='.[] | select(.kind == "Deployment")'
HPA='.[] | select(.kind == "HorizontalPodAutoscaler")'
PDB='.[] | select(.kind == "PodDisruptionBudget")'

# Bug #7: an ingress rule without `from` admits every source on its ports.
check "prod NetworkPolicy rendered" "$(q "$prod" "[$NP] | length")" "1"
check "prod every ingress rule has from" "$(q "$prod" "$NP | [.spec.ingress[] | has(\"from\")] | all")" "true"
check "prod ingress only from ingress-nginx" \
  "$(q "$prod" "[$NP | .spec.ingress[].from[]?.namespaceSelector.matchLabels[\"kubernetes.io/metadata.name\"]] | join(\",\")")" \
  "ingress-nginx"
check "empty allowFromNamespaces keeps Ingress policyType" \
  "$(q "$netpol_no_ns" "$NP | .spec.policyTypes | index(\"Ingress\") != null")" "true"
check "empty allowFromNamespaces denies all ingress" \
  "$(q "$netpol_no_ns" "$NP | (.spec.ingress // []) | length")" "0"
check "no NetworkPolicy by default" "$(q "$default" "[$NP] | length")" "0"

# Bug #8: a fixed spec.replicas fights the HPA on every upgrade / ArgoCD sync.
check "prod HPA rendered (min 2)" "$(q "$prod" "$HPA | .spec.minReplicas")" "2"
check "prod Deployment leaves replicas to HPA" "$(q "$prod" "$DEP | .spec | has(\"replicas\")")" "false"
check "default Deployment replicas = replicaCount" "$(q "$default" "$DEP | .spec.replicas")" "1"
check "prod PDB minAvailable < HPA minReplicas" \
  "$(q "$prod" "([$PDB | .spec.minAvailable][0]) < ([$HPA | .spec.minReplicas][0])")" "true"

# Bug #9: disabled Cypress must not leave an unconsumed PVC (WaitForFirstConsumer → Pending → helm --wait fails).
PVC_CACHE='[.[] | select(.kind == "PersistentVolumeClaim" and (.metadata.name | endswith("-cypress-cache")))] | length'
no_cypress=$(render_json --set cypress.enabled=false)
check "default renders cypress-cache PVC" "$(q "$default" "$PVC_CACHE")" "1"
check "cypress disabled → no cypress-cache PVC" "$(q "$no_cypress" "$PVC_CACHE")" "0"

# notes [helm args...] -> rendered NOTES.txt without a cluster.
# helm template never prints NOTES, and Helm 3.14 `install --dry-run=client` still dials the API server,
# so render a temp chart copy where NOTES.txt is wrapped in a ConfigMap block scalar.
NOTES_CHART="$(mktemp -d)/chart"
trap 'rm -rf "$(dirname "$NOTES_CHART")"' EXIT
cp -R "$CHART" "$NOTES_CHART"
{
  printf 'apiVersion: v1\nkind: ConfigMap\nmetadata:\n  name: notes\ndata:\n  notes: |\n'
  sed 's/^/    /' "$CHART/templates/NOTES.txt"
} >"$NOTES_CHART/templates/zz-notes.yaml"
notes() {
  helm template qa-portfolio "$NOTES_CHART" --namespace qa-portfolio \
    --show-only templates/zz-notes.yaml "$@" | docker run --rm -i "$YQ_IMAGE" '.data.notes'
}
# Guard against vacuous passes: each variant must actually render the NOTES header.
notes_default=$(notes)
notes_no_cypress=$(notes --set cypress.enabled=false)
notes_no_newman=$(notes --set newman.enabled=false)
for v in notes_default notes_no_cypress notes_no_newman; do
  check "$v rendered" "$(grep -c 'QA Portfolio has been deployed' <<<"${!v}" || true)" "1"
done
check "default NOTES mention Cypress" "$(grep -ci cypress <<<"$notes_default" || true)" "3"
check "cypress disabled → NOTES omit Cypress" "$(grep -ci cypress <<<"$notes_no_cypress" || true)" "0"
check "newman disabled → NOTES omit Newman" "$(grep -ci newman <<<"$notes_no_newman" || true)" "0"

# Bug #10: replicas spread across nodes need RWX; RWO pins every replica to the PV's node.
PVC_RESULTS='.[] | select(.kind == "PersistentVolumeClaim" and (.metadata.name | endswith("-test-results")))'
MODES="$PVC_RESULTS | .spec.accessModes | join(\",\")"
check "prod test-results is ReadWriteMany" "$(q "$prod" "$MODES")" "ReadWriteMany"
check "default test-results stays ReadWriteOnce" "$(q "$default" "$MODES")" "ReadWriteOnce"
check "default PVC has no storageClassName" "$(q "$default" "$PVC_RESULTS | .spec | has(\"storageClassName\")")" "false"
check "storageClassName rendered when set" \
  "$(q "$(render_json --set storage.testResults.storageClassName=nfs)" "$PVC_RESULTS | .spec.storageClassName")" "nfs"

# render_err [helm args...] -> stderr of a render that must fail ("" if it unexpectedly succeeds)
render_err() {
  local out
  if out=$(helm template qa-portfolio "$CHART" --namespace qa-portfolio "$@" 2>&1 >/dev/null); then
    echo ""
  else
    echo "$out"
  fi
}
check "HPA + RWO rejected at render" "$(render_err --set autoscaling.enabled=true | grep -c ReadWriteMany || true)" "1"
check "replicaCount 2 + RWO rejected at render" "$(render_err --set replicaCount=2 | grep -c ReadWriteMany || true)" "1"
local_k3d=$(render_json -f "$CHART/values-production.yaml" \
  --set autoscaling.enabled=false --set podDisruptionBudget.enabled=false --set storage.testResults.accessMode=ReadWriteOnce)
check "local k3d override (prod, HPA off, RWO) renders" "$(q "$local_k3d" "$MODES")" "ReadWriteOnce"

echo "---"
echo "passed=$passed failed=$failed"
[ "$failed" -eq 0 ]

#!/usr/bin/env bash
# Helm render semantics for production safety (REQ-DVP-018: Bug #7 NetworkPolicy, Bug #8 HPA replicas).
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

echo "---"
echo "passed=$passed failed=$failed"
[ "$failed" -eq 0 ]

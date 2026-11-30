#!/usr/bin/env bash
# REQ-DVP-017 — apply network.tf to an isolated LocalStack and read the rules back via the EC2 API.
# Run: bash tests/test-network-localstack.sh   (needs docker; TF_IMAGE / LS_IMAGE override; not in CI)
# Isolated: own docker network, no host port, temp state — does not touch other LocalStack instances.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TF_IMAGE="${TF_IMAGE:-hashicorp/terraform:1.7.5}"
LS_IMAGE="${LS_IMAGE:-localstack/localstack:3.8.0}"
TF_PLUGIN_CACHE="${TF_PLUGIN_CACHE:-/tmp/tfcache}"
passed=0
failed=0

check() { # check <description> <expected> <actual>
  if [ "$2" = "$3" ]; then
    echo "PASS $1"; passed=$((passed + 1))
  else
    echo "FAIL $1 (want '$2', got '$3')"; failed=$((failed + 1))
  fi
}

id="net-test-$$"
data=$(mktemp -d)
mkdir -p "$TF_PLUGIN_CACHE"
cleanup() {
  docker rm -f "$id-ls" >/dev/null 2>&1 || true
  docker network rm "$id" >/dev/null 2>&1 || true
  rm -rf "$data"
}
trap cleanup EXIT

# Host proxies injected by the container runtime can break registry downloads; go direct.
tf() {
  docker run --rm --network "$id" --user "$(id -u):$(id -g)" \
    -e HOME=/tmp -e TF_DATA_DIR=/data/.tf -e TF_PLUGIN_CACHE_DIR=/cache -e TF_IN_AUTOMATION=1 \
    -e HTTPS_PROXY= -e https_proxy= -e HTTP_PROXY= -e http_proxy= \
    -e AWS_ACCESS_KEY_ID=test -e AWS_SECRET_ACCESS_KEY=test -e AWS_DEFAULT_REGION=us-east-1 \
    -v "$data/src:/w" -v "$data:/data" -v "$TF_PLUGIN_CACHE:/cache" -w /w \
    "$TF_IMAGE" "$@"
}
aws() { docker exec "$id-ls" awslocal ec2 "$@" --output json; }
py() { docker exec -i "$id-ls" python3 -c "$1"; }

# Work on a copy with a local-backend override so the repo's S3 backend is untouched.
mkdir -p "$data/src"
(cd "$ROOT/terraform" && tar --exclude=.terraform --exclude='*.tfstate*' -cf - .) | tar -xf - -C "$data/src"
cat >"$data/src/backend_override.tf" <<'TF'
terraform {
  backend "local" {
    path = "/data/net.tfstate"
  }
}
TF

docker network create "$id" >/dev/null
docker run -d --name "$id-ls" --network "$id" --network-alias localstack -e SERVICES=ec2 "$LS_IMAGE" >/dev/null

ready=no
for _ in $(seq 1 60); do
  if docker exec "$id-ls" curl -sf http://localhost:4566/_localstack/health 2>/dev/null | grep -q '"ec2": "\(available\|running\)"'; then
    ready=yes; break
  fi
  sleep 2
done
check "LocalStack EC2 ready" "yes" "$ready"
[ "$ready" = yes ] || { docker logs "$id-ls" 2>&1 | tail -20; exit 1; }

targets=()
for r in aws_vpc.main aws_subnet.public aws_subnet.private \
  aws_security_group.web aws_security_group.app aws_security_group.db \
  aws_vpc_security_group_ingress_rule.web_https aws_vpc_security_group_egress_rule.web_to_app \
  aws_vpc_security_group_ingress_rule.app_from_web aws_vpc_security_group_egress_rule.app_to_db \
  aws_vpc_security_group_ingress_rule.db_from_app aws_network_acl.private \
  aws_network_acl_rule.private_in_app aws_network_acl_rule.private_in_ephemeral \
  aws_network_acl_rule.private_out_ephemeral aws_network_acl_rule.private_in_deny_all \
  aws_network_acl_rule.private_out_deny_all; do
  targets+=("-target=$r")
done

tf init -input=false -no-color >"$data/init.log" 2>&1 || { tail -20 "$data/init.log"; exit 1; }
apply_ok=no
if tf apply -auto-approve -input=false -no-color \
  -var-file=environments/dev.tfvars -var=localstack_endpoint=http://localstack:4566 \
  "${targets[@]}" >"$data/apply.log" 2>&1; then
  apply_ok=yes
fi
check "terraform apply (network targets) succeeds on LocalStack" "yes" "$apply_ok"
[ "$apply_ok" = yes ] || { tail -30 "$data/apply.log"; exit 1; }

sgs=$(aws describe-security-groups --filters Name=group-name,Values=portfolio-dev-web,portfolio-dev-app,portfolio-dev-db)
summary=$(py '
import json, sys
groups = {g["GroupName"].split("-")[-1]: g for g in json.load(sys.stdin)["SecurityGroups"]}
ids = {g["GroupId"]: n for n, g in groups.items()}
def perms(g, key):
    out = []
    for p in g.get(key, []):
        srcs = [r["CidrIp"] for r in p.get("IpRanges", [])] + [ids.get(u["GroupId"], u["GroupId"]) for u in p.get("UserIdGroupPairs", [])]
        out.append("%s/%s-%s<%s>" % (p.get("IpProtocol"), p.get("FromPort"), p.get("ToPort"), ",".join(sorted(srcs))))
    return ";".join(sorted(out)) or "none"
for n in ("web", "app", "db"):
    g = groups.get(n)
    print(n, perms(g, "IpPermissions") if g else "missing", perms(g, "IpPermissionsEgress") if g else "missing")
' <<<"$sgs")

field() { awk -v n="$1" -v c="$2" '$1 == n { print $c }' <<<"$summary"; }
check "web ingress: only tcp/443 from allowed CIDR" "tcp/443-443<203.0.113.0/24>" "$(field web 2)"
check "web egress: only tcp/8080 to app SG" "tcp/8080-8080<app>" "$(field web 3)"
check "app ingress: only tcp/8080 from web SG" "tcp/8080-8080<web>" "$(field app 2)"
check "app egress: only tcp/5432 to db SG" "tcp/5432-5432<db>" "$(field app 3)"
check "db ingress: only tcp/5432 from app SG" "tcp/5432-5432<app>" "$(field db 2)"
check "db egress: none (default allow-all removed)" "none" "$(field db 3)"
check "no SG rule open to 0.0.0.0/0" "0" "$(grep -c '0\.0\.0\.0/0' <<<"$summary" || true)"

nacl=$(aws describe-network-acls --filters Name=tag:Name,Values=portfolio-dev-private-nacl)
entries=$(py '
import json, sys
acls = json.load(sys.stdin)["NetworkAcls"]
for e in sorted(acls[0]["Entries"] if acls else [], key=lambda e: (e["Egress"], e["RuleNumber"])):
    pr = e.get("PortRange", {})
    print("%s %s %s %s %s %s-%s" % ("out" if e["Egress"] else "in", e["RuleNumber"], e["RuleAction"], e["Protocol"], e["CidrBlock"], pr.get("From", "*"), pr.get("To", "*")))
' <<<"$nacl")
has() { grep -qxF "$1" <<<"$entries" && echo yes || echo no; }
# protocol -1 has no port range on AWS; LocalStack reports 0-0
check "NACL in 100 allow tcp 8080 from VPC" "yes" "$(has 'in 100 allow 6 10.20.0.0/16 8080-8080')"
check "NACL in 110 allow tcp ephemeral from VPC" "yes" "$(has 'in 110 allow 6 10.20.0.0/16 1024-65535')"
check "NACL out 100 allow tcp ephemeral to VPC" "yes" "$(has 'out 100 allow 6 10.20.0.0/16 1024-65535')"
check "NACL in 32766 deny all" "yes" "$(grep -qxE 'in 32766 deny -1 0\.0\.0\.0/0 (\*-\*|0-0)' <<<"$entries" && echo yes || echo no)"
check "NACL out 32766 deny all" "yes" "$(grep -qxE 'out 32766 deny -1 0\.0\.0\.0/0 (\*-\*|0-0)' <<<"$entries" && echo yes || echo no)"
check "NACL has no allow rule with protocol -1" "0" "$(grep -cE ' allow -1 ' <<<"$entries" || true)"
[ "$failed" -eq 0 ] || while IFS= read -r e; do echo "  nacl entry: $e"; done <<<"$entries"

echo "---"
echo "passed=$passed failed=$failed"
[ "$failed" -eq 0 ]

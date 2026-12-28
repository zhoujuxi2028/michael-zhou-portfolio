#!/usr/bin/env bash
# Tests for scripts/update-node-version.sh — linked Node version sync.
# Run: bash tests/test-node-version-sync.sh
set -euo pipefail

DVP="$(cd "$(dirname "$0")/.." && pwd)"
SCRIPT="$DVP/scripts/update-node-version.sh"
TMP_ROOT="$(mktemp -d)"
trap 'rm -rf "$TMP_ROOT"' EXIT

passed=0
failed=0
check() { # check <description> <expected> <actual>
  if [ "$2" = "$3" ]; then
    echo "PASS $1"; passed=$((passed + 1))
  else
    echo "FAIL $1 (want '$2', got '$3')"; failed=$((failed + 1))
  fi
}
has() { grep -qE "$2" "$1" 2>/dev/null && echo yes || echo no; }

make_root() {
  local d="$TMP_ROOT/$1"
  mkdir -p "$d/.devcontainer" "$d/security"
  cp "$DVP/Dockerfile.newman" "$d/Dockerfile.newman"
  cp "$DVP/.nvmrc" "$d/.nvmrc"
  cp "$DVP/.devcontainer/versions.env" "$d/.devcontainer/versions.env"
  cp "$DVP/.devcontainer/devcontainer.json" "$d/.devcontainer/devcontainer.json"
  cp "$DVP/README.md" "$d/README.md"
  cp "$DVP/security/README.md" "$d/security/README.md"
  printf '%s\n' "$d"
}

expect_exit() { # expect_exit <description> <want> <cmd...>
  local desc=$1 want=$2 got=0
  shift 2
  "$@" >/dev/null 2>&1 || got=$?
  check "$desc" "$want" "$got"
}

# --- full sync ---
ROOT="$(make_root sync)"
old="$(tr -d '[:space:]v' < "$ROOT/.nvmrc")"
new="$(awk -F. '{print $1"."$2"."$3+1}' <<<"$old")"
DVP_ROOT="$ROOT" bash "$SCRIPT" "$new" >/dev/null
check "Dockerfile.newman updated" "yes" "$(has "$ROOT/Dockerfile.newman" "^FROM node:${new}-alpine")"
check ".nvmrc updated" "$new" "$(tr -d '[:space:]' < "$ROOT/.nvmrc")"
check "versions.env updated" "yes" "$(has "$ROOT/.devcontainer/versions.env" "^NODE_VERSION=${new}$")"
check "devcontainer node feature updated" "yes" "$(has "$ROOT/.devcontainer/devcontainer.json" '"ghcr.io/devcontainers/features/node:1": \{')"
check "devcontainer node version value" "yes" "$(perl -0777 -ne "exit(/ghcr\\.io\\/devcontainers\\/features\\/node:1\":\\s*\\{\\s*\"version\": \"\\Q$new\\E\"/ ? 0 : 1)" "$ROOT/.devcontainer/devcontainer.json" && echo yes || echo no)"
check "devcontainer other tools untouched" "yes" "$(has "$ROOT/.devcontainer/devcontainer.json" '"version": "1.7.5"')"
check "README toolchain updated" "yes" "$(has "$ROOT/README.md" "Node ${new}、Terraform 1\.7\.5")"
check "security README image tag updated" "yes" "$(has "$ROOT/security/README.md" "node:${new}-alpine3\.24")"
check "security README table updated" "yes" "$(has "$ROOT/security/README.md" "\\| Node / newman \\| 16\\.20\\.2 / 6\\.1\\.3 \\| ${new} / 6\\.2\\.3 \\|")"
check "no stale version left" "0" "$(grep -rlF --exclude-dir=.git "$old" "$ROOT" | wc -l | tr -d ' ')"

# --- idempotent ---
expect_exit "re-run with same version succeeds" 0 env DVP_ROOT="$ROOT" bash "$SCRIPT" "$new"
check "idempotent .nvmrc" "$new" "$(tr -d '[:space:]' < "$ROOT/.nvmrc")"

# --- validation / missing files ---
expect_exit "invalid version rejected" 2 bash "$SCRIPT" "v26.15.0"
expect_exit "empty version rejected" 2 bash "$SCRIPT"
EMPTY="$TMP_ROOT/empty"
mkdir -p "$EMPTY"
expect_exit "missing files rejected" 1 env DVP_ROOT="$EMPTY" bash "$SCRIPT" 26.15.0

# --- real repository references agree with .nvmrc ---
current="$(tr -d '[:space:]v' < "$DVP/.nvmrc")"
check "Dockerfile.newman matches .nvmrc" "yes" "$(has "$DVP/Dockerfile.newman" "^FROM node:${current}-alpine")"
check "versions.env matches .nvmrc" "yes" "$(has "$DVP/.devcontainer/versions.env" "^NODE_VERSION=${current}$")"
check "devcontainer.json matches .nvmrc" "yes" "$(perl -0777 -ne "exit(/ghcr\\.io\\/devcontainers\\/features\\/node:1\":\\s*\\{\\s*\"version\": \"\\Q$current\\E\"/ ? 0 : 1)" "$DVP/.devcontainer/devcontainer.json" && echo yes || echo no)"

# --- workflow wiring ---
WF="$DVP/../../../.github/workflows/dvp-node-upgrade.yml"
DEPS="$DVP/../../../.github/dependabot.yml"
check "upgrade workflow exists" "yes" "$([ -f "$WF" ] && echo yes || echo no)"
check "upgrade workflow runs sync script" "yes" "$(has "$WF" 'update-node-version\.sh')"
check "upgrade workflow runs sync tests" "yes" "$(has "$WF" 'test-node-version-sync\.sh')"
check "Dependabot ignores node in Docker updates" "2" "$(grep -c 'dependency-name: "node"' "$DEPS" || true)"

echo "---"
echo "passed=$passed failed=$failed"
[ "$failed" -eq 0 ]

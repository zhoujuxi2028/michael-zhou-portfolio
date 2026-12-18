#!/usr/bin/env bash
# Sync the Node runtime version across every DVP pin/documentation reference.
# Usage: scripts/update-node-version.sh <x.y.z>
# Override the project root with DVP_ROOT (used by tests).
# shellcheck disable=SC2016 # single-quoted Perl expressions use $ENV{...} deliberately
set -euo pipefail

VERSION="${1:-}"
if [[ ! "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  echo "usage: $0 <x.y.z>" >&2
  exit 2
fi

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="${DVP_ROOT:-$(cd "$SCRIPT_DIR/.." && pwd)}"
export NEW_NODE_VERSION="$VERSION"

fail() { echo "❌ $*" >&2; exit 1; }

require_file() {
  [ -f "$ROOT/$1" ] || fail "missing file: $ROOT/$1"
}

# update <file> <perl-expression> <verification-regex>
update() {
  local file="$1" expr="$2" verify="$3"
  require_file "$file"
  perl -0pi -e "$expr" "$ROOT/$file"
  VERIFY_RE="$verify" perl -0777 -ne 'exit(/$ENV{VERIFY_RE}/m ? 0 : 1)' "$ROOT/$file" \
    || fail "failed to update $file"
}

update "Dockerfile.newman" \
  's/(FROM node:)\K\d+\.\d+\.\d+(?=-alpine)/$ENV{NEW_NODE_VERSION}/' \
  "^FROM node:${VERSION}-alpine"

require_file ".nvmrc"
printf '%s\n' "$VERSION" > "$ROOT/.nvmrc"

update ".devcontainer/versions.env" \
  's/^NODE_VERSION=\K\d+\.\d+\.\d+/$ENV{NEW_NODE_VERSION}/m' \
  "^NODE_VERSION=${VERSION}$"

update ".devcontainer/devcontainer.json" \
  's/("ghcr\.io\/devcontainers\/features\/node:1":\s*\{\s*"version": ")\K\d+\.\d+\.\d+/$ENV{NEW_NODE_VERSION}/s' \
  "\"ghcr.io/devcontainers/features/node:1\":[[:space:]]*\\{[[:space:]]*\"version\": \"${VERSION}\""

update "README.md" \
  's/Node \K\d+\.\d+\.\d+/$ENV{NEW_NODE_VERSION}/' \
  "Node ${VERSION}[^0-9]"

update "security/README.md" \
  's/node:\K\d+\.\d+\.\d+(?=-alpine)/$ENV{NEW_NODE_VERSION}/' \
  "node:${VERSION}-alpine"

update "security/README.md" \
  's/^\| Node \/ newman \|[^\n]*\| \K\d+\.\d+\.\d+(?= \/ )/$ENV{NEW_NODE_VERSION}/m' \
  "\| Node / newman \|.*\| ${VERSION} / "

echo "✅ Node runtime version synced to ${VERSION}"

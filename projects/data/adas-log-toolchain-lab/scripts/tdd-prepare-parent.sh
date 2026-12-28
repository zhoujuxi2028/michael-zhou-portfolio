#!/usr/bin/env bash
set -eu

worktree="${1:?worktree is required}"
parent_path="${2:?parent path is required}"
commit_path="${3:?commit path is required}"

if [ "$parent_path" != "$commit_path" ] && [ -d "$worktree/$parent_path" ]; then
  if [ -e "$worktree/$commit_path" ]; then
    echo "Target directory already exists: $worktree/$commit_path" >&2
    exit 1
  fi
  mkdir -p "$worktree/$(dirname "$commit_path")"
  mv "$worktree/$parent_path" "$worktree/$commit_path"
fi

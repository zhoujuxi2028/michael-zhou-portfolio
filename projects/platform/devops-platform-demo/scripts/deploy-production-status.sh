#!/usr/bin/env bash
# Classify the Deploy Production job outcome (REQ-DVP-020, Bug #12).
# Usage: deploy-production-status.sh <job_result>  < approvals.json
#   approvals.json = GET /repos/{owner}/{repo}/actions/runs/{run_id}/approvals (read only for failure)
# Prints: success | skipped | superseded | rejected:<reviewer> | failure
#   A reviewer rejection surfaces as job result "failure"; only the approvals record tells them apart.
set -euo pipefail

if [ $# -ne 1 ]; then
  echo "usage: $0 <job_result> < approvals.json" >&2
  exit 2
fi

case "$1" in
  success | skipped) echo "$1" ;;
  cancelled) echo "superseded" ;;  # newer deploy took over the approval (or manual cancel)
  failure)
    reviewer=$(jq -r 'first(.[] | select(.state == "rejected")
      | select(any(.environments[]; .name == "production")) | .user.login) // empty' 2>/dev/null) || reviewer=""
    if [ -n "$reviewer" ]; then
      echo "rejected:$reviewer"
    else
      echo "failure"  # unknown or unreadable approvals → treat as a real failure so it still alerts
    fi
    ;;
  *)
    echo "unknown job result '$1'" >&2
    exit 2
    ;;
esac

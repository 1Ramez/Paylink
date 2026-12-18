#!/usr/bin/env bash
# Record a commit SHA as the currently healthy deployment on this runner.
# Run from the repository root after scripts/healthcheck.sh has passed: scripts/record-deploy.sh <sha>
set -euo pipefail

if [ "$#" -ne 1 ] || [ -z "${1:-}" ]; then
  echo "Usage: $0 <commit-sha>" >&2
  exit 2
fi

STATE_DIR="${STATE_DIR:-${HOME}/.paylink-deploy}"
mkdir -p "${STATE_DIR}"
echo "$1" > "${STATE_DIR}/current_sha"
rm -f "${STATE_DIR}/pending_sha"
echo "Recorded $1 as the current healthy deploy."

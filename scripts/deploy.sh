#!/usr/bin/env bash
# Deploy the full PayLink stack locally for one commit SHA.
# Run from the repository root: scripts/deploy.sh <commit-sha>
# Records the SHA as the current deploy and keeps the previous SHA for rollback.sh.
set -euo pipefail

if [ "$#" -ne 1 ] || [ -z "${1:-}" ]; then
  echo "Usage: $0 <commit-sha>" >&2
  exit 2
fi

SHA="$1"
PROJECT="${COMPOSE_PROJECT:-paylink-local}"
STATE_DIR="${STATE_DIR:-${HOME}/.paylink-deploy}"
SERVICES=(
  app
  notifications-worker
  reconciliation-worker
  mock-biller-electroco
  mock-biller-aquaco
  mock-biller-topupnet
)

mkdir -p "${STATE_DIR}"

echo "Deploying commit ${SHA} (project ${PROJECT})..."
docker compose -p "${PROJECT}" up -d --build

# Tag every built image with the commit SHA so rollback can restore it.
for service in "${SERVICES[@]}"; do
  image="${PROJECT}-${service}"
  docker tag "${image}:latest" "${image}:${SHA}"
  echo "Tagged ${image}:${SHA}"
done

# Remember the advance only after the build and start succeeded; the old SHA becomes previous.
if [ -f "${STATE_DIR}/current_sha" ]; then
  cp "${STATE_DIR}/current_sha" "${STATE_DIR}/previous_sha"
fi
echo "${SHA}" > "${STATE_DIR}/current_sha"

echo "Deploy started for ${SHA}. Run scripts/healthcheck.sh to check the stack."

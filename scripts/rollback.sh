#!/usr/bin/env bash
# Roll the local PayLink stack back to the previous commit SHA saved by deploy.sh,
# then run the health check.
# Run from the repository root. Needs Docker with the compose plugin.
set -euo pipefail

PROJECT="${COMPOSE_PROJECT:-paylink-local}"
STATE_DIR="${STATE_DIR:-${HOME}/.paylink-deploy}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SERVICES=(
  app
  notifications-worker
  reconciliation-worker
  requery-worker
  mock-biller-electroco
  mock-biller-aquaco
  mock-biller-topupnet
)

if [ ! -f "${STATE_DIR}/previous_sha" ]; then
  echo "Rollback failed: no previous commit SHA in ${STATE_DIR}/previous_sha." >&2
  echo "Nothing to roll back to (this was the first deploy on this runner)." >&2
  exit 1
fi

PREVIOUS_SHA="$(cat "${STATE_DIR}/previous_sha")"
echo "Rolling back to commit ${PREVIOUS_SHA} (project ${PROJECT})..."

for service in "${SERVICES[@]}"; do
  image="${PROJECT}-${service}"
  if ! docker image inspect "${image}:${PREVIOUS_SHA}" >/dev/null 2>&1; then
    echo "Rollback failed: image ${image}:${PREVIOUS_SHA} is not on this runner." >&2
    exit 1
  fi
done
for service in "${SERVICES[@]}"; do
  image="${PROJECT}-${service}"
  docker tag "${image}:${PREVIOUS_SHA}" "${image}:latest"
done

docker compose -p "${PROJECT}" up -d --no-build --force-recreate

if bash "${SCRIPT_DIR}/healthcheck.sh"; then
  echo "${PREVIOUS_SHA}" > "${STATE_DIR}/current_sha"
  rm -f "${STATE_DIR}/pending_sha"
  echo "Rollback to ${PREVIOUS_SHA} is healthy."
else
  echo "Rollback failed: the stack is not healthy on ${PREVIOUS_SHA}." >&2
  exit 1
fi

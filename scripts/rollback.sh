#!/usr/bin/env bash
# Roll the local PayLink stack back to the images saved by the last deploy.sh run.
# Run from the repository root. Needs Docker with the compose plugin.
set -euo pipefail

PROJECT="${COMPOSE_PROJECT:-paylink-local}"
SERVICES=(app notifications-worker reconciliation-worker mock-biller-electroco mock-biller-aquaco mock-biller-topupnet)

for service in "${SERVICES[@]}"; do
  image="${PROJECT}-${service}"
  if ! docker image inspect "${image}:previous" >/dev/null 2>&1; then
    echo "No previous image for ${image}; cannot roll back automatically." >&2
    exit 1
  fi
  docker tag "${image}:previous" "${image}:latest"
done

# Recreate the containers from the previous images and wait for the health checks again.
docker compose -p "${PROJECT}" up -d --no-build --force-recreate --wait
curl -fsS --max-time 5 http://localhost:8000/health
echo "Rollback ok"

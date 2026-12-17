#!/usr/bin/env bash
# Deploy the full PayLink stack locally and verify its health.
# Run from the repository root. Needs Docker with the compose plugin.
set -euo pipefail

PROJECT="${COMPOSE_PROJECT:-paylink-local}"
SERVICES=(app notifications-worker reconciliation-worker mock-biller-electroco mock-biller-aquaco mock-biller-topupnet)

# 1. Remember the images that are running now so rollback.sh can restore them.
for service in "${SERVICES[@]}"; do
  image="${PROJECT}-${service}"
  if docker image inspect "${image}:latest" >/dev/null 2>&1; then
    docker tag "${image}:latest" "${image}:previous"
  fi
done

# 2. Build and start the whole stack; --wait fails if any health check does not pass.
docker compose -p "${PROJECT}" up -d --build --wait

# 3. Health checks: app and the three mock billers.
curl -fsS --max-time 5 http://localhost:8000/health
for port in 8101 8102 8103; do
  curl -fsS --max-time 5 "http://localhost:${port}/health"
done
echo "Deploy ok"

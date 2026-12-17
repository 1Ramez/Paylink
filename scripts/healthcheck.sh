#!/usr/bin/env bash
# Poll GET /health on the app until it answers 200, every 5 s for up to 120 s.
# Run from the repository root. Prints the app response when it becomes healthy.
set -euo pipefail

APP_URL="${APP_URL:-http://localhost:8000}"
INTERVAL_SECONDS=5
TIMEOUT_SECONDS=120
SECONDS=0

echo "Waiting for ${APP_URL}/health (every ${INTERVAL_SECONDS}s, up to ${TIMEOUT_SECONDS}s)..."

while [ "${SECONDS}" -lt "${TIMEOUT_SECONDS}" ]; do
  if body="$(curl -fsS --max-time 3 "${APP_URL}/health" 2>/dev/null)"; then
    echo "App is healthy after ${SECONDS}s: ${body}"
    exit 0
  fi
  echo "${SECONDS}s: ${APP_URL}/health not ready yet."
  sleep "${INTERVAL_SECONDS}"
done

echo "Health check failed: ${APP_URL}/health did not return 200 within ${TIMEOUT_SECONDS}s." >&2
exit 1

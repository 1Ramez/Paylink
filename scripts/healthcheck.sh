#!/usr/bin/env bash
# Poll GET /health on the app and the three mock billers every 5 s for up to 120 s.
# Run from the repository root. Exits 0 only when every endpoint answers without an HTTP error.
set -euo pipefail

APP_URL="${APP_URL:-http://localhost:8000}"
MOCK_URLS="${MOCK_URLS:-http://localhost:8101 http://localhost:8102 http://localhost:8103}"
INTERVAL_SECONDS="${INTERVAL_SECONDS:-5}"
TIMEOUT_SECONDS="${TIMEOUT_SECONDS:-120}"
SECONDS=0
deadline=$((SECONDS + TIMEOUT_SECONDS))

echo "Waiting for the stack (app + mock billers) every ${INTERVAL_SECONDS}s, up to ${TIMEOUT_SECONDS}s..."

while [ "${SECONDS}" -lt "${deadline}" ]; do
  app_body=""
  if app_body="$(curl -fsS --max-time 3 "${APP_URL}/health" 2>/dev/null)"; then
    all_ok=true
    for base in ${MOCK_URLS}; do
      if ! curl -fsS --max-time 3 "${base}/health" >/dev/null 2>&1; then
        all_ok=false
        break
      fi
    done
    if [ "${all_ok}" = true ]; then
      echo "Stack is healthy after ${SECONDS}s: ${app_body}"
      exit 0
    fi
  fi
  echo "${SECONDS}s: stack not ready yet."
  remaining=$((deadline - SECONDS))
  if [ "${remaining}" -le 0 ]; then
    break
  fi
  pause="${INTERVAL_SECONDS}"
  if [ "${pause}" -gt "${remaining}" ]; then
    pause="${remaining}"
  fi
  sleep "${pause}"
done

echo "Health check failed: the stack did not become healthy within ${TIMEOUT_SECONDS}s." >&2
exit 1

#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MASTER_UI_PORT="${SPARK_MASTER_UI_PORT:-8080}"
EXPECTED_WORKERS="${SPARK_WORKERS:-2}"
TIMEOUT_SECONDS="${CLUSTER_READY_TIMEOUT:-180}"
MASTER_URL="http://127.0.0.1:${MASTER_UI_PORT}/json/"

command -v curl >/dev/null || { echo "curl is required to check Spark master readiness" >&2; exit 2; }
command -v jq >/dev/null || { echo "jq is required to count registered workers" >&2; exit 2; }

deadline=$((SECONDS + TIMEOUT_SECONDS))
echo "Waiting for ${EXPECTED_WORKERS} ALIVE Spark workers at ${MASTER_URL} ..."

while (( SECONDS < deadline )); do
  if payload="$(curl --fail --silent --show-error --max-time 3 "$MASTER_URL" 2>/dev/null)"; then
    registered="$(jq -r '[(.workers // [])[] | select(.state == "ALIVE")] | length' <<<"$payload")"
    if [[ "$registered" =~ ^[0-9]+$ ]] && (( registered >= EXPECTED_WORKERS )); then
      echo "Spark cluster ready: ${registered}/${EXPECTED_WORKERS} workers registered."
      exit 0
    fi
    echo "Workers registered: ${registered}/${EXPECTED_WORKERS}"
  fi
  sleep 2
done

echo "Timed out waiting for Spark workers after ${TIMEOUT_SECONDS}s." >&2
echo "Master response:" >&2
curl --fail --silent --show-error --max-time 3 "$MASTER_URL" | jq . >&2 || true
echo "Recent Compose logs:" >&2
docker compose --project-name "${COMPOSE_PROJECT_NAME:-spark-duckdb-backend}" \
  --env-file "$ROOT_DIR/versions.env" --env-file "$ROOT_DIR/.env" \
  -f "$ROOT_DIR/compose.yaml" logs --tail=100 spark-master spark-worker >&2 || true
exit 1

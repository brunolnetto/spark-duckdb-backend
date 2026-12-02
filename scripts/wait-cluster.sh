#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MASTER_UI_PORT="${SPARK_MASTER_UI_PORT:-8080}"
EXPECTED_WORKERS="${SPARK_WORKERS:-2}"
TIMEOUT_SECONDS="${CLUSTER_READY_TIMEOUT:-180}"
MASTER_URL="http://127.0.0.1:${MASTER_UI_PORT}/json/"

command -v curl >/dev/null || { echo "curl is required to check Spark master readiness" >&2; exit 2; }
command -v jq >/dev/null || { echo "jq is required to count registered workers" >&2; exit 2; }

if [[ ! "$EXPECTED_WORKERS" =~ ^[1-9][0-9]*$ ]]; then
  echo "SPARK_WORKERS must be a positive integer (got: $EXPECTED_WORKERS)" >&2
  exit 2
fi
if [[ ! "$TIMEOUT_SECONDS" =~ ^[1-9][0-9]*$ ]]; then
  echo "CLUSTER_READY_TIMEOUT must be a positive integer (got: $TIMEOUT_SECONDS)" >&2
  exit 2
fi
if [[ ! "$MASTER_UI_PORT" =~ ^[1-9][0-9]*$ ]] || (( MASTER_UI_PORT > 65535 )); then
  echo "SPARK_MASTER_UI_PORT must be a TCP port in the range 1..65535 (got: $MASTER_UI_PORT)" >&2
  exit 2
fi

deadline=$((SECONDS + TIMEOUT_SECONDS))
last_payload=""
last_problem="Master API has not returned a response."

echo "Waiting for $EXPECTED_WORKERS ALIVE Spark workers at $MASTER_URL (timeout: ${TIMEOUT_SECONDS}s) ..."

while (( SECONDS < deadline )); do
  if payload="$(curl --fail --silent --show-error --max-time 3 "$MASTER_URL" 2>/dev/null)"; then
    last_payload="$payload"
    if registered="$(jq -er '
      if type != "object" or (.workers | type) != "array" then
        error("expected an object containing a workers array")
      else
        [.workers[] | select(type == "object" and .state == "ALIVE")] | length
      end
    ' <<<"$payload" 2>/dev/null)"; then
      if (( registered >= EXPECTED_WORKERS )); then
        echo "Spark cluster ready: $registered/$EXPECTED_WORKERS workers registered as ALIVE."
        exit 0
      fi
      last_problem="Only $registered/$EXPECTED_WORKERS workers are ALIVE."
      echo "$last_problem"
    else
      last_problem="Master API returned invalid or unexpected JSON."
      echo "$last_problem" >&2
    fi
  else
    last_problem="Master API is not reachable at $MASTER_URL."
  fi
  sleep 2
done

echo "Timed out waiting for Spark workers after ${TIMEOUT_SECONDS}s." >&2
echo "$last_problem" >&2
if [[ -n "$last_payload" ]]; then
  echo "Last master response:" >&2
  jq . <<<"$last_payload" >&2 || true
fi
echo "Recent Compose logs:" >&2
docker compose --project-name "${COMPOSE_PROJECT_NAME:-spark-duckdb-backend}" \
  --env-file "$ROOT_DIR/versions.env" --env-file "$ROOT_DIR/.env" \
  -f "$ROOT_DIR/compose.yaml" logs --tail=100 spark-master spark-worker >&2 || true
exit 1

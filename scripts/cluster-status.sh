#!/usr/bin/env bash
set -Eeuo pipefail

MASTER_UI_PORT="${SPARK_MASTER_UI_PORT:-8080}"
EXPECTED_WORKERS="${SPARK_WORKERS:-2}"
MASTER_URL="http://127.0.0.1:${MASTER_UI_PORT}/json/"

command -v curl >/dev/null || { echo "curl is required to inspect the Spark master API" >&2; exit 2; }
command -v jq >/dev/null || { echo "jq is required to inspect worker registration" >&2; exit 2; }

if [[ ! "$EXPECTED_WORKERS" =~ ^[1-9][0-9]*$ ]]; then
  echo "SPARK_WORKERS must be a positive integer (got: $EXPECTED_WORKERS)" >&2
  exit 2
fi

if [[ ! "$MASTER_UI_PORT" =~ ^[1-9][0-9]*$ ]] || (( MASTER_UI_PORT > 65535 )); then
  echo "SPARK_MASTER_UI_PORT must be a TCP port in the range 1..65535 (got: $MASTER_UI_PORT)" >&2
  exit 2
fi

if ! payload="$(curl --fail --silent --show-error --max-time 3 "$MASTER_URL" 2>/dev/null)"; then
  echo "Spark master API is unavailable at $MASTER_URL." >&2
  echo "The cluster may be stopped or the master may still be starting; inspect: make logs S=spark-master" >&2
  exit 1
fi

if ! jq -e 'type' >/dev/null 2>&1 <<<"$payload"; then
  echo "Spark master returned invalid JSON." >&2
  exit 1
fi

if ! jq -e 'type == "object" and (.workers | type) == "array"' >/dev/null 2>&1 <<<"$payload"; then
  echo "Spark master returned JSON without the expected workers array." >&2
  exit 1
fi

worker_total="$(jq -r '.workers | length' <<<"$payload")"
worker_alive="$(jq -r '[.workers[] | select(.state == "ALIVE")] | length' <<<"$payload")"

echo "Spark master: $MASTER_URL"
echo "Workers: $worker_alive ALIVE / $worker_total registered (expected: $EXPECTED_WORKERS)"
jq -r '.workers[]? |
  "  " + (.id // "unknown") +
  "  " + (.host // "unknown") + ":" + ((.port // "?") | tostring) +
  "  state=" + (.state // "unknown") +
  "  cores=" + ((.cores // "?") | tostring) +
  "  memory=" + ((.memory // "?") | tostring)' <<<"$payload"

if (( worker_alive < EXPECTED_WORKERS )); then
  echo "Cluster is not ready: expected $EXPECTED_WORKERS ALIVE workers." >&2
  exit 1
fi

echo "Cluster readiness: OK"

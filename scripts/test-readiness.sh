#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "\${BASH_SOURCE[0]}")/.." && pwd)"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT
MOCK_BIN="$TMP_DIR/bin"
DOCKER_LOG="$TMP_DIR/docker.log"
mkdir -p "$MOCK_BIN"

command -v jq >/dev/null || {
  echo "jq is required to test Spark master payload handling" >&2
  exit 2
}

cat >"$MOCK_BIN/curl" <<'MOCK_CURL'
#!/usr/bin/env bash
set -Eeuo pipefail

case "\${MOCK_CURL_MODE:-ready}" in
  ready)
    printf '%s\n' "\${MOCK_CURL_PAYLOAD:-{\"workers\":[{\"id\":\"worker-1\",\"host\":\"127.0.0.1\",\"port\":40001,\"state\":\"ALIVE\",\"cores\":2,\"memory\":2048},{\"id\":\"worker-2\",\"host\":\"127.0.0.1\",\"port\":40002,\"state\":\"ALIVE\",\"cores\":2,\"memory\":2048}]}}"
    ;;
  partial)
    printf '%s\n' '{"workers":[{"id":"worker-1","host":"127.0.0.1","port":40001,"state":"ALIVE","cores":2,"memory":2048}]}'
    ;;
  malformed)
    printf '%s\n' '{"workers":['
    ;;
  wrong_shape)
    printf '%s\n' '{"workers":"not-an-array"}'
    ;;
  unreachable)
    echo "mock curl: connection refused" >&2
    exit 7
    ;;
  *)
    echo "Unknown MOCK_CURL_MODE: \${MOCK_CURL_MODE}" >&2
    exit 90
    ;;
esac
MOCK_CURL

cat >"$MOCK_BIN/docker" <<'MOCK_DOCKER'
#!/usr/bin/env bash
set -Eeuo pipefail

printf '%s\n' "$*" >>"\${MOCK_DOCKER_LOG:?MOCK_DOCKER_LOG is required}"
if [[ "\${1:-}" == "compose" && " $* " == *" logs "* ]]; then
  echo "mock recent Spark master log line"
  echo "mock recent Spark worker log line"
  exit 0
fi

echo "Unexpected docker invocation: $*" >&2
exit 91
MOCK_DOCKER

cat >"$MOCK_BIN/sleep" <<'MOCK_SLEEP'
#!/usr/bin/env bash
# Keep timeout tests quick while allowing Bash SECONDS to advance.
exec /bin/sleep 0.5
MOCK_SLEEP

chmod +x "$MOCK_BIN/curl" "$MOCK_BIN/docker" "$MOCK_BIN/sleep"

LAST_OUTPUT=""

fail() {
  echo "FAIL: $*" >&2
  [[ -z "$LAST_OUTPUT" ]] || printf '%s\n' "$LAST_OUTPUT" >&2
  exit 1
}

assert_contains() {
  local haystack="$1"
  local needle="$2"
  local context="$3"
  grep -Fq -- "$needle" <<<"$haystack" || fail "$context (missing: $needle)"
}

run_case() {
  local name="$1"
  local expected_status="$2"
  local script="$3"
  shift 3
  local result=0

  if LAST_OUTPUT="$(env \
      PATH="$MOCK_BIN:$PATH" \
      MOCK_DOCKER_LOG="$DOCKER_LOG" \
      "$@" \
      "$script" 2>&1)"; then
    result=0
  else
    result=$?
  fi

  [[ "$result" == "$expected_status" ]] ||
    fail "$name returned exit $result; expected $expected_status"

  echo "PASS: $name"
}

WAIT="$ROOT_DIR/scripts/wait-cluster.sh"
STATUS="$ROOT_DIR/scripts/cluster-status.sh"

# Readiness: all expected workers must be ALIVE.
run_case "wait accepts the expected ALIVE worker count" 0 "$WAIT" \
  MOCK_CURL_MODE=ready SPARK_WORKERS=2 CLUSTER_READY_TIMEOUT=3
assert_contains "$LAST_OUTPUT" "Spark cluster ready: 2/2 workers registered as ALIVE." \
  "wait readiness result"

# Partial cluster: readiness must time out, preserve the last payload and collect logs.
: >"$DOCKER_LOG"
run_case "wait times out on a partial cluster with diagnostics" 1 "$WAIT" \
  MOCK_CURL_MODE=partial SPARK_WORKERS=2 CLUSTER_READY_TIMEOUT=1 \
  COMPOSE_PROJECT_NAME=readiness-regression
assert_contains "$LAST_OUTPUT" "Timed out waiting for Spark workers" "partial-cluster timeout"
assert_contains "$LAST_OUTPUT" "Only 1/2 workers are ALIVE." "partial-cluster count"
assert_contains "$LAST_OUTPUT" "Last master response:" "last master response"
assert_contains "$LAST_OUTPUT" '"worker-1"' "last payload content"
assert_contains "$LAST_OUTPUT" "Recent Compose logs:" "recent Compose logs"
assert_contains "$LAST_OUTPUT" "mock recent Spark master log line" "master log output"
assert_contains "$LAST_OUTPUT" "mock recent Spark worker log line" "worker log output"
grep -Fq -- "logs --tail=100 spark-master spark-worker" "$DOCKER_LOG" ||
  fail "wait did not request recent master and worker logs"

# Unreachable master: timeout must be explicit and logs must still be collected.
: >"$DOCKER_LOG"
run_case "wait diagnoses an unreachable master" 1 "$WAIT" \
  MOCK_CURL_MODE=unreachable SPARK_WORKERS=2 CLUSTER_READY_TIMEOUT=1 \
  COMPOSE_PROJECT_NAME=readiness-regression
assert_contains "$LAST_OUTPUT" "Master API is not reachable" "unreachable-master diagnostic"
assert_contains "$LAST_OUTPUT" "Recent Compose logs:" "unreachable-master Compose logs"
grep -Fq -- "logs --tail=100 spark-master spark-worker" "$DOCKER_LOG" ||
  fail "unreachable-master timeout did not collect Compose logs"

# Malformed JSON and structurally invalid JSON must not be treated as zero workers.
run_case "wait rejects malformed JSON and times out with a schema diagnostic" 1 "$WAIT" \
  MOCK_CURL_MODE=malformed SPARK_WORKERS=2 CLUSTER_READY_TIMEOUT=1
assert_contains "$LAST_OUTPUT" "Master API returned invalid or unexpected JSON." \
  "malformed JSON diagnostic"
assert_contains "$LAST_OUTPUT" "Last master response:" "malformed JSON last payload"

run_case "wait rejects a non-array workers field" 1 "$WAIT" \
  MOCK_CURL_MODE=wrong_shape SPARK_WORKERS=2 CLUSTER_READY_TIMEOUT=1
assert_contains "$LAST_OUTPUT" "Master API returned invalid or unexpected JSON." \
  "wrong workers schema diagnostic"

# Status: report the cluster count and fail when fewer workers are ALIVE.
run_case "status reports a ready cluster" 0 "$STATUS" \
  MOCK_CURL_MODE=ready SPARK_WORKERS=2
assert_contains "$LAST_OUTPUT" "Workers: 2 ALIVE / 2 registered (expected: 2)" \
  "ready status count"
assert_contains "$LAST_OUTPUT" "Cluster readiness: OK" "ready status result"

run_case "status identifies a partial cluster" 1 "$STATUS" \
  MOCK_CURL_MODE=partial SPARK_WORKERS=2
assert_contains "$LAST_OUTPUT" "Workers: 1 ALIVE / 1 registered (expected: 2)" \
  "partial status count"
assert_contains "$LAST_OUTPUT" "Cluster is not ready: expected 2 ALIVE workers." \
  "partial status diagnostic"

run_case "status diagnoses an unreachable master" 1 "$STATUS" \
  MOCK_CURL_MODE=unreachable SPARK_WORKERS=2
assert_contains "$LAST_OUTPUT" "Spark master API is unavailable" "unreachable status diagnostic"

run_case "status distinguishes malformed JSON" 1 "$STATUS" \
  MOCK_CURL_MODE=malformed SPARK_WORKERS=2
assert_contains "$LAST_OUTPUT" "Spark master returned invalid JSON." "invalid JSON status diagnostic"

run_case "status rejects a malformed workers schema" 1 "$STATUS" \
  MOCK_CURL_MODE=wrong_shape SPARK_WORKERS=2
assert_contains "$LAST_OUTPUT" "Spark master returned JSON without the expected workers array." \
  "workers schema status diagnostic"

# Both scripts reject out-of-range UI ports before making a request.
run_case "wait rejects an out-of-range master UI port" 2 "$WAIT" \
  MOCK_CURL_MODE=ready SPARK_WORKERS=2 CLUSTER_READY_TIMEOUT=1 SPARK_MASTER_UI_PORT=70000
assert_contains "$LAST_OUTPUT" "TCP port in the range 1..65535" "wait UI port validation"

run_case "status rejects an out-of-range master UI port" 2 "$STATUS" \
  MOCK_CURL_MODE=ready SPARK_WORKERS=2 SPARK_MASTER_UI_PORT=70000
assert_contains "$LAST_OUTPUT" "TCP port in the range 1..65535" "status UI port validation"

echo "All readiness/status regression checks passed."

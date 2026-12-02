#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

mkdir -p "$TMP_DIR/bin"
cat >"$TMP_DIR/bin/docker" <<'MOCK_DOCKER'
#!/usr/bin/env bash
set -Eeuo pipefail

if [[ "${1:-}" == "info" ]]; then
  exit 0
fi

resource="${1:-}"
shift || true
case "$resource" in
  container|network|volume|image)
    [[ "${1:-}" == "ls" ]] || {
      echo "Unexpected docker operation: $resource $*" >&2
      exit 90
    }
    filter="label=io.github.brunolnetto.spark-duckdb-backend.project=${COMPOSE_PROJECT_NAME:-spark-duckdb-backend}"
    found_filter=0
    for arg in "$@"; do
      [[ "$arg" == "$filter" ]] && found_filter=1
    done
    (( found_filter == 1 )) || {
      echo "Missing exact project label filter for $resource" >&2
      exit 91
    }
    if [[ "${MOCK_RESOURCE:-none}" == "$resource" ]]; then
      printf 'mock-%s-residual\n' "$resource"
    fi
    ;;
  *)
    echo "Unexpected docker command: $resource $*" >&2
    exit 92
    ;;
esac
MOCK_DOCKER
chmod +x "$TMP_DIR/bin/docker"

fail() {
  echo "FAIL: $*" >&2
  exit 1
}

for resource in container network volume image; do
  case "$resource" in
    container) plural="containers" ;;
    network) plural="networks" ;;
    volume) plural="volumes" ;;
    image) plural="images" ;;
  esac

  output_file="$TMP_DIR/$resource.out"
  if PATH="$TMP_DIR/bin:$PATH" \
     COMPOSE_PROJECT_NAME="cleanup-regression" \
     MOCK_RESOURCE="$resource" \
     "$ROOT_DIR/scripts/project-cleanup.sh" verify-clean >"$output_file" 2>&1; then
    fail "verify-clean accepted a residual labelled $resource"
  fi

  grep -Fq "Remaining labelled $plural:" "$output_file" ||
    fail "verify-clean did not identify residual $plural"
  grep -Fq "mock-$resource-residual" "$output_file" ||
    fail "verify-clean did not print the residual $resource identifier"
done

output_file="$TMP_DIR/clean.out"
if ! PATH="$TMP_DIR/bin:$PATH" \
     COMPOSE_PROJECT_NAME="cleanup-regression" \
     MOCK_RESOURCE="none" \
     "$ROOT_DIR/scripts/project-cleanup.sh" verify-clean >"$output_file" 2>&1; then
  cat "$output_file" >&2
  fail "verify-clean rejected an empty project"
fi

grep -Fq "No labelled project containers, networks, volumes or images remain." "$output_file" ||
  fail "verify-clean did not report the clean state"

echo "PASS: verify-clean rejects residual containers, networks, volumes and images; accepts an empty project."

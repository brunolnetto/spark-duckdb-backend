#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ACTION="${1:-}"
LABEL_KEY="io.github.brunolnetto.spark-duckdb-backend.project"
PROJECT_NAME="${COMPOSE_PROJECT_NAME:-spark-duckdb-backend}"

if [[ "$ACTION" != "destroy" && "$ACTION" != "verify-clean" ]]; then
  echo "Usage: $0 {destroy|verify-clean}" >&2
  exit 2
fi

if [[ ! "$PROJECT_NAME" =~ ^[a-zA-Z0-9][a-zA-Z0-9_-]*$ ]]; then
  echo "Invalid COMPOSE_PROJECT_NAME '$PROJECT_NAME'; expected letters, digits, '_' or '-'." >&2
  exit 2
fi

command -v docker >/dev/null || { echo "docker CLI is required" >&2; exit 2; }
docker info >/dev/null || { echo "Docker daemon is not reachable" >&2; exit 2; }

label_filter="label=${LABEL_KEY}=${PROJECT_NAME}"

verify_clean() {
  local found=0
  local containers networks volumes images

  containers="$(docker container ls --all --quiet --filter "$label_filter")"
  networks="$(docker network ls --quiet --filter "$label_filter")"
  volumes="$(docker volume ls --quiet --filter "$label_filter")"
  images="$(docker image ls --all --quiet --filter "$label_filter" | sort -u)"

  if [[ -n "$containers" ]]; then
    echo "Remaining labelled containers:" >&2
    printf '%s\n' "$containers" >&2
    found=1
  fi
  if [[ -n "$networks" ]]; then
    echo "Remaining labelled networks:" >&2
    printf '%s\n' "$networks" >&2
    found=1
  fi
  if [[ -n "$volumes" ]]; then
    echo "Remaining labelled volumes:" >&2
    printf '%s\n' "$volumes" >&2
    found=1
  fi
  if [[ -n "$images" ]]; then
    echo "Remaining labelled images:" >&2
    printf '%s\n' "$images" >&2
    found=1
  fi

  if (( found != 0 )); then
    echo "Project resources remain for label $LABEL_KEY=$PROJECT_NAME." >&2
    return 1
  fi

  echo "No labelled project containers, networks, volumes or images remain."
  return 0
}

remove_each() {
  local operation="$1"
  local ids="$2"
  local id

  [[ -n "$ids" ]] || return 0
  while IFS= read -r id; do
    [[ -n "$id" ]] || continue
    echo "Removing $operation: $id"
    case "$operation" in
      container) docker container rm --force "$id" ;;
      network) docker network rm "$id" ;;
      volume) docker volume rm "$id" ;;
      image) docker image rm "$id" ;;
      *) echo "Unsupported resource type: $operation" >&2; return 2 ;;
    esac
  done <<<"$ids"
}

if [[ "$ACTION" == "verify-clean" ]]; then
  verify_clean
  exit $?
fi

if [[ "${FORCE:-0}" != "1" ]]; then
  if [[ ! -t 0 ]]; then
    echo "Refusing non-interactive destroy without FORCE=1." >&2
    echo "Re-run explicitly with: FORCE=1 make destroy" >&2
    exit 2
  fi
  echo "This removes Docker containers, networks, volumes and images carrying:"
  echo "  $LABEL_KEY=$PROJECT_NAME"
  echo "It also removes generated build directories under this checkout."
  echo "It preserves .env and reports/."
  printf "Type '%s' to continue: " "$PROJECT_NAME"
  IFS= read -r confirmation
  if [[ "$confirmation" != "$PROJECT_NAME" ]]; then
    echo "Confirmation did not match; nothing was removed." >&2
    exit 1
  fi
fi

containers="$(docker container ls --all --quiet --filter "$label_filter")"
networks="$(docker network ls --quiet --filter "$label_filter")"
volumes="$(docker volume ls --quiet --filter "$label_filter")"
images="$(docker image ls --all --quiet --filter "$label_filter" | sort -u)"

remove_each container "$containers"
remove_each network "$networks"
remove_each volume "$volumes"
remove_each image "$images"

# Restrict filesystem cleanup to generated build/runtime directories inside this
# repository. Explicitly prune .git and reports; .env is never targeted.
find "$ROOT_DIR" \
  -path "$ROOT_DIR/.git" -prune -o \
  -path "$ROOT_DIR/reports" -prune -o \
  -type d \( -name target -o -name .bsp -o -name .bloop -o -name .metals \
    -o -name .sparkStaging -o -name spark-warehouse -o -name metastore_db \) \
  -prune -exec rm -rf -- {} +

echo "Preserved: $ROOT_DIR/.env and $ROOT_DIR/reports/"
verify_clean

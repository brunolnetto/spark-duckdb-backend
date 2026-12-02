#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
command -v docker >/dev/null || {
  echo "docker CLI is required" >&2
  exit 2
}
docker compose version >/dev/null || {
  echo "Docker Compose v2 is required" >&2
  exit 2
}

compose_images() {
  local project="$1"
  env COMPOSE_PROJECT_NAME="$project" SPARK_IMAGE= SPARK_BUILDER_IMAGE= \
    docker compose \
      --profile tools \
      --project-name "$project" \
      --env-file "$ROOT_DIR/versions.env" \
      --env-file "$ROOT_DIR/.env.example" \
      -f "$ROOT_DIR/compose.yaml" \
      config --images | sed '/^[[:space:]]*$/d' | sort -u
}

project_a="image-isolation-a"
project_b="image-isolation-b"
images_a="$(compose_images "$project_a")"
images_b="$(compose_images "$project_b")"

[[ -n "$images_a" && -n "$images_b" ]] || {
  echo "Compose did not resolve image references for both projects." >&2
  exit 1
}

common_images="$(comm -12 <(printf '%s\\n' "$images_a") <(printf '%s\\n' "$images_b"))"
if [[ -n "$common_images" ]]; then
  echo "Different Compose projects resolved at least one shared image tag:" >&2
  printf '%s\\n' "$common_images" >&2
  exit 1
fi

grep -Eq "^local/spark-duckdb-backend:$project_a-" <<<"$images_a" || {
  echo "Runtime image for $project_a is not project-scoped:" >&2
  printf '%s\n' "$images_a" >&2
  exit 1
}
grep -Eq "^local/spark-duckdb-backend-builder:$project_a-" <<<"$images_a" || {
  echo "Builder image for $project_a is not project-scoped:" >&2
  printf '%s\n' "$images_a" >&2
  exit 1
}
grep -Eq "^local/spark-duckdb-backend:$project_b-" <<<"$images_b" || {
  echo "Runtime image for $project_b is not project-scoped:" >&2
  printf '%s\n' "$images_b" >&2
  exit 1
}
grep -Eq "^local/spark-duckdb-backend-builder:$project_b-" <<<"$images_b" || {
  echo "Builder image for $project_b is not project-scoped:" >&2
  printf '%s\n' "$images_b" >&2
  exit 1
}

echo "PASS: runtime and builder image tags are isolated across $project_a and $project_b."
echo "Project A images:"
printf '%s\n' "$images_a"
echo "Project B images:"
printf '%s\n' "$images_b"

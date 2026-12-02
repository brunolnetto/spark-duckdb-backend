#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

: "${SPARK_HOME:?Set SPARK_HOME to the Apache Spark 4.1.4 distribution}"

for tool in sbt; do
  command -v "$tool" >/dev/null || {
    echo "$tool is required to build the prerequisite probes" >&2
    exit 2
  }
done

if [[ ! -x "$SPARK_HOME/bin/spark-submit" ]]; then
  echo "SPARK_HOME does not contain an executable bin/spark-submit: $SPARK_HOME" >&2
  exit 2
fi

version_output="$("$SPARK_HOME/bin/spark-submit" --version 2>&1 || true)"
if ! grep -Eq 'version 4\.1\.4([[:space:]]|$)' <<<"$version_output"; then
  echo "Expected Spark 4.1.4 under SPARK_HOME. Reported version output:" >&2
  printf '%s\n' "$version_output" >&2
  exit 2
fi

echo "[prerequisite-probes] Building both executable probes with the pinned sbt build"
sbt "sparkHooksSpike/assembly" "arrowExportSpike/assembly"

for aqe in true false; do
  for codegen in true false; do
    echo
    echo "========== Spark hooks: AQE=$aqe wholeStageCodegen=$codegen =========="
    SPARK_HOME="$SPARK_HOME" \
      SPARK_MASTER="${SPARK_HOOKS_MASTER:-local-cluster[2,1,1024]}" \
      AQE="$aqe" \
      WHOLE_STAGE_CODEGEN="$codegen" \
      SKIP_BUILD=true \
      "$ROOT_DIR/scripts/run-spark-hooks-probe.sh"
  done
done

echo
echo "========== DuckDB JDBC Arrow export: Arrow version supplied by Spark =========="
SPARK_HOME="$SPARK_HOME" \
  SPARK_MASTER="${SPARK_ARROW_MASTER:-local[1]}" \
  SKIP_BUILD=true \
  "$ROOT_DIR/scripts/run-arrow-export-probe.sh"

echo
echo "[prerequisite-probes] All probe processes completed successfully."

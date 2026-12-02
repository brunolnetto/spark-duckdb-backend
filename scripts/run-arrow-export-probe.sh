#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

: "${SPARK_HOME:?Set SPARK_HOME to the Apache Spark 4.1.4 distribution}"
SPARK_MASTER="${SPARK_MASTER:-local[1]}"
SKIP_BUILD="${SKIP_BUILD:-false}"

case "$SKIP_BUILD" in
  true|false) ;;
  *)
    echo "SKIP_BUILD must be exactly 'true' or 'false' (got: $SKIP_BUILD)" >&2
    exit 2
    ;;
esac

if [[ ! -x "$SPARK_HOME/bin/spark-submit" ]]; then
  echo "SPARK_HOME does not contain an executable bin/spark-submit: $SPARK_HOME" >&2
  exit 2
fi

if [[ "$SKIP_BUILD" != "true" ]]; then
  command -v sbt >/dev/null || {
    echo "sbt is required to build the Arrow export probe" >&2
    exit 2
  }
  sbt "arrowExportSpike/assembly"
fi

JAR="spikes/arrow-export/target/scala-2.13/arrow-export-spike-0.1.0-SNAPSHOT-assembly.jar"
test -f "$JAR" || {
  echo "Expected spike assembly not found: $JAR" >&2
  exit 1
}

echo "[duckdb-arrow-probe] Spark master=$SPARK_MASTER"

exec "$SPARK_HOME/bin/spark-submit" \
  --class io.github.brunolnetto.sparkduckdb.spikes.arrowexport.DuckDBArrowExportProbe \
  --master "$SPARK_MASTER" \
  --conf spark.driver.memory=1g \
  "$JAR"

#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

: "${SPARK_HOME:?Set SPARK_HOME to the Apache Spark 4.1.4 distribution}"

sbt "arrowExportSpike/assembly"

JAR="spikes/arrow-export/target/scala-2.13/arrow-export-spike-0.1.0-SNAPSHOT-assembly.jar"
test -f "$JAR" || {
  echo "Expected spike assembly not found: $JAR" >&2
  exit 1
}

exec "$SPARK_HOME/bin/spark-submit" \
  --class io.github.brunolnetto.sparkduckdb.spikes.arrowexport.DuckDBArrowExportProbe \
  --master local[1] \
  --conf spark.driver.memory=1g \
  "$JAR"

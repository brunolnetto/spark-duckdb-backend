#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

: "${SPARK_HOME:?Set SPARK_HOME to the Apache Spark 4.1.4 distribution}"
AQE="${AQE:-true}"
WHOLE_STAGE_CODEGEN="${WHOLE_STAGE_CODEGEN:-true}"
SPARK_MASTER="${SPARK_MASTER:-local-cluster[2,1,1024]}"

sbt "sparkHooksSpike/assembly"

JAR="spikes/spark-hooks/target/scala-2.13/spark-hooks-spike-0.1.0-SNAPSHOT-assembly.jar"
test -f "$JAR" || {
  echo "Expected spike assembly not found: $JAR" >&2
  exit 1
}

exec "$SPARK_HOME/bin/spark-submit" \
  --class io.github.brunolnetto.sparkduckdb.spikes.sparkhooks.SparkHooksProbeMain \
  --master "$SPARK_MASTER" \
  --conf spark.executor.memory=512m \
  --conf spark.executor.cores=1 \
  --conf spark.cores.max=2 \
  --conf spark.plugins=io.github.brunolnetto.sparkduckdb.spikes.sparkhooks.SparkHooksProbePlugin \
  --conf spark.sql.extensions=io.github.brunolnetto.sparkduckdb.spikes.sparkhooks.SparkHooksProbeExtensions \
  --conf "spark.sql.adaptive.enabled=$AQE" \
  --conf "spark.sql.codegen.wholeStage=$WHOLE_STAGE_CODEGEN" \
  --conf spark.sql.files.maxPartitionBytes=4096 \
  --conf spark.sql.files.openCostInBytes=0 \
  "$JAR"

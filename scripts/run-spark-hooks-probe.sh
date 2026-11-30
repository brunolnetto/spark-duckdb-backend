#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

: "${SPARK_HOME:?Set SPARK_HOME to the Apache Spark 4.1.4 distribution}"
AQE="${AQE:-true}"
WHOLE_STAGE_CODEGEN="${WHOLE_STAGE_CODEGEN:-true}"
SPARK_MASTER="${SPARK_MASTER:-local-cluster[2,1,1024]}"
SKIP_BUILD="${SKIP_BUILD:-false}"

for value_name in AQE WHOLE_STAGE_CODEGEN SKIP_BUILD; do
  value="${!value_name}"
  case "$value" in
    true|false) ;;
    *)
      echo "$value_name must be exactly 'true' or 'false' (got: $value)" >&2
      exit 2
      ;;
  esac
done

if [[ ! -x "$SPARK_HOME/bin/spark-submit" ]]; then
  echo "SPARK_HOME does not contain an executable bin/spark-submit: $SPARK_HOME" >&2
  exit 2
fi

if [[ "$SKIP_BUILD" != "true" ]]; then
  command -v sbt >/dev/null || {
    echo "sbt is required to build the Spark hooks probe" >&2
    exit 2
  }
  sbt "sparkHooksSpike/assembly"
fi

JAR="spikes/spark-hooks/target/scala-2.13/spark-hooks-spike-0.1.0-SNAPSHOT-assembly.jar"
test -f "$JAR" || {
  echo "Expected spike assembly not found: $JAR" >&2
  exit 1
}

echo "[spark-hooks-probe] Spark master=$SPARK_MASTER AQE=$AQE wholeStageCodegen=$WHOLE_STAGE_CODEGEN"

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

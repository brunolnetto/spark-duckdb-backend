# Spark hooks and scan-split probe

This executable spike observes the Spark 4.1.4 integration points required before implementing a columnar replacement.

## What it records

- Driver and executor callbacks from a `SparkPlugin`.
- Both `ColumnarRule` phases: `preColumnarTransitions` and `postColumnarTransitions`.
- The scan nodes visible to each rule, plus output attributes and filter counts.
- Final physical plans after actions with AQE enabled/disabled.
- Actual RDD task partitions and `PartitionedFile` ranges materialized by `FileSourceScanExec.inputRDD`.
- Whether partition filters expose dynamic-pruning expressions.
- Whether observed file ranges cover a complete file.

The workload covers two cases:

1. A single Parquet file with a small `maxPartitionBytes`, to force a split-eligibility observation.
2. A partitioned Parquet fact table joined to a broadcast dimension, to create a dynamic partition pruning (DPP) candidate.

Both workloads assert expected row counts; the first also asserts a checksum.

## Run

Use the builder supplied by issue #12 or a host with Java 17, sbt, and Spark 4.1.4:

```bash
SPARK_HOME=/opt/spark AQE=true WHOLE_STAGE_CODEGEN=true scripts/run-spark-hooks-probe.sh
SPARK_HOME=/opt/spark AQE=false WHOLE_STAGE_CODEGEN=false scripts/run-spark-hooks-probe.sh
```

By default, the probe uses Spark's local-cluster backend with two one-core executors. Override `SPARK_MASTER` to use a different master.

## Important timing distinction

The columnar rules are planning hooks. The probe intentionally does **not** access `FileSourceScanExec.inputRDD` from inside a `ColumnarRule`: that lazy value constructs the scan RDD and its file partitions. Instead, the probe inspects the executed plan and split RDD after each action. This gives evidence of generated task splits after AQE/DPP have executed, but does not by itself prove that the same list is safe to materialize during early planning. That question is the core of ADR-0002.

No production scan replacement is implemented here.

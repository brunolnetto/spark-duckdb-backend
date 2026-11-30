# ADR-0002: Whole-file split eligibility

- **Status:** Proposed — requires execution evidence from spike #9.
- **Date:** 2026-11-30

## Context

DuckDB's initial Parquet path is eligible only when each Spark task is assigned a complete file. A partial byte range must remain in Spark. Eligibility therefore depends on the final `PartitionedFile` ranges, not just the static file listing.

Spark 4.1.4 exposes `FileSourceScanExec.inputRDD` as a lazy RDD. The scan RDD partitions are represented by `FilePartition`, which groups `PartitionedFile` values. A file is whole only when the range starts at zero and its length equals the known file size.

## Provisional rule

For every file split assigned to every task:
- require a local `file:` URI;
- require `start == 0`;
- require a known, nonnegative `fileSize`;
- require `length == fileSize`;
- reject a file if multiple ranges refer to it, any range is partial, or its size/range metadata is ambiguous.

If any file or task fails this predicate, fall back for the entire scan. Do not combine DuckDB and Spark readers for portions of one scan.

## Critical timing constraint

Accessing `inputRDD` materializes the lazy scan RDD and its file partitions. Doing so from an early `ColumnarRule` may be too early for dynamic partition pruning, runtime filters, or AQE to settle. The executable spike includes both:
- a plain scan with a deliberately small split target;
- a partitioned scan joined to a broadcast dimension to create a dynamic partition pruning candidate.

It reads the partition list only after each action and records the final plan and partition filters. This separates static selected files from the actual post-action file-split RDD. It does **not** prove that final split information is available safely during early planning.

The production design must not trigger `inputRDD` early merely to discover splits. If Spark has no stable hook at which final splits can be inspected before the replacement decision, whole-file offload must remain disabled/fallback until a safe alternative is demonstrated.

## Validation still required

Run with AQE on/off, whole-stage codegen on/off, multiple file sizes, forced small split targets, and dynamic partition pruning. Verify that the observed ranges are complete, stable, and available before the replacement decision. The source includes these workloads, but no such run is claimed until the script is executed.

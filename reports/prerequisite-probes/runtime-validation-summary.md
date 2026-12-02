# Prerequisite probe runtime evidence

**Run date:** 2026-11-30  
**Platform:** Linux/amd64  
**Spark:** 4.1.4  
**Arrow Java supplied by Spark:** 18.3.0  
**DuckDB JDBC:** 2.0.1.0

## Spark hooks and Dynamic Partition Pruning

All four AQE × whole-stage-codegen combinations completed successfully. Each
combination observed the Dynamic Partition Pruning expression
`dynamicpruningexpression(grp#20 IN dynamicpruning#22)`.

| AQE | Whole-stage codegen | Plain rows | Plain checksum | DPP rows | Hook pre | Hook post |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| true | true | 50000 | 2499950000 | 18750 | 12 | 12 |
| true | false | 50000 | 2499950000 | 18750 | 11 | 11 |
| false | true | 50000 | 2499950000 | 18750 | 5 | 5 |
| false | false | 50000 | 2499950000 | 18750 | 5 | 5 |

The plain scan observed 99 task/file partitions. The DPP scan observed 19 task
partitions, 19 file partitions and 21 file splits in each matrix run. The probe
also asserted the selected groups `{1, 3, 5}`.

Executor plugin initialization and shutdown were observed for executor IDs 0
and 1 in all four configurations. See
[`executor-plugin-lifecycle.txt`](executor-plugin-lifecycle.txt).

## DuckDB JDBC Arrow export

- Rows: 4097
- Arrow batches: 9
- Allocator bytes before closing reader/result set: 217
- Allocator bytes after closing reader/result set: 0

## Evidence boundaries

- The Spark hooks probe materialized `scan.inputRDD.partitions` after the query
  action. This does **not** establish that split metadata is safely available
  during early planning or at the ColumnarRule replacement decision.
- Production scan replacement/offload remains disabled; Spark fallback remains
  required.
- The Arrow experiment was run only on Linux/amd64. Linux/arm64 remains
  unvalidated, so this evidence does not establish multi-platform support.
- Raw executor stderr logs were reviewed and removed from the current branch
  because their transient Docker IPs, temporary paths, container identifiers
  and full JVM command lines added no material acceptance evidence. The
  aggregate measurements and lifecycle observations above are retained.

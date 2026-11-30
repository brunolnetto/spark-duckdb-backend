# ADR-0003: DuckDB JDBC Arrow stream versus custom JNI

- **Status:** Proposed — the JDBC path is the preferred experiment, not an accepted production decision.
- **Date:** 2026-11-30

## Context

The executor must expose DuckDB output as Spark `ColumnarBatch` values without converting rows through JDBC getters or materializing the entire partition. Spark 4.1.4 ships Arrow Java 18.3.0. DuckDB JDBC 2.0.1.0 exposes an Arrow C Data stream through `DuckDBResultSet.arrowExportStream(allocator, batchSize)`.

The DuckDB Java 2.0.1 source implements this method by creating a native Arrow array stream and reflectively invoking Arrow's `ArrowArrayStream.wrap` and `Data.importArrayStream`, returning an `ArrowReader`. This keeps the project from writing its own native binding for the first proof of concept.

## Options

### A. DuckDB JDBC Arrow export

- Uses the maintained JDBC driver and its existing C Data stream implementation.
- Returns a streaming ArrowReader and therefore supports a batch-at-a-time adapter.
- Requires the Arrow C Data Java module at runtime.
- Needs explicit lifetime handling because the reader owns/reuses the VectorSchemaRoot and its FieldVectors.

### B. Custom JNI / direct DuckDB C API binding

- Could provide tighter control of native handles and ownership.
- Adds a custom ABI, native build matrix, resource management and platform-specific distribution burden.
- Duplicates part of the JDBC driver's existing native Arrow stream path.

## Provisional direction

Use JDBC `arrowExportStream` for the spike and retain the custom JNI route only as a fallback if the maintained interface cannot satisfy the required Arrow version, ownership, cancellation or performance behavior.

The adapter must not close Arrow vectors from `ColumnarBatch.close()` while the `ArrowReader` still owns/reuses them. The spike introduces a borrowed `ArrowColumnVector` wrapper whose `close()` is a no-op; the reader is responsible for closing the root and stream.

## Version boundary

- Spark 4.1.4 POM pins Arrow Java 18.3.0.
- DuckDB Java 2.0.1's upstream `data/arrow/arrow_jars.txt` test classpath lists Arrow Java 17.0.0.
- The DuckDB bridge uses reflection, but that alone does not prove ABI/API compatibility. The executable spike must run against Arrow 18.3.0 and validate multiple batches, nulls, primitive vectors, and that the root allocator reports zero bytes after the reader and result set are closed.

## Validation still required

Run the probe with the exact pinned Spark/Arrow/DuckDB artifacts on Linux amd64 and arm64. Then add executor-side tests for task completion, cancellation, limit/early close, many batches and allocator leak detection. Until those tests pass, do not promote the adapter to production runtime code.

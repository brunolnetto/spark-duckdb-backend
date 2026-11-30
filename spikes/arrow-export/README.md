# DuckDB JDBC Arrow export probe

This spike exercises the DuckDB JDBC 2.0.1 Arrow C Data stream from the Java driver and wraps each returned Arrow vector in Spark's `ArrowColumnVector`, exposed as a `ColumnarBatch`.

## Data and assertions

The query returns 4,097 rows with:
- 32-bit integer identifiers;
- strings;
- nullable 32-bit integers;
- booleans.

The probe requests 512 rows per Arrow batch and checks every row as a multiset: all identifiers must appear exactly once, strings and booleans must match the identifier, and nullable values must have the expected null pattern. The check does not depend on result ordering.

No JDBC `ResultSet.getXxx` getters are used to read the query result. Data is consumed through the Arrow vectors in each `ColumnarBatch`.

## Ownership contract under test

The imported `ArrowReader` owns and reuses the `VectorSchemaRoot`. A normal Spark `ColumnarBatch.close()` closes its `ColumnVector` values, which would close the reader's vectors prematurely. The probe therefore wraps each `FieldVector` in a borrowed `ArrowColumnVector` whose `close()` is a no-op. The `ArrowReader` remains the single owner and releases the vectors and C Data stream on close.

The order is intentional:
1. close the current `ColumnarBatch` (borrowed vector close is a no-op);
2. close the `ArrowReader` and its root/stream;
3. close the DuckDB result set, statement and connection;
4. close the root allocator.

This is a proposed lifetime adapter, not yet validated under Spark task cancellation or downstream consumers retaining batches.

## Run

```bash
SPARK_HOME=/opt/spark scripts/run-arrow-export-probe.sh
```

Or run both prerequisites (Spark hooks matrix plus Arrow export) after one sbt build:

```bash
SPARK_HOME=/opt/spark scripts/run-prerequisite-probes.sh
```

The standalone script builds the spike assembly unless `SKIP_BUILD=true` is supplied. It accepts `SPARK_MASTER` (default `local[1]`), validates that `SPARK_HOME/bin/spark-submit` exists, and requires Java 17, sbt, and the Spark 4.1.4 distribution. The assembled JAR includes DuckDB JDBC and Arrow C Data; Spark and Arrow Java classes remain supplied by Spark.

## Known compatibility question

Spark 4.1.4 pins Arrow Java 18.3.0. DuckDB Java 2.0.1's upstream Arrow test classpath lists Arrow 17.0.0. The DuckDB result-set bridge uses reflective loading of Arrow's `BufferAllocator`, `ArrowArrayStream` and `Data.importArrayStream` APIs, so this probe deliberately runs the bridge against Spark's Arrow 18.3.0 rather than assuming the two versions are binary compatible.

After consuming all batches, the probe closes the reader and result set and asserts that the root allocator reports zero allocated bytes. The probe has not yet been executed here. Do not mark the JDBC/Arrow path as validated until it runs with the exact pinned dependencies and passes the allocator assertion.

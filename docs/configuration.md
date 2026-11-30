# Extension configuration

The extension is opt-in. Unless explicitly enabled, the Spark physical plan must remain unchanged.

| Key | Default | Validation | Scope |
|---|---:|---|---|
| `spark.duckdb.enabled` | `false` | Strict boolean (`true` / `false`) | Session / query planning |
| `spark.duckdb.threads` | `1` | Positive integer | Executor runtime |
| `spark.duckdb.memoryLimit` | `1GB` | Positive integer plus `B`, `KB`, `MB`, `GB` or `TB` | Executor runtime |
| `spark.duckdb.tempDirectory` | `/var/lib/spark-duckdb/tmp` | Non-empty absolute path | Executor runtime |
| `spark.duckdb.batchSize` | `4096` | Positive integer | Session / task execution |
| `spark.duckdb.explainFallback` | `false` | Strict boolean (`true` / `false`) | Session / query planning |

## Lifecycle and scope

- **Session-level:** `enabled` and `explainFallback` are planning/presentation controls. They may differ between Spark sessions and must be read from the active session when a query is planned.
- **Session/task-level:** `batchSize` controls the batch size requested by a scan. It must be captured in the planned execution node rather than read from a mutable global.
- **Executor-level:** `threads`, `memoryLimit` and `tempDirectory` configure the embedded DuckDB runtime. They must be validated before runtime initialization and treated as immutable for the lifetime of that executor runtime. Changing them requires executor/runtime reinitialization; changing a session setting must not mutate a shared executor instance.

The current parser validates syntax and invariants only. It deliberately does not create the temporary directory or test filesystem permissions: those are runtime/operations checks and must report executor-local failures with executor identity.

## Safety defaults

- Offload is disabled by default.
- DuckDB receives an explicit memory limit rather than its own machine-dependent default.
- One DuckDB thread is the conservative default to avoid multiplying Spark task concurrency by DuckDB's internal parallelism. Increase only after measuring the total executor CPU budget.
- The temporary path is absolute and intended to be backed by the dedicated executor-local volume.
- Invalid values fail configuration parsing; they are not silently replaced with defaults.

The parser ignores unrelated Spark settings so it can consume a complete `SparkConf` snapshot.

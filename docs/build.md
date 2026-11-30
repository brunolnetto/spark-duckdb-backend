# Build

## Toolchain contract

The build reads its pinned versions from the root `versions.env` file. Do not copy version literals into individual subprojects.

- sbt: `1.13.1`
- Scala: `2.13.17`
- Java release: `17`
- Spark SQL: `4.1.4`, compile scope `Provided`
- Arrow Java API: `18.3.0`, supplied by Spark at runtime
- Arrow C Data: `18.3.0`, packaged because Spark's distribution does not provide this bridge
- DuckDB JDBC: `2.0.1.0`, packaged with the extension
- ScalaTest: `3.2.20`

The Arrow dependency boundary is deliberate. Spark owns the Arrow vector/runtime classes; the extension adds the C Data bridge needed by DuckDB's Arrow stream API. The Arrow 18.3.0 interoperability assumption remains subject to the executable probe in issue #10.

## Projects

- `extension/`: production extension code and tests.
- `spikes/spark-hooks/`: executable Spark planning / split probe.
- `spikes/arrow-export/`: executable DuckDB Arrow export probe.

Both spike projects depend on `extension`, so they share the same Spark, DuckDB and Arrow classpath.

## Commands

```bash
sbt projects
sbt test
sbt extension/assembly
sbt sparkHooksSpike/assembly
sbt arrowExportSpike/assembly
sbt scalafmtCheck
```

The assembled extension JAR is written under `extension/target/scala-2.13/`. The spike assemblies are kept in their respective project targets. Spark itself is `Provided`: do not bundle Spark SQL, Spark Catalyst, Spark Core or Scala library into an application JAR submitted to a Spark cluster; the assembly explicitly excludes scala-library because the Spark distribution supplies it.

## Shading and merge policy

- Service provider files are concatenated so JDBC driver discovery is retained.
- Signature files are discarded because the assembly changes the enclosing JAR.
- `reference.conf` files are concatenated.
- Other entries follow sbt-assembly's default merge strategy, which reports unresolved conflicts rather than silently replacing arbitrary content.

## Scope

This PR establishes a reproducible build contract. It does not claim that the extension or either spike has passed a local build yet. The first executable builds must be run in the builder image introduced by issue #12 and in CI.

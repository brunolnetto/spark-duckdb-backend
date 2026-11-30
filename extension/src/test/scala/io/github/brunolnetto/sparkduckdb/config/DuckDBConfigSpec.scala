package io.github.brunolnetto.sparkduckdb.config

import org.scalatest.funsuite.AnyFunSuite

final class DuckDBConfigSpec extends AnyFunSuite {
  test("defaults keep offload disabled and bound executor resources explicitly") {
    val config = DuckDBConfig.from(Map.empty).toOption.get

    assert(!config.enabled)
    assert(config.threads == 1)
    assert(config.memoryLimit == "1GB")
    assert(config.tempDirectory.isAbsolute)
    assert(config.batchSize == 4096)
    assert(!config.explainFallback)
  }

  test("parses all supported settings") {
    val config = DuckDBConfig
      .from(
        Map(
          DuckDBConfig.Keys.Enabled -> "true",
          DuckDBConfig.Keys.Threads -> "4",
          DuckDBConfig.Keys.MemoryLimit -> "2gb",
          DuckDBConfig.Keys.TempDirectory -> "/tmp/duckdb-work",
          DuckDBConfig.Keys.BatchSize -> "2048",
          DuckDBConfig.Keys.ExplainFallback -> "true"
        )
      )
      .toOption
      .get

    assert(config.enabled)
    assert(config.threads == 4)
    assert(config.memoryLimit == "2GB")
    assert(config.tempDirectory.toString == "/tmp/duckdb-work")
    assert(config.batchSize == 2048)
    assert(config.explainFallback)
  }

  test("rejects malformed booleans instead of silently coercing them") {
    val result = DuckDBConfig.from(Map(DuckDBConfig.Keys.Enabled -> "yes"))

    assert(result.isLeft)
    assert(result.swap.toOption.get.exists(_.contains("spark.duckdb.enabled")))
  }

  test("rejects zero and negative resource counts") {
    val result = DuckDBConfig.from(
      Map(
        DuckDBConfig.Keys.Threads -> "0",
        DuckDBConfig.Keys.BatchSize -> "-1"
      )
    )

    assert(result.isLeft)
    val errors = result.swap.toOption.get.mkString("\n")
    assert(errors.contains("spark.duckdb.threads"))
    assert(errors.contains("spark.duckdb.batchSize"))
  }

  test("rejects memory limits without an explicit supported unit") {
    val result = DuckDBConfig.from(Map(DuckDBConfig.Keys.MemoryLimit -> "1024"))

    assert(result.isLeft)
    assert(result.swap.toOption.get.exists(_.contains("spark.duckdb.memoryLimit")))
  }

  test("requires an absolute temporary directory") {
    val result =
      DuckDBConfig.from(Map(DuckDBConfig.Keys.TempDirectory -> "relative/path"))

    assert(result.isLeft)
    assert(result.swap.toOption.get.exists(_.contains("spark.duckdb.tempDirectory")))
  }

  test("ignores unrelated Spark settings") {
    val result = DuckDBConfig.from(Map("spark.sql.shuffle.partitions" -> "8"))

    assert(result.isRight)
  }
}

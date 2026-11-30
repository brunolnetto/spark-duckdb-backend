package io.github.brunolnetto.sparkduckdb.config

import java.nio.file.{Path, Paths}
import java.nio.file.InvalidPathException

import org.apache.spark.SparkConf

/** Validated configuration consumed by the DuckDB execution backend.
  *
  * Session-level options may vary between Spark sessions. Executor-level
  * options are expected to be fixed before executor runtime initialization.
  */
final case class DuckDBConfig(
    enabled: Boolean,
    threads: Int,
    memoryLimit: String,
    tempDirectory: Path,
    batchSize: Int,
    explainFallback: Boolean
)

object DuckDBConfig {
  object Keys {
    val Enabled = "spark.duckdb.enabled"
    val Threads = "spark.duckdb.threads"
    val MemoryLimit = "spark.duckdb.memoryLimit"
    val TempDirectory = "spark.duckdb.tempDirectory"
    val BatchSize = "spark.duckdb.batchSize"
    val ExplainFallback = "spark.duckdb.explainFallback"

    val All: Set[String] =
      Set(Enabled, Threads, MemoryLimit, TempDirectory, BatchSize, ExplainFallback)
  }

  private val DefaultThreads = 1
  private val DefaultMemoryLimit = "1GB"
  private val DefaultTempDirectory = "/var/lib/spark-duckdb/tmp"
  private val DefaultBatchSize = 4096

  /** Parse and validate the known keys. Unknown Spark settings are ignored. */
  def from(settings: Map[String, String]): Either[Vector[String], DuckDBConfig] = {
    val enabled = boolean(settings, Keys.Enabled, default = false)
    val threads = positiveInt(settings, Keys.Threads, DefaultThreads)
    val memory = memoryLimit(settings)
    val temp = absolutePath(settings)
    val batch = positiveInt(settings, Keys.BatchSize, DefaultBatchSize)
    val explain = boolean(settings, Keys.ExplainFallback, default = false)

    val errors = Vector(
      enabled.left.toOption,
      threads.left.toOption,
      memory.left.toOption,
      temp.left.toOption,
      batch.left.toOption,
      explain.left.toOption
    ).flatten

    if (errors.nonEmpty) Left(errors)
    else
      Right(
        DuckDBConfig(
          enabled = enabled.toOption.get,
          threads = threads.toOption.get,
          memoryLimit = memory.toOption.get,
          tempDirectory = temp.toOption.get,
          batchSize = batch.toOption.get,
          explainFallback = explain.toOption.get
        )
      )
  }

  /** Read the SparkConf snapshot available during driver/executor startup. */
  def fromSparkConf(conf: SparkConf): Either[Vector[String], DuckDBConfig] =
    from(conf.getAll.toMap)

  private def raw(settings: Map[String, String], key: String): Option[String] =
    settings.get(key).map(_.trim).filter(_.nonEmpty)

  private def boolean(
      settings: Map[String, String],
      key: String,
      default: Boolean
  ): Either[String, Boolean] =
    raw(settings, key) match {
      case None => Right(default)
      case Some(value) if value.equalsIgnoreCase("true")  => Right(true)
      case Some(value) if value.equalsIgnoreCase("false") => Right(false)
      case Some(value) => Left(s"$key must be 'true' or 'false', got '$value'")
    }

  private def positiveInt(
      settings: Map[String, String],
      key: String,
      default: Int
  ): Either[String, Int] =
    raw(settings, key) match {
      case None => Right(default)
      case Some(value) =>
        value.toIntOption match {
          case Some(number) if number > 0 => Right(number)
          case _ => Left(s"$key must be a positive integer, got '$value'")
        }
    }

  private def memoryLimit(settings: Map[String, String]): Either[String, String] =
    raw(settings, Keys.MemoryLimit) match {
      case None => Right(DefaultMemoryLimit)
      case Some(value) if value.matches("(?i)^[1-9][0-9]*(B|KB|MB|GB|TB)$") =>
        Right(value.toUpperCase(java.util.Locale.ROOT))
      case Some(value) =>
        Left(
          s"${Keys.MemoryLimit} must be a positive integer followed by B, KB, MB, GB or TB, got '$value'"
        )
    }

  private def absolutePath(settings: Map[String, String]): Either[String, Path] = {
    val value = raw(settings, Keys.TempDirectory).getOrElse(DefaultTempDirectory)
    try {
      val path = Paths.get(value)
      if (path.isAbsolute) Right(path.normalize())
      else Left(s"${Keys.TempDirectory} must be an absolute path, got '$value'")
    } catch {
      case _: InvalidPathException =>
        Left(s"${Keys.TempDirectory} is not a valid filesystem path: '$value'")
    }
  }
}

package io.github.brunolnetto.sparkduckdb.spikes.sparkhooks

import java.nio.file.Files
import java.util.concurrent.atomic.AtomicInteger

import org.apache.spark.SparkContext
import org.apache.spark.api.plugin.{DriverPlugin, ExecutorPlugin, PluginContext, SparkPlugin}
import org.apache.spark.sql.{DataFrame, SparkSession, SparkSessionExtensions}
import org.apache.spark.sql.catalyst.rules.Rule
import org.apache.spark.sql.execution.{ColumnarRule, FileSourceScanExec, SparkPlan}
import org.apache.spark.sql.execution.adaptive.{AdaptiveSparkPlanExec, QueryStageExec}
import org.apache.spark.sql.execution.datasources.FilePartition
import org.apache.spark.sql.functions.broadcast

private object ProbeTrace {
  val preRules = new AtomicInteger(0)
  val postRules = new AtomicInteger(0)

  /** Traverse through AQE and query-stage wrappers in addition to ordinary SparkPlan children.
    * AdaptiveSparkPlanExec and QueryStageExec are leaf nodes to SparkPlan.collect, but their
    * wrapped plans can contain the FileSourceScanExec nodes this probe needs to inspect.
    */
  def collectFileScans(plan: SparkPlan): Seq[FileSourceScanExec] = {
    val current = plan match {
      case scan: FileSourceScanExec => Seq(scan)
      case _                        => Seq.empty
    }
    val children: Seq[SparkPlan] = plan match {
      case adaptive: AdaptiveSparkPlanExec => Seq(adaptive.executedPlan)
      case stage: QueryStageExec           => Seq(stage.plan)
      case other                           => other.children
    }
    current ++ children.flatMap(collectFileScans)
  }

  def hook(stage: String, plan: SparkPlan): Unit = {
    val scans = collectFileScans(plan)
    stage match {
      case "pre"  => preRules.incrementAndGet()
      case "post" => postRules.incrementAndGet()
      case _      =>
    }
    System.err.println(
      s"[spark-hooks-probe] columnar-stage=$stage scans=${scans.size} root=${plan.nodeName} " +
        s"adaptiveRoot=${plan.isInstanceOf[AdaptiveSparkPlanExec]}"
    )
    scans.foreach { scan =>
      System.err.println(
        s"[spark-hooks-probe] scan output=${scan.output.map(_.name).mkString(",")} " +
          s"partitionFilters=${scan.partitionFilters.size} dataFilters=${scan.dataFilters.size}"
      )
    }
  }
}

private final class ProbeColumnarRule extends ColumnarRule {
  override def preColumnarTransitions: Rule[SparkPlan] = new Rule[SparkPlan] {
    override def apply(plan: SparkPlan): SparkPlan = {
      ProbeTrace.hook("pre", plan)
      plan
    }
  }

  override def postColumnarTransitions: Rule[SparkPlan] = new Rule[SparkPlan] {
    override def apply(plan: SparkPlan): SparkPlan = {
      ProbeTrace.hook("post", plan)
      plan
    }
  }
}

/** Loaded through spark.sql.extensions. */
final class SparkHooksProbeExtensions extends (SparkSessionExtensions => Unit) {
  override def apply(extensions: SparkSessionExtensions): Unit = {
    extensions.injectColumnar(_ => new ProbeColumnarRule)
  }
}

/** Loaded through spark.plugins to observe driver and executor lifecycle callbacks. */
final class SparkHooksProbePlugin extends SparkPlugin {
  override def driverPlugin(): DriverPlugin = new DriverPlugin {
    override def init(
        sparkContext: SparkContext,
        pluginContext: PluginContext
    ): java.util.Map[String, String] = {
      System.err.println(
        s"[spark-hooks-probe] driver-plugin-init appId=${sparkContext.applicationId}"
      )
      java.util.Collections.emptyMap[String, String]()
    }

    override def shutdown(): Unit = {
      System.err.println("[spark-hooks-probe] driver-plugin-shutdown")
    }
  }

  override def executorPlugin(): ExecutorPlugin = new ExecutorPlugin {
    override def init(
        pluginContext: PluginContext,
        extraConf: java.util.Map[String, String]
    ): Unit = {
      System.err.println("[spark-hooks-probe] executor-plugin-init")
    }

    override def shutdown(): Unit = {
      System.err.println("[spark-hooks-probe] executor-plugin-shutdown")
    }
  }
}

object SparkHooksProbeMain {
  private def inspectExecutedScans(label: String, query: DataFrame): Unit = {
    val plan = query.queryExecution.executedPlan
    val scans = ProbeTrace.collectFileScans(plan)

    System.err.println(s"[spark-hooks-probe] $label final-physical-plan:")
    System.err.println(
      s"[spark-hooks-probe] $label root=${plan.nodeName} " +
        s"adaptiveRoot=${plan.isInstanceOf[AdaptiveSparkPlanExec]} discoveredScans=${scans.size}"
    )
    System.err.println(plan.treeString)

    require(
      scans.nonEmpty,
      s"expected at least one FileSourceScanExec for $label; root=${plan.nodeName}"
    )

    scans.zipWithIndex.foreach { case (scan, index) =>
      val partitionFilters = scan.partitionFilters.map(_.toString)
      val hasDynamicPruning = partitionFilters.exists(_.toLowerCase.contains("dynamicpruning"))

      if (label == "dynamic-pruning") {
        require(
          hasDynamicPruning,
          s"Expected DynamicPruning expression in partition filters, got: " +
            partitionFilters.mkString(", ")
        )
      }

      // inputRDD is lazy. Accessing it materializes the scan RDD and its FilePartition list.
      // We intentionally do this only after the action, not from ColumnarRule, so DPP and AQE
      // have had a chance to produce the executed scan.
      val partitions = scan.inputRDD.partitions
      val filePartitions = partitions.collect { case p: FilePartition => p }
      val files = filePartitions.flatMap(_.files)

      if (label == "dynamic-pruning") {
        val observedGroups = files.flatMap { file =>
          """(?:^|/)grp=([^/]+)(?:/|$)""".r
            .findFirstMatchIn(file.filePath.toString)
            .map(_.group(1))
        }.toSet

        val expectedGroups = Set("1", "3", "5")

        require(
          observedGroups == expectedGroups,
          s"Expected only partitions $expectedGroups, got: $observedGroups"
        )
      }

      val wholeFiles = files.count { file =>
        file.start == 0L && file.fileSize >= 0L && file.length == file.fileSize
      }
      val partialOrUnknown = files.length - wholeFiles

      System.err.println(
        s"[spark-hooks-probe] scan=$label-$index taskPartitions=${partitions.length} " +
          s"filePartitions=${filePartitions.length} fileSplits=${files.length} " +
          s"wholeFileSplits=$wholeFiles partialOrUnknown=$partialOrUnknown " +
          s"hasDynamicPruningFilter=$hasDynamicPruning"
      )
      partitionFilters.foreach(filter =>
        System.err.println(s"[spark-hooks-probe] partition-filter=$filter")
      )
      files.take(20).foreach { file =>
        System.err.println(
          s"[spark-hooks-probe] split path=${file.filePath} start=${file.start} " +
            s"length=${file.length} fileSize=${file.fileSize} " +
            s"wholeFile=${file.start == 0L && file.fileSize >= 0L && file.length == file.fileSize}"
        )
      }
    }
  }

  def main(args: Array[String]): Unit = {
    val spark = SparkSession
      .builder()
      .appName("spark-duckdb-spark-hooks-probe")
      .getOrCreate()

    try {
      spark.sparkContext.setLogLevel("WARN")
      spark.conf.set("spark.sql.files.maxPartitionBytes", "4096")
      spark.conf.set("spark.sql.files.openCostInBytes", "0")
      spark.conf.set("spark.sql.optimizer.dynamicPartitionPruning.enabled", "true")

      val root = Files.createTempDirectory("spark-hooks-probe")
      val plainPath = root.resolve("plain-parquet").toString
      val partitionedPath = root.resolve("partitioned-parquet").toString

      spark
        .range(0L, 100000L)
        .selectExpr("CAST(id AS INT) AS id", "CAST(id % 16 AS INT) AS grp")
        .repartition(1)
        .write
        .mode("overwrite")
        .parquet(plainPath)

      val plainQuery = spark.read
        .parquet(plainPath)
        .filter(org.apache.spark.sql.functions.col("id") % 2 === 0)
        .select("id", "grp")

      val plainRows = plainQuery.collect()
      require(plainRows.length == 50000, s"expected 50000 rows, got ${plainRows.length}")
      val plainChecksum = plainRows.iterator.map(_.getInt(0).toLong).sum
      require(plainChecksum == 2499950000L, s"unexpected plain scan checksum: $plainChecksum")
      inspectExecutedScans("plain", plainQuery)

      // A partitioned fact scan joined to a broadcast dimension creates a DPP candidate.
      spark
        .range(0L, 100000L)
        .selectExpr("CAST(id AS INT) AS id", "CAST(id % 16 AS INT) AS grp")
        .repartition(1)
        .write
        .mode("overwrite")
        .partitionBy("grp")
        .parquet(partitionedPath)

      import spark.implicits._
      val selectedGroups = spark
        .range(0L, 16L)
        .filter($"id".isin(1L, 3L, 5L))
        .selectExpr("CAST(id AS INT) AS grp")

      System.err.println("[spark-hooks-probe] selected-groups-optimized-plan:")
      System.err.println(selectedGroups.queryExecution.optimizedPlan.treeString)
      val dppQuery = spark.read
        .parquet(partitionedPath)
        .join(broadcast(selectedGroups), Seq("grp"))
        .select($"id", $"grp")

      val dppRows = dppQuery.collect()
      val expectedDppRows = 18750
      require(
        dppRows.length == expectedDppRows,
        s"expected $expectedDppRows DPP rows, got ${dppRows.length}"
      )
      inspectExecutedScans("dynamic-pruning", dppQuery)

      System.err.println(
        s"[spark-hooks-probe] query-complete plainRows=${plainRows.length} " +
          s"plainChecksum=$plainChecksum dppRows=${dppRows.length} " +
          s"aqe=${spark.conf.get("spark.sql.adaptive.enabled", "unset")} " +
          s"wholeStage=${spark.conf.get("spark.sql.codegen.wholeStage", "unset")} " +
          s"dpp=${spark.conf.get("spark.sql.optimizer.dynamicPartitionPruning.enabled")}"
      )
      System.err.println(
        s"[spark-hooks-probe] hook-counts pre=${ProbeTrace.preRules.get()} " +
          s"post=${ProbeTrace.postRules.get()}"
      )
    } finally {
      spark.stop()
    }
  }
}

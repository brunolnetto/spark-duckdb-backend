package io.github.brunolnetto.sparkduckdb.spikes.arrowexport

import java.sql.DriverManager
import java.util.BitSet

import scala.jdk.CollectionConverters._

import org.apache.arrow.memory.RootAllocator
import org.apache.arrow.vector.FieldVector
import org.apache.arrow.vector.ipc.ArrowReader
import org.apache.spark.sql.vectorized.{ArrowColumnVector, ColumnarBatch, ColumnVector}
import org.duckdb.DuckDBResultSet

/**
 * Executable proof that DuckDB JDBC's Arrow C Data export can be wrapped as Spark ColumnarBatch.
 *
 * The ArrowReader owns/reuses the VectorSchemaRoot. Spark's ColumnarBatch.close() normally closes
 * its ColumnVectors, so the borrowed wrappers below deliberately do not close the FieldVectors.
 * The reader is the single owner and releases them when it is closed.
 */
object DuckDBArrowExportProbe {
  private val expectedRows = 4097
  private val requestedBatchSize = 512L

  private final class BorrowedArrowColumnVector(vector: FieldVector)
      extends ArrowColumnVector(vector) {
    override def close(): Unit = () // VectorSchemaRoot / ArrowReader owns these vectors.
  }

  def main(args: Array[String]): Unit = {
    val allocator = new RootAllocator(Long.MaxValue)
    var connection: java.sql.Connection = null
    var statement: java.sql.Statement = null
    var resultSet: DuckDBResultSet = null
    var reader: ArrowReader = null

    try {
      connection = DriverManager.getConnection("jdbc:duckdb:")
      statement = connection.createStatement()
      val sql =
        """
          |SELECT
          |  CAST(i AS INTEGER) AS id,
          |  CASE WHEN i % 2 = 0 THEN 'even' ELSE 'odd' END AS label,
          |  CASE WHEN i % 3 = 0 THEN CAST(NULL AS INTEGER)
          |       ELSE CAST(i AS INTEGER) END AS optional_id,
          |  (i % 2 = 0) AS active
          |FROM range(0, 4097) AS input(i)
          |""".stripMargin

      resultSet = statement.executeQuery(sql).asInstanceOf[DuckDBResultSet]
      reader = resultSet.arrowExportStream(allocator, requestedBatchSize).asInstanceOf[ArrowReader]

      val seen = new BitSet(expectedRows)
      var rowsRead = 0
      var batchesRead = 0

      while (reader.loadNextBatch()) {
        val root = reader.getVectorSchemaRoot
        val columns: Array[ColumnVector] = root.getFieldVectors.asScala
          .map(vector => new BorrowedArrowColumnVector(vector): ColumnVector)
          .toArray

        val batch = new ColumnarBatch(columns, root.getRowCount)
        try {
          var row = 0
          while (row < batch.numRows()) {
            val id = batch.column(0).getInt(row)
            require(id >= 0 && id < expectedRows, s"id outside expected range: $id")
            require(!seen.get(id), s"duplicate id from Arrow stream: $id")
            seen.set(id)

            val label = batch.column(1).getUTF8String(row).toString
            require(label == (if (id % 2 == 0) "even" else "odd"), s"bad label for $id: $label")

            val optional = batch.column(2)
            if (id % 3 == 0) {
              require(optional.isNullAt(row), s"expected NULL for optional_id at id=$id")
            } else {
              require(!optional.isNullAt(row), s"unexpected NULL for optional_id at id=$id")
              require(optional.getInt(row) == id, s"bad optional_id for id=$id")
            }

            require(
              batch.column(3).getBoolean(row) == (id % 2 == 0),
              s"bad boolean for id=$id"
            )
            rowsRead += 1
            row += 1
          }
          batchesRead += 1
          System.err.println(
            s"[duckdb-arrow-probe] batch=$batchesRead rows=${batch.numRows()} " +
              s"schema=${root.getSchema}"
          )
        } finally {
          batch.close()
        }
      }

      require(rowsRead == expectedRows, s"expected $expectedRows rows, got $rowsRead")
      require(seen.cardinality() == expectedRows, "one or more ids are missing")
      require(batchesRead > 1, s"expected multiple streamed batches, got $batchesRead")

      val allocatedBeforeClose = allocator.getAllocatedMemory
      reader.close()
      reader = null
      resultSet.close()
      resultSet = null
      val allocatedAfterClose = allocator.getAllocatedMemory
      require(
        allocatedAfterClose == 0L,
        s"Arrow allocator still owns $allocatedAfterClose bytes after reader/result close"
      )

      System.err.println(
        s"[duckdb-arrow-probe] SUCCESS rows=$rowsRead batches=$batchesRead " +
          s"allocatorBeforeClose=$allocatedBeforeClose allocatorAfterClose=$allocatedAfterClose"
      )
    } finally {
      // The reader owns the imported C Data stream and VectorSchemaRoot. Close it before
      // releasing the originating JDBC result, connection and Arrow allocator.
      try {
        if (reader != null) reader.close()
      } finally {
        try {
          if (resultSet != null) resultSet.close()
        } finally {
          try {
            if (statement != null) statement.close()
          } finally {
            try {
              if (connection != null) connection.close()
            } finally {
              allocator.close()
            }
          }
        }
      }
    }
  }
}

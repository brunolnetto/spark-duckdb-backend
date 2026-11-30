package io.github.brunolnetto.sparkduckdb.build

import org.scalatest.funsuite.AnyFunSuite

final class BuildContractSpec extends AnyFunSuite {
  test("the build uses the Scala 2.13 binary line pinned for Spark 4.1.4") {
    assert(scala.util.Properties.versionNumberString.startsWith("2.13."))
  }

  test("the runtime baseline is Java 17 or newer") {
    val feature = Runtime.version().feature()
    assert(feature >= 17)
  }
}

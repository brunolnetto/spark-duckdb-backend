package io.github.brunolnetto.sparkduckdb.translate

import org.apache.spark.sql.catalyst.expressions._
import org.apache.spark.sql.types._
import org.scalatest.funsuite.AnyFunSuite

final class SqlExpressionTranslatorSpec extends AnyFunSuite {
  private def attribute(name: String, dataType: DataType = IntegerType): AttributeReference =
    AttributeReference(name, dataType)()

  test("quotes identifiers, including reserved words and embedded quotes") {
    val expression = EqualTo(attribute("select"), Literal(1))

    assert(SqlExpressionTranslator.translate(expression).contains("(\"select\" = 1)"))
    assert(
      SqlExpressionTranslator
        .translate(EqualTo(attribute("a\"b"), Literal(1)))
        .contains("(\"a\"\"b\" = 1)")
    )
  }

  test("maps null-safe equality to IS NOT DISTINCT FROM") {
    val expression = EqualNullSafe(attribute("id"), Literal.create(null, IntegerType))

    assert(
      SqlExpressionTranslator
        .translate(expression)
        .contains("(\"id\" IS NOT DISTINCT FROM CAST(NULL AS INTEGER))")
    )
  }

  test("preserves boolean composition and null predicates") {
    val expression =
      And(IsNotNull(attribute("age")), GreaterThan(attribute("age"), Literal(18)))

    assert(
      SqlExpressionTranslator
        .translate(expression)
        .contains("((\"age\" IS NOT NULL) AND (\"age\" > 18))")
    )
  }

  test("translates IN literals including typed nulls") {
    val expression =
      In(attribute("id"), Seq(Literal(1), Literal(2), Literal.create(null, IntegerType)))

    assert(
      SqlExpressionTranslator
        .translate(expression)
        .contains("(\"id\" IN (1, 2, CAST(NULL AS INTEGER)))")
    )
  }

  test("renders IN sets deterministically") {
    val expression = InSet(attribute("id"), Set[Any](3, 1, 2))
    val result = SqlExpressionTranslator.translate(expression).toOption.get

    assert(result == "(\"id\" IN (1, 2, 3))")
  }

  test("escapes string literal quotes and backslashes") {
    val expression = EqualTo(attribute("name", StringType), Literal("x' OR 1=1 --"))

    assert(
      SqlExpressionTranslator
        .translate(expression)
        .contains("(\"name\" = E'x'' OR 1=1 --')")
    )
  }

  test("rejects string literals containing NUL until bound parameters are available") {
    val expression = EqualTo(attribute("name", StringType), Literal("a\u0000b"))

    assert(SqlExpressionTranslator.translate(expression).isLeft)
  }

  test("rejects casts, arithmetic and unsupported data types") {
    val cast = Cast(attribute("id"), LongType)
    val arithmetic = Add(attribute("id"), Literal(1))
    val decimal = EqualTo(
      attribute("amount", DecimalType(10, 2)),
      Literal.create(new java.math.BigDecimal("1.00"), DecimalType(10, 2))
    )

    assert(SqlExpressionTranslator.translate(cast).isLeft)
    assert(SqlExpressionTranslator.translate(arithmetic).isLeft)
    assert(SqlExpressionTranslator.translate(decimal).isLeft)
  }

  test("rejects IN lists containing non-literal expressions") {
    val expression = In(attribute("id"), Seq(attribute("other")))

    assert(SqlExpressionTranslator.translate(expression).isLeft)
  }
}

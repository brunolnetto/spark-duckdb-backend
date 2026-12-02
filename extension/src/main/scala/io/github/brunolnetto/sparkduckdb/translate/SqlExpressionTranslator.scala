package io.github.brunolnetto.sparkduckdb.translate

import java.time.LocalDate

import org.apache.spark.sql.catalyst.expressions._
import org.apache.spark.sql.types._
import org.apache.spark.unsafe.types.UTF8String

final case class TranslationFailure(expression: String, reason: String) {
  override def toString: String = s"$expression: $reason"
}

/** Conservative Catalyst-expression to DuckDB SQL translator.
  *
  * Unsupported expressions are explicit planning-time failures: callers must fall back to Spark
  * rather than emit partially translated SQL.
  */
object SqlExpressionTranslator {
  def translate(expression: Expression): Either[TranslationFailure, String] =
    toSqlExpr(expression).map(SqlRenderer.render)

  private[translate] def toSqlExpr(
      expression: Expression
  ): Either[TranslationFailure, SqlExpr] = expression match {
    case alias: Alias =>
      toSqlExpr(alias.child)

    case attribute: AttributeReference =>
      if (supportedType(attribute.dataType))
        scala.util.Right(SqlIdentifier(attribute.name))
      else unsupported(expression, s"unsupported attribute type ${attribute.dataType}")

    case literal: Literal =>
      literalSql(literal)

    case EqualTo(left, right) =>
      binary("=", left, right)
    case LessThan(left, right) =>
      binary("<", left, right)
    case LessThanOrEqual(left, right) =>
      binary("<=", left, right)
    case GreaterThan(left, right) =>
      binary(">", left, right)
    case GreaterThanOrEqual(left, right) =>
      binary(">=", left, right)
    case EqualNullSafe(left, right) =>
      binary("IS NOT DISTINCT FROM", left, right)

    case And(left, right) =>
      booleanBinary("AND", left, right)
    case Or(left, right) =>
      booleanBinary("OR", left, right)
    case Not(child) =>
      if (child.dataType == BooleanType)
        toSqlExpr(child).map(SqlUnary("NOT", _))
      else unsupported(expression, "NOT requires a boolean child")

    case IsNull(child) =>
      toSqlExpr(child).map(SqlIsNull(_, negated = false))
    case IsNotNull(child) =>
      toSqlExpr(child).map(SqlIsNull(_, negated = true))

    case In(child, list) =>
      inList(expression, child, list)
    case InSet(child, values) =>
      val literals = values.toSeq.map(value => Literal.create(value, child.dataType))
      inList(expression, child, literals).map {
        case SqlIn(translatedChild, translatedValues) =>
          SqlIn(translatedChild, translatedValues.sortBy(SqlRenderer.render))
        case other => other
      }

    case other =>
      unsupported(other, "expression is outside the version-1 translation allowlist")
  }

  private def binary(
      operator: String,
      left: Expression,
      right: Expression
  ): Either[TranslationFailure, SqlExpr] = {
    if (left.dataType != right.dataType)
      unsupported(
        BinaryExpressionName(operator),
        s"operand types differ: ${left.dataType} versus ${right.dataType}"
      )
    else if (!supportedType(left.dataType))
      unsupported(
        BinaryExpressionName(operator),
        s"unsupported operand type ${left.dataType}"
      )
    else
      for {
        translatedLeft <- toSqlExpr(left)
        translatedRight <- toSqlExpr(right)
      } yield SqlBinary(operator, translatedLeft, translatedRight)
  }

  private def booleanBinary(
      operator: String,
      left: Expression,
      right: Expression
  ): Either[TranslationFailure, SqlExpr] =
    if (left.dataType != BooleanType || right.dataType != BooleanType)
      unsupported(
        BinaryExpressionName(operator),
        s"$operator requires boolean operands"
      )
    else
      for {
        translatedLeft <- toSqlExpr(left)
        translatedRight <- toSqlExpr(right)
      } yield SqlBinary(operator, translatedLeft, translatedRight)

  private def inList(
      owner: Expression,
      child: Expression,
      list: Seq[Expression]
  ): Either[TranslationFailure, SqlExpr] = {
    if (!supportedType(child.dataType))
      unsupported(owner, s"IN does not support ${child.dataType}")
    else if (!list.forall(_.isInstanceOf[Literal]))
      unsupported(owner, "IN values must all be literals")
    else if (!list.forall(_.dataType == child.dataType))
      unsupported(owner, "IN literal types must match the child type")
    else {
      toSqlExpr(child).flatMap { translatedChild =>
        val translated = list.map(toSqlExpr)
        translated.collectFirst { case scala.util.Left(error) => error } match {
          case Some(error) => scala.util.Left(error)
          case None        =>
            scala.util.Right(
              SqlIn(
                translatedChild,
                translated.collect { case scala.util.Right(value) =>
                  value
                }
              )
            )
        }
      }
    }
  }

  private def literalSql(literal: Literal): Either[TranslationFailure, SqlExpr] = {
    val dataType = literal.dataType
    if (!supportedType(dataType))
      unsupported(literal, s"unsupported literal type $dataType")
    else if (literal.value == null)
      scala.util.Right(SqlLiteral(s"CAST(NULL AS ${sqlType(dataType)})"))
    else {
      val sql = dataType match {
        case BooleanType =>
          if (literal.value.asInstanceOf[Boolean]) "TRUE" else "FALSE"
        case ByteType | ShortType | IntegerType | LongType =>
          literal.value.toString
        case StringType =>
          val value = literal.value match {
            case text: UTF8String => text.toString
            case other            => other.toString
          }
          if (value.indexOf('\u0000') >= 0)
            return unsupported(literal, "string literals containing NUL require a bound parameter")
          "E'" + value.replace("\\", "\\\\").replace("'", "''") + "'"
        case DateType =>
          val days = literal.value.asInstanceOf[Int]
          s"DATE '${LocalDate.ofEpochDay(days.toLong)}'"
        case _ =>
          return unsupported(literal, s"unsupported literal type $dataType")
      }
      scala.util.Right(SqlLiteral(sql))
    }
  }

  private def supportedType(dataType: DataType): Boolean =
    dataType match {
      case BooleanType | ByteType | ShortType | IntegerType | LongType | DateType => true
      // Equality with StringType intentionally excludes non-binary collations.
      case StringType => true
      case _          => false
    }

  private def sqlType(dataType: DataType): String = dataType match {
    case BooleanType => "BOOLEAN"
    case ByteType    => "TINYINT"
    case ShortType   => "SMALLINT"
    case IntegerType => "INTEGER"
    case LongType    => "BIGINT"
    case StringType  => "VARCHAR"
    case DateType    => "DATE"
    case other       => throw new IllegalArgumentException(s"Unsupported SQL type: $other")
  }

  private def unsupported[A](
      expression: Expression,
      reason: String
  ): Either[TranslationFailure, A] =
    scala.util.Left(TranslationFailure(expression.getClass.getSimpleName, reason))

  private def unsupported[A](
      expression: String,
      reason: String
  ): Either[TranslationFailure, A] =
    scala.util.Left(TranslationFailure(expression, reason))

  private def BinaryExpressionName(operator: String): String = s"binary operator $operator"
}

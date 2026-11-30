package io.github.brunolnetto.sparkduckdb.translate

private[translate] sealed trait SqlExpr
private[translate] final case class SqlIdentifier(value: String) extends SqlExpr
private[translate] final case class SqlLiteral(value: String) extends SqlExpr
private[translate] final case class SqlUnary(operator: String, child: SqlExpr) extends SqlExpr
private[translate] final case class SqlBinary(operator: String, left: SqlExpr, right: SqlExpr)
    extends SqlExpr
private[translate] final case class SqlIsNull(child: SqlExpr, negated: Boolean) extends SqlExpr
private[translate] final case class SqlIn(child: SqlExpr, values: Seq[SqlExpr]) extends SqlExpr

private[translate] object SqlRenderer {
  def render(expression: SqlExpr): String = expression match {
    case SqlIdentifier(value) =>
      "\"" + value.replace("\"", "\"\"") + "\""
    case SqlLiteral(value) => value
    case SqlUnary(operator, child) =>
      s"($operator ${render(child)})"
    case SqlBinary(operator, left, right) =>
      s"(${render(left)} $operator ${render(right)})"
    case SqlIsNull(child, negated) =>
      s"(${render(child)} IS ${if (negated) "NOT " else ""}NULL)"
    case SqlIn(_, values) if values.isEmpty =>
      "FALSE"
    case SqlIn(child, values) =>
      s"(${render(child)} IN (${values.map(render).mkString(", ")}))"
  }
}

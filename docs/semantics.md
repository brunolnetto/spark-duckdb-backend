# SQL translation semantics

This document describes the conservative version-1 Catalyst-expression allowlist. A rejected expression must cause planning-time fallback; it must never be partially emitted or fail over silently during task execution.

## Supported expression forms

| Catalyst expression | DuckDB SQL | Constraints |
|---|---|---|
| `AttributeReference` | quoted identifier | Supported data types only |
| `Alias` | translated child | Alias naming is handled by the projection layer |
| `Literal` | typed SQL literal | Supported data types only |
| `EqualTo`, `LessThan`, `LessThanOrEqual`, `GreaterThan`, `GreaterThanOrEqual` | corresponding comparison | Both operands must have the same supported type |
| `EqualNullSafe` | `IS NOT DISTINCT FROM` | Both operands must have the same supported type |
| `And`, `Or`, `Not` | SQL boolean operators | Boolean operands only |
| `IsNull`, `IsNotNull` | SQL null predicate | Supported child type |
| `In`, `InSet` | `IN (...)` | Values must be literals; null values are retained |

Supported types are boolean, byte, short, integer, long, binary-collated string and date. Type support is intentionally exact: casts, arithmetic, functions, floating point, decimal, binary, timestamps, intervals, nested types and non-binary string collations fall back.

## SQL safety

- Identifiers use DuckDB double-quoted identifier syntax; embedded double quotes are doubled.
- String literals use escape-string syntax; backslashes are escaped and single quotes are doubled.
- Typed nulls are emitted as `CAST(NULL AS ...)`, avoiding an untyped null in comparison contexts.
- NUL-containing string literals are rejected until the execution layer supports bound parameters. The caller must fall back rather than interpolate them.
- No Catalyst `Expression.sql` output is used as SQL input.

## Three-valued logic

SQL `AND`, `OR`, `NOT`, null predicates, `IN` and `IS NOT DISTINCT FROM` are used to preserve Spark's three-valued predicate semantics for the supported types. In-list nulls are not discarded. Empty `IN` sets render as `FALSE`, matching Catalyst's empty-set behavior.

## Known boundary

This translator only handles individual expressions. It does not establish scan eligibility, projection alias binding, SQL statement construction, parameter binding, ANSI-mode equivalence for unsupported operations, or physical-plan fallback integration. Those remain separate implementation responsibilities.

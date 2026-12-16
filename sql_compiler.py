"""SQL dialect compilation and PostgreSQL execution for compatibility patches."""

from __future__ import annotations

from dataclasses import dataclass
import difflib
import os
import ssl
from typing import Any


MAX_SQL_BYTES = 10_000_000
MAX_RESULT_ROWS = 1000
_DIALECTS = {
    "mysql": "mysql",
    "postgres": "postgres",
    "postgresql": "postgres",
}


@dataclass(frozen=True)
class SQLCompilation:
    source: str
    target: str
    statements: tuple[str, ...]
    target_statements: tuple[str, ...]
    transformations: tuple[str, ...]
    findings: tuple[tuple[str, str], ...] = ()

    @property
    def status(self) -> str:
        return "blocked" if self.findings else "candidate"


class SQLCompilationError(RuntimeError):
    pass


def compile_sql(source: str, target: str, sql: str) -> SQLCompilation:
    """Parse source SQL into an AST and generate target SQL, failing closed."""
    source_name = source.strip().lower()
    target_name = target.strip().lower()
    if source_name not in _DIALECTS or target_name not in _DIALECTS or source_name == target_name:
        raise ValueError(f"Par não suportado pelo compilador: {source} → {target}.")
    if len(sql.encode("utf-8")) > MAX_SQL_BYTES:
        raise ValueError(f"SQL excede o limite de {MAX_SQL_BYTES // 1_000_000} MB do compilador.")
    try:
        import sqlglot
        from sqlglot import exp
        from sqlglot.errors import ErrorLevel, ParseError, UnsupportedError
    except ImportError as exc:
        raise SQLCompilationError(
            "O compilador SQL não está instalado. Reinstale Clip K para incluir SQLGlot."
        ) from exc

    try:
        expressions = sqlglot.parse(
            sql, read=_DIALECTS[source_name], error_level=ErrorLevel.IMMEDIATE
        )
        if not expressions or any(expression is None for expression in expressions):
            raise ParseError("Nenhuma instrução SQL completa foi encontrada.")
        if any(isinstance(expression, exp.Command) for expression in expressions):
            raise ParseError("A origem contém uma instrução que o parser não reconheceu como AST SQL.")
        source_statements = tuple(
            expression.sql(dialect=_DIALECTS[source_name], pretty=True)
            for expression in expressions
        )
        generated = tuple(
            expression.sql(
                dialect=_DIALECTS[target_name],
                pretty=True,
                unsupported_level=ErrorLevel.RAISE,
            )
            for expression in expressions
        )
    except (ParseError, UnsupportedError) as exc:
        raise SQLCompilationError(str(exc)) from exc

    if not generated or any(not statement.strip() for statement in generated):
        raise SQLCompilationError("O compilador não gerou SQL executável para todas as instruções.")
    diff_lines: list[str] = []
    for index, (original, generated_sql) in enumerate(zip(source_statements, generated), start=1):
        diff_lines.extend(difflib.unified_diff(
            original.splitlines(), generated_sql.splitlines(),
            fromfile=f"source:{source_name} statement {index}",
            tofile=f"target:{target_name} statement {index}",
            lineterm="",
        ))
    transformations = (
        f"Parser {source_name} → AST SQL; gerador {target_name} produziu {len(generated)} instrução(ões).",
        "A fonte não foi alterada. A saída precisa ser validada pelo servidor de destino.",
        *diff_lines,
    )
    return SQLCompilation(source_name, target_name, source_statements, generated, transformations)


def execute_postgresql(statements: tuple[str, ...] | list[str]) -> list[dict[str, Any]]:
    """Run compiled statements in one PostgreSQL transaction using environment credentials."""
    try:
        import psycopg
    except ImportError as exc:
        raise RuntimeError(
            "Driver PostgreSQL ausente. Instale o extra do Clip K: pip install '.[postgres]'"
        ) from exc
    required = ("CLIPK_POSTGRES_HOST", "CLIPK_POSTGRES_USER", "CLIPK_POSTGRES_DATABASE")
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise RuntimeError("Configuração ausente no ambiente: " + ", ".join(missing))
    kwargs: dict[str, Any] = {
        "host": os.environ["CLIPK_POSTGRES_HOST"],
        "port": int(os.environ.get("CLIPK_POSTGRES_PORT", "5432")),
        "user": os.environ["CLIPK_POSTGRES_USER"],
        "password": os.environ.get("CLIPK_POSTGRES_PASSWORD", ""),
        "dbname": os.environ["CLIPK_POSTGRES_DATABASE"],
        "connect_timeout": 8,
    }
    sslmode = os.environ.get("CLIPK_POSTGRES_SSLMODE", "verify-full")
    kwargs["sslmode"] = sslmode
    if sslmode == "verify-full" and os.environ.get("CLIPK_POSTGRES_SSLROOTCERT"):
        kwargs["sslrootcert"] = os.environ["CLIPK_POSTGRES_SSLROOTCERT"]

    try:
        connection = psycopg.connect(**kwargs)
    except Exception as exc:
        raise RuntimeError(f"Conexão PostgreSQL falhou ({type(exc).__name__}): {exc}") from exc

    results: list[dict[str, Any]] = []
    try:
        with connection.cursor() as cursor:
            for index, statement in enumerate(statements, start=1):
                cursor.execute(statement)
                rows = cursor.fetchmany(MAX_RESULT_ROWS + 1) if cursor.description else []
                results.append({
                    "statement": index,
                    "row_count": cursor.rowcount,
                    "columns": [column.name for column in cursor.description] if cursor.description else [],
                    "rows": rows[:MAX_RESULT_ROWS],
                    "rows_truncated": len(rows) > MAX_RESULT_ROWS,
                })
        connection.commit()
        return results
    except Exception as exc:
        connection.rollback()
        raise RuntimeError(
            f"PostgreSQL rejeitou uma instrução; transação revertida ({type(exc).__name__}): {exc}"
        ) from exc
    finally:
        connection.close()

"""Conservative SQL dialect checks and pass-through execution adapters."""

from __future__ import annotations

from dataclasses import dataclass
import os
import re
import ssl
from typing import Any, Callable


@dataclass(frozen=True)
class Finding:
    feature: str
    message: str


@dataclass(frozen=True)
class CompatibilityReport:
    source: str
    target: str
    status: str
    findings: tuple[Finding, ...]
    statements: tuple[str, ...]
    adapted_statements: tuple[str, ...] = ()
    transformations: tuple[str, ...] = ()


@dataclass(frozen=True)
class CompatibilityModule:
    identifier: str
    source: str
    target: str
    label: str
    mode: str
    summary: str
    analyze: Callable[[str], CompatibilityReport]
    execute: Callable[[str], list[dict[str, Any]]]


SUPPORTED_PAIR = ("postgresql", "mysql")
MAX_SQL_BYTES = 1_000_000
MAX_RESULT_ROWS = 1000


def analyze_sql(source: str, target: str, sql: str) -> CompatibilityReport:
    pair = (source.lower(), target.lower())
    if pair != SUPPORTED_PAIR:
        raise ValueError(f"Este módulo ainda não implementa o par {source} → {target}.")
    if len(sql.encode("utf-8")) > MAX_SQL_BYTES:
        raise ValueError("Arquivo SQL excede o limite de 1 MB do protótipo.")
    tokens, operators, statements = _lex(sql)
    words = [token.upper() for kind, token in tokens if kind == "word"]
    findings: list[Finding] = []

    forbidden = {
        "ILIKE": "ILIKE tem comparação sem distinção de caixa própria do PostgreSQL.",
        "SERIAL": "SERIAL depende de sequências e regras de identidade diferentes.",
        "BIGSERIAL": "BIGSERIAL depende de sequências e regras de identidade diferentes.",
        "SMALLSERIAL": "SMALLSERIAL depende de sequências e regras de identidade diferentes.",
        "JSONB": "JSONB não é equivalente ao tipo JSON do MySQL.",
        "BYTEA": "BYTEA não é equivalente a BLOB sem conversão de tipo e funções.",
        "RETURNING": "RETURNING não é suportado uniformemente pelo MySQL em todas as operações/versões.",
        "ARRAY": "Arrays SQL do PostgreSQL não têm tipo equivalente nativo geral no MySQL.",
        "SIMILAR": "SIMILAR TO usa semântica de padrão do PostgreSQL.",
        "REGCLASS": "regclass é um tipo específico do PostgreSQL.",
        "REGTYPE": "regtype é um tipo específico do PostgreSQL.",
        "DO": "Blocos DO e PL/pgSQL não são executados diretamente pelo MySQL.",
        "SEQUENCE": "Sequências PostgreSQL exigem adaptação de identidade e concorrência.",
        "DISTINCT": "DISTINCT ON é uma extensão PostgreSQL quando seguido de ON.",
    }
    for word, message in forbidden.items():
        if word in words:
            if word != "DISTINCT" or _has_sequence(words, ["DISTINCT", "ON"]):
                findings.append(Finding(word, message))
    for sequence, feature, message in (
        (["ON", "CONFLICT"], "ON CONFLICT", "ON CONFLICT exige revisão de conflito/concorrência para MySQL."),
        (["CREATE", "TYPE"], "CREATE TYPE", "CREATE TYPE enum/composite não é equivalente no MySQL."),
        (["CREATE", "SEQUENCE"], "CREATE SEQUENCE", "Sequências PostgreSQL não são equivalentes a AUTO_INCREMENT."),
        (["CREATE", "FUNCTION"], "CREATE FUNCTION", "Funções armazenadas usam linguagens e semânticas diferentes."),
        (["GENERATED", "ALWAYS", "AS", "IDENTITY"], "IDENTITY", "Identidade gerada precisa validar versão, chave e semântica do MySQL."),
        (["FOR", "UPDATE", "SKIP", "LOCKED"], "SKIP LOCKED", "SKIP LOCKED possui diferenças de suporte e concorrência por versão."),
    ):
        if _has_sequence(words, sequence):
            findings.append(Finding(feature, message))
    if operators:
        for operator in sorted(operators):
            findings.append(Finding(operator, f"Operador PostgreSQL '{operator}' não tem equivalência pass-through confirmada."))
    if any(kind == "dollar_string" for kind, _ in tokens):
        findings.append(Finding("dollar-quoted string", "Strings dollar-quoted não são delimitadores de string do MySQL."))
    if any(kind == "quoted_identifier" for kind, _ in tokens):
        findings.append(Finding('identifier "..."', "Aspas duplas podem ser identificador ou string conforme o modo SQL do MySQL."))
    if any(kind == "backtick_identifier" for kind, _ in tokens):
        findings.append(Finding("backtick identifier", "Identificadores com crase são sintaxe MySQL, não PostgreSQL."))
    if any(kind == "escape_string" for kind, _ in tokens):
        findings.append(Finding("E'...' strict string", "Strings E do PostgreSQL têm regras de escape que precisam de validação no MySQL."))
    if not statements:
        findings.append(Finding("empty input", "O arquivo não contém instruções SQL executáveis."))

    unique = tuple(dict.fromkeys(findings))
    adapted_statements: list[str] = []
    transformations: list[str] = []
    for statement in statements:
        command = _leading_command(statement)
        if command != "SELECT":
            unique += (Finding(command or "unknown statement", "O primeiro adaptador aceita somente consultas SELECT simples; escrita/DDL exige um módulo e testes próprios."),)
        upper = statement.upper()
        for marker, description in (
            (" INTO OUTFILE", "SELECT INTO OUTFILE pode gravar arquivos no servidor MySQL."),
            (" INTO DUMPFILE", "SELECT INTO DUMPFILE pode gravar arquivos no servidor MySQL."),
            (" FOR UPDATE", "FOR UPDATE adquire bloqueios e tem semântica de concorrência específica."),
            (" LOCK IN SHARE MODE", "LOCK IN SHARE MODE adquire bloqueios e tem semântica de concorrência específica."),
        ):
            if marker in upper:
                unique += (Finding(marker.strip(), description),)
        adapted, actions, adaptation_findings = _adapt_postgresql_statement(statement)
        adapted_statements.append(adapted)
        transformations.extend(actions)
        unique += adaptation_findings
    unique = tuple(dict.fromkeys(unique))
    return CompatibilityReport(
        source=pair[0], target=pair[1],
        status="blocked" if unique else "candidate",
        findings=unique, statements=tuple(statements),
        adapted_statements=tuple(adapted_statements),
        transformations=tuple(dict.fromkeys(transformations)),
    )


def run_mysql_passthrough(sql: str) -> list[dict[str, Any]]:
    """Send separately delimited SQL statements unchanged to a configured MySQL server."""
    return _run_mysql_statements(_split_sql(sql))


def run_mysql_compatible(sql: str) -> list[dict[str, Any]]:
    """Execute a checked PostgreSQL subset after supported in-memory adaptations."""
    report = analyze_sql("postgresql", "mysql", sql)
    if report.status != "candidate":
        features = ", ".join(item.feature for item in report.findings)
        raise RuntimeError(f"SQL bloqueado pelo módulo PostgreSQL → MySQL: {features}")
    return _run_mysql_statements(report.adapted_statements)


def _run_mysql_statements(statements: tuple[str, ...] | list[str]) -> list[dict[str, Any]]:
    try:
        import pymysql  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError("O driver opcional PyMySQL não está instalado. Instale-o no ambiente do Clip K para habilitar esse adaptador.") from exc
    required = ("CLIPK_MYSQL_HOST", "CLIPK_MYSQL_USER", "CLIPK_MYSQL_DATABASE")
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise RuntimeError("Configuração ausente no ambiente: " + ", ".join(missing))
    try:
        tls_context = ssl.create_default_context(cafile=os.environ.get("CLIPK_MYSQL_SSL_CA"))
        connection = pymysql.connect(
            host=os.environ["CLIPK_MYSQL_HOST"],
            port=int(os.environ.get("CLIPK_MYSQL_PORT", "3306")),
            user=os.environ["CLIPK_MYSQL_USER"],
            password=os.environ.get("CLIPK_MYSQL_PASSWORD", ""),
            database=os.environ["CLIPK_MYSQL_DATABASE"],
            connect_timeout=5,
            read_timeout=30,
            write_timeout=30,
            autocommit=False,
            ssl=tls_context,
        )
    except Exception as exc:
        raise RuntimeError(f"Não foi possível conectar ao MySQL ({type(exc).__name__}): {exc}") from exc
    results: list[dict[str, Any]] = []
    try:
        with connection.cursor() as cursor:
            for index, statement in enumerate(statements, start=1):
                cursor.execute(statement)  # This is target SQL, possibly adapted in memory.
                fetched_rows = cursor.fetchmany(MAX_RESULT_ROWS + 1) if cursor.description else []
                rows_truncated = len(fetched_rows) > MAX_RESULT_ROWS
                rows = fetched_rows[:MAX_RESULT_ROWS]
                results.append({
                    "statement": index,
                    "row_count": cursor.rowcount,
                    "columns": [column[0] for column in cursor.description] if cursor.description else [],
                    "rows": rows,
                    "rows_truncated": rows_truncated,
                })
        connection.commit()
        return results
    except Exception as exc:
        connection.rollback()
        raise RuntimeError(f"MySQL rejeitou uma instrução; transação revertida quando suportado ({type(exc).__name__}): {exc}") from exc
    finally:
        connection.close()


def execute_mysql_statements(statements: tuple[str, ...] | list[str]) -> list[dict[str, Any]]:
    """Execute generated target statements with the configured verified-TLS MySQL adapter."""
    return _run_mysql_statements(statements)


def _has_sequence(words: list[str], sequence: list[str]) -> bool:
    size = len(sequence)
    return any(words[index:index + size] == sequence for index in range(len(words) - size + 1))


def _leading_command(statement: str) -> str:
    cleaned = re.sub(r"(?s)/\*.*?\*/|--[^\r\n]*", " ", statement).lstrip()
    match = re.match(r"([A-Za-z_]+)", cleaned)
    return match.group(1).upper() if match else ""


def _lex(sql: str) -> tuple[list[tuple[str, str]], set[str], list[str]]:
    """Tokenize enough SQL to ignore quoted text/comments and split statements safely."""
    tokens: list[tuple[str, str]] = []
    operators: set[str] = set()
    statements: list[str] = []
    start = 0
    i = 0
    length = len(sql)
    while i < length:
        if sql.startswith("--", i):
            end = sql.find("\n", i + 2)
            i = length if end < 0 else end + 1
            continue
        if sql.startswith("/*", i):
            i = _skip_block_comment(sql, i)
            continue
        if sql[i] == ";":
            statement = sql[start:i].strip()
            if statement and _has_sql_token(statement):
                statements.append(statement)
            start = i + 1
            i += 1
            continue
        if sql[i] == "'":
            i = _skip_quoted(sql, i, "'")
            continue
        if sql[i] in "eE" and i + 1 < length and sql[i + 1] == "'":
            tokens.append(("escape_string", "E'...'"))
            i = _skip_quoted(sql, i + 1, "'")
            continue
        if sql[i] == '"':
            tokens.append(("quoted_identifier", '"..."'))
            i = _skip_quoted(sql, i, '"')
            continue
        if sql[i] == "`":
            tokens.append(("backtick_identifier", "`...`"))
            i = _skip_quoted(sql, i, "`")
            continue
        if sql[i] == "$":
            match = re.match(r"\$[A-Za-z_][A-Za-z0-9_]*\$|\$\$", sql[i:])
            if match:
                delimiter = match.group(0)
                end = sql.find(delimiter, i + len(delimiter))
                if end < 0:
                    tokens.append(("dollar_string", delimiter))
                    i = length
                else:
                    tokens.append(("dollar_string", delimiter))
                    i = end + len(delimiter)
                continue
        if sql.startswith(("::", "->>", "->", "#>>", "#>", "@>", "<@", "?|", "?&", "!~*", "!~", "~*"), i):
            operator = next(op for op in ("!~*", "#>>", "->>", "?|", "?&", "!~", "~*", "::", "->", "#>", "@>", "<@") if sql.startswith(op, i))
            operators.add(operator)
            tokens.append(("operator", operator))
            i += len(operator)
            continue
        if sql[i].isalpha() or sql[i] == "_":
            match = re.match(r"[A-Za-z_][A-Za-z0-9_$]*", sql[i:])
            assert match
            value = match.group(0)
            tokens.append(("word", value))
            i += len(value)
            continue
        i += 1
    tail = sql[start:].strip()
    if tail and _has_sql_token(tail):
        statements.append(tail)
    return tokens, operators, statements


def _skip_quoted(sql: str, start: int, quote: str) -> int:
    i = start + 1
    while i < len(sql):
        if sql[i] == quote:
            if i + 1 < len(sql) and sql[i + 1] == quote:
                i += 2
                continue
            return i + 1
        if sql[i] == "\\" and quote == "'":
            i += 2
        else:
            i += 1
    return len(sql)


def _skip_block_comment(sql: str, start: int) -> int:
    depth, i = 1, start + 2
    while i < len(sql) and depth:
        if sql.startswith("/*", i):
            depth += 1
            i += 2
        elif sql.startswith("*/", i):
            depth -= 1
            i += 2
        else:
            i += 1
    return i


def _has_sql_token(statement: str) -> bool:
    without_comments = re.sub(r"(?s)/\*.*?\*/|--[^\r\n]*", "", statement)
    return bool(re.search(r"[A-Za-z0-9_]", without_comments))


def _split_sql(sql: str) -> list[str]:
    return _lex(sql)[2]


def _adapt_postgresql_statement(statement: str) -> tuple[str, tuple[str, ...], tuple[Finding, ...]]:
    """Apply only exact, token-aware PostgreSQL-to-MySQL adaptations."""
    words = _word_spans(statement)
    replacements: list[tuple[int, int]] = []
    findings: list[Finding] = []
    actions: list[str] = []
    for index in range(len(words) - 1):
        limit_word, limit_start, limit_end, depth = words[index]
        all_word, all_start, all_end, all_depth = words[index + 1]
        if (limit_word != "LIMIT" or all_word != "ALL" or depth != all_depth
                or not _only_sql_trivia(statement, limit_end, all_start)):
            continue
        offset_after = any(
            word in {"OFFSET", "FETCH"} and token_depth == depth
            for word, _, _, token_depth in words[index + 2:]
        )
        if offset_after:
            findings.append(Finding(
                "LIMIT ALL with OFFSET/FETCH",
                "A remoção de LIMIT ALL com OFFSET/FETCH não é adaptada neste módulo; a consulta foi bloqueada.",
            ))
            continue
        replacements.extend(((limit_start, limit_end), (all_start, all_end)))
        actions.append("LIMIT ALL removido: a consulta sem LIMIT mantém o significado de resultado ilimitado.")

    if not replacements:
        return statement, tuple(actions), tuple(findings)
    chars = list(statement)
    for start, end in replacements:
        for index in range(start, end):
            chars[index] = " "
    return "".join(chars), tuple(actions), tuple(findings)


def _word_spans(sql: str) -> list[tuple[str, int, int, int]]:
    """Return unquoted SQL words with offsets and parenthesis depth."""
    words: list[tuple[str, int, int, int]] = []
    depth = 0
    index = 0
    while index < len(sql):
        if sql.startswith("--", index):
            end = sql.find("\n", index + 2)
            index = len(sql) if end < 0 else end + 1
            continue
        if sql.startswith("/*", index):
            index = _skip_block_comment(sql, index)
            continue
        if sql[index] in "'\"`":
            index = _skip_quoted(sql, index, sql[index])
            continue
        if sql[index] == "$":
            delimiter = re.match(r"\$[A-Za-z_][A-Za-z0-9_]*\$|\$\$", sql[index:])
            if delimiter:
                marker = delimiter.group(0)
                end = sql.find(marker, index + len(marker))
                index = len(sql) if end < 0 else end + len(marker)
                continue
        if sql[index] == "(":
            depth += 1
            index += 1
            continue
        if sql[index] == ")":
            depth = max(0, depth - 1)
            index += 1
            continue
        if sql[index].isalpha() or sql[index] == "_":
            match = re.match(r"[A-Za-z_][A-Za-z0-9_$]*", sql[index:])
            assert match
            value = match.group(0)
            words.append((value.upper(), index, index + len(value), depth))
            index += len(value)
            continue
        index += 1
    return words


def _only_sql_trivia(sql: str, start: int, end: int) -> bool:
    """Check that a gap contains only whitespace or SQL comments."""
    index = start
    while index < end:
        if sql[index].isspace():
            index += 1
        elif sql.startswith("--", index):
            newline = sql.find("\n", index + 2)
            index = end if newline < 0 or newline >= end else newline + 1
        elif sql.startswith("/*", index):
            index = _skip_block_comment(sql, index)
            if index > end:
                return False
        else:
            return False
    return index == end


def _analyze_postgresql_mysql(sql: str) -> CompatibilityReport:
    from .sql_compiler import SQLCompilationError, compile_sql

    try:
        compiled = compile_sql("postgresql", "mysql", sql)
    except (SQLCompilationError, ValueError) as exc:
        return CompatibilityReport(
            source="postgresql", target="mysql", status="blocked",
            findings=(Finding("compilation", str(exc)),), statements=(),
        )
    return CompatibilityReport(
        source="postgresql", target="mysql", status=compiled.status,
        findings=tuple(Finding(feature, message) for feature, message in compiled.findings),
        statements=compiled.statements, adapted_statements=compiled.target_statements,
        transformations=compiled.transformations,
    )


def _run_postgresql_mysql(sql: str) -> list[dict[str, Any]]:
    from .sql_compiler import SQLCompilationError, compile_sql

    try:
        compiled = compile_sql("postgresql", "mysql", sql)
    except (SQLCompilationError, ValueError) as exc:
        raise RuntimeError(f"SQL não compilado; execução cancelada: {exc}") from exc
    if compiled.status != "candidate":
        raise RuntimeError("SQL bloqueado pelo compilador; revise os diagnósticos antes de executar.")
    return execute_mysql_statements(compiled.target_statements)


def _analyze_mysql_postgresql(sql: str) -> CompatibilityReport:
    from .sql_compiler import SQLCompilationError, compile_sql

    try:
        compiled = compile_sql("mysql", "postgresql", sql)
    except (SQLCompilationError, ValueError) as exc:
        return CompatibilityReport(
            source="mysql", target="postgresql", status="blocked",
            findings=(Finding("compilation", str(exc)),), statements=(),
        )
    return CompatibilityReport(
        source="mysql", target="postgresql", status=compiled.status,
        findings=tuple(Finding(feature, message) for feature, message in compiled.findings),
        statements=compiled.statements,
        adapted_statements=compiled.target_statements,
        transformations=compiled.transformations,
    )


def _run_mysql_postgresql(sql: str) -> list[dict[str, Any]]:
    from .sql_compiler import SQLCompilationError, compile_sql, execute_postgresql

    try:
        compiled = compile_sql("mysql", "postgresql", sql)
    except (SQLCompilationError, ValueError) as exc:
        raise RuntimeError(f"SQL não compilado; execução cancelada: {exc}") from exc
    if compiled.status != "candidate":
        raise RuntimeError("SQL bloqueado pelo compilador; revise os diagnósticos antes de executar.")
    return execute_postgresql(compiled.target_statements)


COMPATIBILITY_MODULES = (
    CompatibilityModule(
        identifier="postgresql-to-mysql",
        source="postgresql",
        target="mysql",
        label="PostgreSQL → MySQL",
        mode="ast-compilation",
        summary="Compila PostgreSQL para MySQL e mostra o SQL gerado; SQL sem tradução suportada é bloqueado.",
        analyze=_analyze_postgresql_mysql,
        execute=_run_postgresql_mysql,
    ),
    CompatibilityModule(
        identifier="mysql-to-postgresql",
        source="mysql",
        target="postgresql",
        label="MySQL → PostgreSQL",
        mode="ast-compilation",
        summary="Compila SQL MySQL para PostgreSQL, mostra as instruções geradas e bloqueia construções não suportadas.",
        analyze=_analyze_mysql_postgresql,
        execute=_run_mysql_postgresql,
    ),
)


def list_compatibility_modules() -> tuple[CompatibilityModule, ...]:
    return COMPATIBILITY_MODULES


def get_compatibility_module(identifier: str) -> CompatibilityModule:
    normalized = identifier.strip().lower()
    for module in COMPATIBILITY_MODULES:
        if module.identifier == normalized:
            return module
    raise ValueError(f"Módulo de compatibilidade não instalado: {identifier}.")


def get_compatibility_module_by_pair(source: str, target: str) -> CompatibilityModule:
    pair = (source.strip().lower(), target.strip().lower())
    for module in COMPATIBILITY_MODULES:
        if (module.source, module.target) == pair:
            return module
    raise ValueError(f"Módulo de compatibilidade não instalado para {source} → {target}.")

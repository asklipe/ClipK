"""Static, non-executing discovery of explicitly declared callable entrypoints."""

from __future__ import annotations

import ast
import base64
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

from .scanner import LANGUAGES, inventory


@dataclass(frozen=True)
class EntryPointCandidate:
    source: str
    language: str
    name: str
    line: int
    parameters: tuple[str, ...]
    parameter_annotations: tuple[str | None, ...]
    return_annotation: str | None
    asynchronous: bool
    built_in_entrypoint_supported: bool
    evidence: str
    confidence: str


@dataclass(frozen=True)
class ConnectionSuggestion:
    producer_source: str
    producer: str
    producer_line: int
    consumer_source: str
    consumer: str
    consumer_line: int
    matched_type: str
    evidence: str
    confidence: str


@dataclass(frozen=True)
class DiscoveryDiagnostic:
    source: str
    message: str


@dataclass(frozen=True)
class DiscoveryResult:
    root: Path
    recognized_files: int
    languages: dict[str, int]
    candidates: tuple[EntryPointCandidate, ...]
    suggestions: tuple[ConnectionSuggestion, ...]
    diagnostics: tuple[DiscoveryDiagnostic, ...]
    analyzed_languages: tuple[str, ...]

    def as_dict(self) -> dict[str, object]:
        return {
            "root": str(self.root),
            "recognized_files": self.recognized_files,
            "languages": dict(sorted(self.languages.items())),
            "analyzed_languages": list(self.analyzed_languages),
            "executed_code": False,
            "connections_created": False,
            "candidates": [asdict(candidate) for candidate in self.candidates],
            "connection_suggestions": [asdict(suggestion) for suggestion in self.suggestions],
            "suggestions_applied": False,
            "diagnostics": [asdict(diagnostic) for diagnostic in self.diagnostics],
        }


_JS_EXPORT = re.compile(
    r"^\s*(?:module\.exports\.(?P<module>[A-Za-z_$][\w$]*)|exports\.(?P<exports>[A-Za-z_$][\w$]*))"
    r"\s*=\s*(?:(?:async\s+)?function\b|(?:async\s*)?(?:\([^)]*\)|[A-Za-z_$][\w$]*)\s*=>)"
)


def discover_entries(path: Path) -> DiscoveryResult:
    root = path.resolve()
    if not root.exists():
        raise FileNotFoundError(f"Caminho não encontrado: {root}")
    if root.is_file():
        scan_root = root.parent
        selected = {root.name}
    else:
        scan_root = root
        selected = None
    files, language_counts = inventory(scan_root)
    if selected is not None:
        files = [relative for relative in files if Path(relative).name in selected]
        language_counts = {}
        for relative in files:
            language = LANGUAGES.get(Path(relative).suffix.lower(), "Desconhecida")
            language_counts[language] = language_counts.get(language, 0) + 1

    candidates: list[EntryPointCandidate] = []
    diagnostics: list[DiscoveryDiagnostic] = []
    analyzed_languages: set[str] = set()
    powershell_files = [relative for relative in files if LANGUAGES.get(Path(relative).suffix.lower()) == "PowerShell"]
    if powershell_files:
        ps_candidates, ps_diagnostics, powershell_analyzed = _discover_powershell(scan_root, powershell_files)
        candidates.extend(ps_candidates)
        diagnostics.extend(ps_diagnostics)
        if powershell_analyzed:
            analyzed_languages.add("PowerShell")
    for relative in files:
        language = LANGUAGES.get(Path(relative).suffix.lower())
        if language not in {"Python", "JavaScript"}:
            continue
        analyzed_languages.add(language)
        source = scan_root / relative
        try:
            text = source.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            diagnostics.append(DiscoveryDiagnostic(relative, f"Não foi possível ler o arquivo: {exc}"))
            continue
        if language == "Python":
            try:
                tree = ast.parse(text, filename=relative)
            except SyntaxError as exc:
                diagnostics.append(DiscoveryDiagnostic(relative, f"Erro de sintaxe na linha {exc.lineno}: {exc.msg}"))
                continue
            for node in tree.body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    args = node.args
                    names = tuple(
                        item.arg for item in [*args.posonlyargs, *args.args, *args.kwonlyargs]
                    )
                    positional = [*args.posonlyargs, *args.args]
                    signature_supported = (
                        isinstance(node, ast.FunctionDef)
                        and len(positional) <= 1
                        and not args.kwonlyargs
                        and args.vararg is None
                        and args.kwarg is None
                    )
                    annotations = tuple(
                        ast.unparse(item.annotation) if item.annotation else None
                        for item in [*positional, *args.kwonlyargs]
                    )
                    if args.vararg:
                        names += ("*" + args.vararg.arg,)
                        annotations += (ast.unparse(args.vararg.annotation) if args.vararg.annotation else None,)
                    if args.kwarg:
                        names += ("**" + args.kwarg.arg,)
                        annotations += (ast.unparse(args.kwarg.annotation) if args.kwarg.annotation else None,)
                    candidates.append(EntryPointCandidate(
                        source=relative, language="Python", name=node.name, line=node.lineno,
                        parameters=names,
                        parameter_annotations=annotations,
                        return_annotation=ast.unparse(node.returns) if node.returns else None,
                        asynchronous=isinstance(node, ast.AsyncFunctionDef),
                        built_in_entrypoint_supported=signature_supported,
                        evidence="AST: definição de função no escopo do módulo",
                        confidence="declaração confirmada; assinatura runtime não executada",
                    ))
        else:
            masked = _mask_javascript_comments_and_strings(text)
            for line_number, line in enumerate(masked.splitlines(), start=1):
                match = _JS_EXPORT.match(line)
                if match:
                    name = match.group("module") or match.group("exports")
                    candidates.append(EntryPointCandidate(
                        source=relative, language="JavaScript/CommonJS", name=name, line=line_number,
                        parameters=(), parameter_annotations=(), return_annotation=None,
                        asynchronous=bool(re.search(r"=\s*async\b", line)),
                        built_in_entrypoint_supported=True,
                        evidence="padrão lexical de export CommonJS atribuído a função/arrow",
                        confidence="candidato; export e assinatura não foram avaliados por parser",
                    ))

    analyzed = tuple(language for language in ("Python", "JavaScript", "PowerShell") if language in analyzed_languages)
    suggestions: list[ConnectionSuggestion] = []
    for producer in candidates:
        if not producer.return_annotation or producer.asynchronous:
            continue
        for consumer in candidates:
            if producer is consumer or len(consumer.parameters) != 1 or len(consumer.parameter_annotations) != 1:
                continue
            input_type = consumer.parameter_annotations[0]
            if input_type and input_type == producer.return_annotation:
                suggestions.append(ConnectionSuggestion(
                    producer_source=producer.source, producer=producer.name, producer_line=producer.line,
                    consumer_source=consumer.source, consumer=consumer.name, consumer_line=consumer.line,
                    matched_type=input_type,
                    evidence=f"anotação de retorno e único parâmetro têm correspondência textual exata: {input_type}",
                    confidence="revisão obrigatória; anotações não comprovam formato nem comportamento runtime",
                ))
    return DiscoveryResult(
        root=scan_root, recognized_files=len(files), languages=language_counts,
        candidates=tuple(candidates), suggestions=tuple(suggestions),
        diagnostics=tuple(diagnostics), analyzed_languages=analyzed,
    )


_POWERSHELL_AST_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$requestJson = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($env:CLIPK_DISCOVERY_FILES_B64))
$request = ConvertFrom-Json -InputObject $requestJson
$parsedFiles = @(
  foreach ($file in $request) {
    $tokens = $null
    $parseErrors = $null
    $ast = [System.Management.Automation.Language.Parser]::ParseFile([string]$file.path, [ref]$tokens, [ref]$parseErrors)
    $functions = @()
    if ($parseErrors.Count -eq 0 -and $null -ne $ast.EndBlock) {
      foreach ($statement in $ast.EndBlock.Statements) {
        if ($statement -is [System.Management.Automation.Language.FunctionDefinitionAst]) {
          $parameters = @()
          if ($null -ne $statement.Body.ParamBlock) {
            $parameters = @($statement.Body.ParamBlock.Parameters | ForEach-Object { [string]$_.Name.VariablePath.UserPath })
          }
          $functions += [pscustomobject]@{
            name = [string]$statement.Name
            line = [int]$statement.Extent.StartLineNumber
            parameters = @($parameters)
          }
        }
      }
    }
    [pscustomobject]@{
      source = [string]$file.source
      functions = @($functions)
      errors = @($parseErrors | ForEach-Object { [string]$_.Message })
    }
  }
)
[pscustomobject]@{ files = @($parsedFiles) } | ConvertTo-Json -Depth 8 -Compress
"""


def _discover_powershell(
    scan_root: Path, relative_files: list[str]
) -> tuple[list[EntryPointCandidate], list[DiscoveryDiagnostic], bool]:
    executable = shutil.which("powershell.exe") or shutil.which("pwsh")
    if not executable:
        return [], [
            DiscoveryDiagnostic(relative, "PowerShell AST requer powershell.exe ou pwsh; o script não foi executado.")
            for relative in relative_files
        ], False

    candidates: list[EntryPointCandidate] = []
    diagnostics: list[DiscoveryDiagnostic] = []
    analyzed = False
    pending: list[dict[str, str]] = []

    def run_batch(items: list[dict[str, str]]) -> None:
        nonlocal analyzed
        encoded = base64.b64encode(json.dumps(items, ensure_ascii=False).encode("utf-8")).decode("ascii")
        environment = {
            key: value for key, value in os.environ.items()
            if key in {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP"}
        }
        environment["CLIPK_DISCOVERY_FILES_B64"] = encoded
        try:
            process = subprocess.run(
                [executable, "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", _POWERSHELL_AST_SCRIPT],
                text=True, encoding="utf-8", errors="replace", capture_output=True,
                cwd=scan_root, env=environment, timeout=30, shell=False, check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            message = f"Falha no parser estático PowerShell: {exc}; os scripts não foram executados."
            diagnostics.extend(DiscoveryDiagnostic(item["source"], message) for item in items)
            return
        if process.returncode != 0:
            message = process.stderr.strip() or f"powershell saiu com código {process.returncode}"
            diagnostics.extend(DiscoveryDiagnostic(item["source"], f"Falha no parser AST: {message}") for item in items)
            return
        try:
            payload = json.loads(process.stdout)
            parsed_files = payload.get("files", [])
        except (json.JSONDecodeError, AttributeError) as exc:
            diagnostics.extend(DiscoveryDiagnostic(item["source"], f"Resposta inválida do parser PowerShell: {exc}") for item in items)
            return
        if isinstance(parsed_files, dict):
            parsed_files = [parsed_files]
        analyzed = True
        for parsed in parsed_files:
            relative = str(parsed.get("source", ""))
            errors = parsed.get("errors", [])
            if isinstance(errors, str):
                errors = [errors]
            if errors:
                diagnostics.append(DiscoveryDiagnostic(relative, "Erro de sintaxe PowerShell: " + "; ".join(errors)))
                continue
            functions = parsed.get("functions", [])
            if isinstance(functions, dict):
                functions = [functions]
            for function in functions:
                parameters = function.get("parameters", [])
                if isinstance(parameters, str):
                    parameters = [parameters]
                candidates.append(EntryPointCandidate(
                    source=relative,
                    language="PowerShell",
                    name=str(function["name"]),
                    line=int(function["line"]),
                    parameters=tuple(str(item) for item in parameters),
                    parameter_annotations=tuple(None for _ in parameters),
                    return_annotation=None,
                    asynchronous=False,
                    built_in_entrypoint_supported=False,
                    evidence="PowerShell AST: função declarada no escopo do script",
                    confidence="declaração sintática confirmada; parâmetros, efeitos e runtime não foram executados",
                ))

    for relative in relative_files:
        pending.append({"source": relative, "path": str((scan_root / relative).resolve())})
        encoded_size = len(base64.b64encode(json.dumps(pending, ensure_ascii=False).encode("utf-8")))
        if encoded_size > 12000 and len(pending) > 1:
            last = pending.pop()
            run_batch(pending)
            pending = [last]
    if pending:
        run_batch(pending)
    return candidates, diagnostics, analyzed


def _mask_javascript_comments_and_strings(text: str) -> str:
    """Blank comments/strings while preserving newlines and character positions."""
    chars = list(text)
    i = 0
    while i < len(text):
        if text.startswith("//", i):
            end = text.find("\n", i + 2)
            if end < 0:
                end = len(text)
            for pos in range(i, end):
                chars[pos] = " "
            i = end
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            end = len(text) if end < 0 else end + 2
            for pos in range(i, end):
                if chars[pos] not in "\r\n":
                    chars[pos] = " "
            i = end
        elif text[i] in {"'", '"', "`"}:
            quote = text[i]
            start = i
            i += 1
            while i < len(text):
                if text[i] == "\\":
                    i += 2
                elif text[i] == quote:
                    i += 1
                    break
                else:
                    i += 1
            for pos in range(start, min(i, len(text))):
                if chars[pos] not in "\r\n":
                    chars[pos] = " "
        else:
            i += 1
    return "".join(chars)

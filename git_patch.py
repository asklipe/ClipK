"""Git-backed, reviewable project metadata and compatibility operation history."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import uuid
from typing import Any


class GitPatchError(RuntimeError):
    pass


def git_root(path: Path) -> Path:
    candidate = path.resolve()
    if candidate.is_file():
        candidate = candidate.parent
    try:
        result = subprocess.run(
            ["git", "-C", str(candidate), "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, timeout=5, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise GitPatchError(f"Não foi possível consultar Git em {candidate}: {exc}") from exc
    if result.returncode != 0:
        raise GitPatchError(f"A pasta {candidate} não está dentro de um repositório Git. Inicialize o projeto antes de usar o remendo.")
    return Path(result.stdout.strip()).resolve()


def initialize_patch(path: Path) -> tuple[Path, Path]:
    root = git_root(path)
    directory = root / ".clipk"
    directory.mkdir(exist_ok=True)
    manifest = directory / "patch.json"
    if not manifest.exists():
        data = {
            "format": "clipk-patch",
            "version": 1,
            "created_at": _now(),
            "adapters": {},
            "history": "history.jsonl",
            "history_contains_sql": True,
        }
        _write_json_exclusive(manifest, data)
    else:
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise GitPatchError(f"Não foi possível ler {manifest}: {exc}") from exc
        if data.get("format") != "clipk-patch" or data.get("version") != 1:
            raise GitPatchError(f"Formato de remendo desconhecido em {manifest}.")
    return root, manifest


def record_compatibility(
    path: Path,
    *,
    action: str,
    module: str,
    source: str,
    target: str,
    source_sql: str,
    target_sql: tuple[str, ...] | list[str],
    transformations: tuple[str, ...] | list[str],
    status: str,
    source_file: str | None = None,
) -> Path:
    root, manifest = initialize_patch(path)
    directory = manifest.parent
    config = json.loads(manifest.read_text(encoding="utf-8"))
    config.setdefault("adapters", {})[module] = {
        "source": source,
        "target": target,
        "compiler": "sqlglot",
        "compiler_version": _sqlglot_version(),
    }
    _write_json_atomic(manifest, config)
    source_hash = hashlib.sha256(source_sql.encode("utf-8")).hexdigest()
    target_text = ";\n".join(target_sql)
    recorded_source_file = None
    if source_file:
        try:
            recorded_source_file = Path(source_file).resolve().relative_to(root).as_posix()
        except ValueError as exc:
            raise GitPatchError("O arquivo SQL precisa ficar dentro do repositório Git registrado.") from exc
    event = {
        "id": str(uuid.uuid4()),
        "timestamp": _now(),
        "action": action,
        "module": module,
        "source_dialect": source,
        "target_dialect": target,
        "source_file": recorded_source_file,
        "source_sha256": source_hash,
        "target_sha256": hashlib.sha256(target_text.encode("utf-8")).hexdigest(),
        "status": status,
        "transformations": list(transformations),
        "source_sql": source_sql,
        "target_sql": list(target_sql),
    }
    history = directory / config.get("history", "history.jsonl")
    if history.parent.resolve() != directory.resolve():
        raise GitPatchError("O caminho do histórico deve ficar dentro de .clipk.")
    with history.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n")
    return history


def read_history(path: Path, limit: int = 100) -> list[dict[str, Any]]:
    root = git_root(path)
    history = root / ".clipk" / "history.jsonl"
    if not history.is_file():
        return []
    entries: list[dict[str, Any]] = []
    with history.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                entries.append(json.loads(line))
    return entries[-max(1, limit):]


def _sqlglot_version() -> str:
    try:
        from importlib.metadata import version
        return version("sqlglot")
    except Exception:
        return "not-installed"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _write_json_exclusive(path: Path, data: dict[str, Any]) -> None:
    try:
        with path.open("x", encoding="utf-8", newline="\n") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
    except FileExistsError:
        return


def _write_json_atomic(path: Path, data: dict[str, Any]) -> None:
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
        handle.write("\n")
    temporary.replace(path)

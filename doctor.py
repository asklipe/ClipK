"""Read-only toolchain preflight for declared project components."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
import shutil
import sys

from .project import Project


@dataclass(frozen=True)
class ToolchainCheck:
    component: str
    language: str
    requested: str
    resolved: str | None

    @property
    def available(self) -> bool:
        return self.resolved is not None


@dataclass(frozen=True)
class ToolchainReport:
    project: str
    checks: tuple[ToolchainCheck, ...]

    @property
    def ready(self) -> bool:
        return all(check.available for check in self.checks)

    def as_dict(self) -> dict[str, object]:
        return {
            "project": self.project,
            "ready": self.ready,
            "executed_code": False,
            "checks": [{**asdict(check), "available": check.available} for check in self.checks],
        }


def inspect_toolchains(project: Project) -> ToolchainReport:
    checks: list[ToolchainCheck] = []
    for component in project.ordered_components():
        if component.entrypoint:
            if component.language.lower() == "python":
                requested, resolved = "Python entrypoint", str(Path(sys.executable).resolve())
            else:
                requested, resolved = "node", shutil.which("node")
        else:
            requested = component.command[0]
            if requested.lower() in {"python", "python3", "py"}:
                resolved = str(Path(sys.executable).resolve())
            else:
                resolved = _resolve_executable(project.root, requested)
        checks.append(ToolchainCheck(component.name, component.language, requested, resolved))
    return ToolchainReport(project.name, tuple(checks))


def _resolve_executable(project_root: Path, requested: str) -> str | None:
    candidate = Path(requested)
    if candidate.is_absolute():
        return str(candidate.resolve()) if candidate.is_file() else None
    if "/" in requested or "\\" in requested:
        project_candidate = (project_root / candidate).resolve()
        return str(project_candidate) if project_candidate.is_file() else None
    return shutil.which(requested)

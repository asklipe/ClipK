"""Conservative file and extension inventory; no source is executed or parsed."""

from __future__ import annotations

from collections import Counter
from pathlib import Path


LANGUAGES = {
    ".c": "C", ".h": "C/C++ header", ".cc": "C++", ".cpp": "C++", ".cxx": "C++",
    ".rs": "Rust", ".py": "Python", ".java": "Java", ".js": "JavaScript",
    ".mjs": "JavaScript", ".ts": "TypeScript", ".tsx": "TypeScript", ".cs": "C#",
    ".php": "PHP", ".ps1": "PowerShell", ".go": "Go", ".kt": "Kotlin", ".swift": "Swift", ".dart": "Dart",
    ".rb": "Ruby", ".lua": "Lua", ".pl": "Perl", ".scala": "Scala", ".hs": "Haskell",
    ".ex": "Elixir", ".erl": "Erlang", ".ml": "OCaml", ".fs": "F#", ".jl": "Julia",
    ".r": "R", ".f": "Fortran", ".f90": "Fortran", ".cob": "COBOL", ".asm": "Assembly",
    ".zig": "Zig", ".sol": "Solidity", ".sql": "SQL", ".html": "HTML", ".css": "CSS",
}
IGNORED_DIRS = {".git", ".venv", "venv", "node_modules", "target", "dist", "build", "__pycache__"}


def inventory(root: Path) -> tuple[list[str], Counter[str]]:
    root = root.resolve()
    paths: list[str] = []
    counts: Counter[str] = Counter()
    for current, directories, filenames in __import__("os").walk(root, followlinks=False):
        directories[:] = sorted(
            name for name in directories
            if name not in IGNORED_DIRS and not (Path(current) / name).is_symlink()
        )
        for filename in sorted(filenames):
            path = Path(current) / filename
            if path.is_symlink() or not path.is_file():
                continue
            relative = path.relative_to(root).as_posix()
            paths.append(relative)
            counts[LANGUAGES.get(path.suffix.lower(), "Desconhecida")] += 1
    return paths, counts

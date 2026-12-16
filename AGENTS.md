# Repository Guidelines

## Project Structure & Module Organization

`clipk/` contains the Python 3.11+ runtime, manifest parser, compatibility modules, desktop UI, CLI, and static discovery tools. `examples/` holds runnable projects and SQL fixtures; `tests/test_prototype.py` is the `unittest` suite. `docs/` records the manifest and component protocols, architecture, compatibility limits, progress, and backlog. `clipk/assets/` contains packaged UI assets. Keep example schemas and source files within their project directory because the parser rejects paths that escape the project root.

## Build, Test, and Development Commands

- `py -m pip install -e .` installs the package and CLI entry points.
- `py -m compileall -q clipk tests examples` checks Python syntax.
- `py -m unittest discover -s tests -v` runs the test suite.
- `py -m clipk.cli plan examples/json-contracts` validates the JSON-contract example without executing it.
- `py -m clipk.cli run examples/json-contracts --approve-execution` runs its two Python components.
- `clipk-desktop` opens the Tkinter application; `clipk` runs the CLI after package installation.

## Architecture & Compatibility

`clipk.project` parses `.clipk` v1 and validates project-local files; `clipk.contracts` implements the explicitly documented JSON Schema subset; `clipk.engine` invokes components through JSON stdin/stdout. Components still execute with the current user's OS permissions. `command` integrations are manual adapters, and a recognized file extension or matching nominal type does not establish language or semantic compatibility. SQL adapters compile MySQL ↔ PostgreSQL through SQLGlot and do not prove semantic equivalence; live database integration remains unverified.

## Testing Guidelines

Tests use Python's standard `unittest` and temporary project directories. Desktop tests construct Tk widgets without requiring a visual screenshot. Integration tests invoke available tools such as Node.js and PowerShell; Rust and live database tests require their toolchains or services and are not established by mock-based tests.

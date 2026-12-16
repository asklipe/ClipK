from pathlib import Path
import tempfile
import unittest
import json
from unittest.mock import patch
import types
import shutil
import ssl
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import sys

from clipk.compat import analyze_sql, get_compatibility_module_by_pair, list_compatibility_modules, run_mysql_passthrough
from clipk.cli import main as cli_main
from clipk.discovery import discover_entries
from clipk.doctor import inspect_toolchains
from clipk.engine import RunError, run_project
from clipk.project import ProjectError, parse_project
from clipk.scanner import inventory
from clipk.scaffold import build_scaffold


ROOT = Path(__file__).resolve().parents[1]


class PrototypeTests(unittest.TestCase):
    def test_compatibility_module_registry_lists_and_resolves_installed_pair(self):
        modules = list_compatibility_modules()
        self.assertEqual([module.identifier for module in modules], ["postgresql-to-mysql", "mysql-to-postgresql"])
        selected = get_compatibility_module_by_pair("PostgreSQL", "MySQL")
        self.assertEqual(selected.label, "PostgreSQL → MySQL")
        self.assertEqual(selected.mode, "ast-compilation")
        self.assertEqual(selected.analyze("SELECT 1;").status, "candidate")

    def test_mysql_to_postgresql_compiler_translates_and_preserves_source(self):
        from clipk.sql_compiler import compile_sql
        source = "SELECT IFNULL(name, 'anonymous') AS label FROM `users` LIMIT 5;"
        report = compile_sql("mysql", "postgresql", source)
        self.assertEqual(report.status, "candidate")
        self.assertEqual(len(report.target_statements), 1)
        self.assertIn("COALESCE", report.target_statements[0].upper())
        self.assertIn("LIMIT 5", report.target_statements[0].upper())
        self.assertEqual(source, "SELECT IFNULL(name, 'anonymous') AS label FROM `users` LIMIT 5;")

    def test_sql_compiler_handles_schema_ddl_and_insert(self):
        from clipk.sql_compiler import compile_sql
        source = (
            "CREATE TABLE `events` (id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(80)) ENGINE=InnoDB;"
            "INSERT INTO `events` (name) VALUES ('start');"
        )
        report = compile_sql("mysql", "postgresql", source)
        self.assertEqual(len(report.target_statements), 2)
        self.assertIn("CREATE TABLE", report.target_statements[0].upper())
        self.assertIn("INSERT INTO", report.target_statements[1].upper())
        self.assertNotIn("AUTO_INCREMENT", report.target_statements[0].upper())

    def test_sql_compiler_rejects_malformed_source(self):
        from clipk.sql_compiler import SQLCompilationError, compile_sql
        with self.assertRaises(SQLCompilationError):
            compile_sql("mysql", "postgresql", "SELECT FROM ;")

    def test_clipk_git_patch_initializes_and_records_reviewable_sql_history(self):
        import subprocess
        from clipk.git_patch import initialize_patch, read_history, record_compatibility
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root = Path(directory)
            subprocess.run(["git", "init", str(root)], check=True, capture_output=True)
            git_root, manifest = initialize_patch(root)
            self.assertEqual(git_root, root.resolve())
            self.assertTrue(manifest.is_file())
            record_compatibility(
                root, action="analyze", module="mysql-to-postgresql", source="mysql",
                target="postgresql", source_sql="SELECT IFNULL(a, 0) FROM t",
                target_sql=("SELECT COALESCE(a, 0) FROM t",),
                transformations=("IFNULL converted to COALESCE",), status="candidate",
            )
            history = read_history(root)
            self.assertEqual(len(history), 1)
            self.assertEqual(history[0]["source_sql"], "SELECT IFNULL(a, 0) FROM t")
            self.assertEqual(history[0]["target_sql"], ["SELECT COALESCE(a, 0) FROM t"])

    def test_cli_lists_available_compatibility_modules(self):
        output = StringIO()
        with patch.object(sys, "argv", ["clipk", "compat", "modules"]), redirect_stdout(output):
            cli_main()
        modules = json.loads(output.getvalue())
        self.assertEqual(modules[0]["id"], "postgresql-to-mysql")

    def test_cli_compiles_mysql_to_postgresql_and_records_git_trace(self):
        import subprocess
        from clipk.git_patch import read_history
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            project = Path(directory)
            subprocess.run(["git", "init", str(project)], check=True, capture_output=True)
            source_file = project / "query.sql"
            source_file.write_text("SELECT IFNULL(name, 'anonymous') FROM `users` LIMIT 3;", encoding="utf-8")
            original = source_file.read_bytes()
            output = StringIO()
            with patch.object(sys, "argv", ["clipk", "compat", "analyze", "--from", "mysql", "--to", "postgresql", "--project", str(project), str(source_file)]), redirect_stdout(output):
                cli_main()
            report = json.loads(output.getvalue())
            self.assertEqual(report["status"], "candidate")
            self.assertIn("COALESCE", report["target_statements"][0].upper())
            self.assertIn("git_history", report)
            self.assertEqual(source_file.read_bytes(), original)
            self.assertEqual(read_history(project)[-1]["action"], "analyze")

    def test_cli_records_blocked_compilation_in_git_history(self):
        import subprocess
        from clipk.git_patch import initialize_patch, read_history
        with tempfile.TemporaryDirectory(dir=ROOT) as temporary:
            project = Path(temporary)
            subprocess.run(["git", "init", str(project)], check=True, capture_output=True)
            initialize_patch(project)
            source_file = project / "broken.sql"
            source_file.write_text("SELECT FROM ;", encoding="utf-8")
            arguments = ["clipk", "compat", "analyze", "--from", "mysql", "--to", "postgresql", "--project", str(project), str(source_file)]
            with patch.object(sys, "argv", arguments), redirect_stderr(StringIO()), redirect_stdout(StringIO()):
                with self.assertRaises(SystemExit):
                    cli_main()
            failed = read_history(project)[-1]
            self.assertEqual(failed["action"], "analyze")
            self.assertEqual(failed["status"], "blocked")
            self.assertTrue(any(item.startswith("compilation:") for item in failed["transformations"]))
            self.assertEqual(failed["source_sql"], "SELECT FROM ;")

    def test_cli_doctor_reports_missing_toolchain_without_running_project_code(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root = Path(directory)
            (root / "source.txt").write_text("not executed", encoding="utf-8")
            (root / "clipk.project").write_text(
                "clipk 1\nproject missing-tool\ncomponent task\n language custom\n input none\n"
                " output json\n source source.txt\n command clipk-command-that-does-not-exist source.txt\nend\n",
                encoding="utf-8")
            output = StringIO()
            with patch.object(sys, "argv", ["clipk", "doctor", str(root), "--json"]), redirect_stdout(output):
                with self.assertRaises(SystemExit) as raised:
                    cli_main()
            report = json.loads(output.getvalue())
            self.assertEqual(raised.exception.code, 4)
            self.assertFalse(report["ready"])
            self.assertFalse(report["executed_code"])

    def test_static_discovery_finds_python_and_commonjs_entrypoints(self):
        result = discover_entries(ROOT / "examples" / "python-node-python")
        found = {(item.language, item.name) for item in result.candidates}
        self.assertIn(("Python", "produce"), found)
        self.assertIn(("JavaScript/CommonJS", "enrich"), found)
        self.assertIn(("Python", "validate"), found)
        self.assertFalse(result.as_dict()["executed_code"])
        self.assertFalse(result.as_dict()["connections_created"])

    def test_static_discovery_never_executes_python_module_scope(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root = Path(directory)
            marker = root / "must-not-exist.txt"
            source = root / "candidate.py"
            source.write_text(
                f"from pathlib import Path\nPath({str(marker)!r}).write_text('executed')\n"
                "def candidate(value):\n    return value\n", encoding="utf-8")
            result = discover_entries(root)
            self.assertEqual([item.name for item in result.candidates], ["candidate"])
            self.assertFalse(marker.exists())

    def test_discovery_suggests_edges_only_from_matching_explicit_types(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root = Path(directory)
            (root / "typed.py").write_text(
                "class Packet: pass\n"
                "def make_payload() -> Packet:\n    return Packet()\n"
                "def consume_any_name(value: Packet) -> bool:\n    return True\n"
                "def unrelated(value: str) -> bool:\n    return True\n", encoding="utf-8")
            result = discover_entries(root)
            self.assertEqual(len(result.suggestions), 1)
            suggestion = result.suggestions[0]
            self.assertEqual((suggestion.producer, suggestion.consumer, suggestion.matched_type),
                             ("make_payload", "consume_any_name", "Packet"))
            self.assertIn("revisão obrigatória", suggestion.confidence)
            self.assertFalse(result.as_dict()["suggestions_applied"])

    def test_scaffold_emits_valid_reviewable_manifest_without_modifying_sources(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root = Path(directory)
            source = root / "typed.py"
            source.write_text(
                "Packet = dict[str, int]\nResult = dict[str, int]\n"
                "def produce() -> Packet:\n    return {'value': 21}\n"
                "def transform(value: Packet) -> Result:\n    return {'value': value['value'] * 2}\n"
                "def consume(value: Result) -> bool:\n    return value['value'] == 42\n", encoding="utf-8")
            original = source.read_bytes()
            discovery = discover_entries(root)
            draft = build_scaffold(discovery)
            target = root / "clipk.project.draft"
            target.write_text(draft.text, encoding="utf-8")
            parsed = parse_project(target)
            self.assertEqual((draft.components, draft.connections), (3, 2))
            self.assertEqual(len(parsed.connections), 2)
            self.assertEqual(sorted(component.input_type for component in parsed.components.values()),
                             ["Packet", "Result", "none"])
            self.assertIn("revise os contratos", draft.text.lower())
            execution = run_project(parsed)
            self.assertEqual(execution[-1]["result"], True)
            self.assertEqual(source.read_bytes(), original)

    def test_scaffold_does_not_emit_orphan_functions_that_require_input(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root = Path(directory)
            (root / "typed.py").write_text(
                "class Packet: pass\n"
                "def produce(value: Packet) -> Packet:\n    return value\n"
                "def consume(value: Packet) -> bool:\n    return True\n", encoding="utf-8")
            discovery = discover_entries(root)
            with self.assertRaisesRegex(ValueError, "Nenhuma sugestão tipada elegível"):
                build_scaffold(discovery)

    def test_scaffold_cli_creates_draft_and_refuses_to_overwrite(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root = Path(directory)
            source = root / "typed.py"
            source.write_text(
                "class Packet: pass\n"
                "def produce() -> Packet:\n    return Packet()\n"
                "def consume(value: Packet) -> bool:\n    return True\n", encoding="utf-8")
            original = source.read_bytes()
            output = StringIO()
            with patch.object(sys, "argv", ["clipk", "scaffold", str(root)]), redirect_stdout(output):
                cli_main()
            draft_path = root / "clipk.project.draft"
            generated = draft_path.read_text(encoding="utf-8")
            self.assertIn("Rascunho criado:", output.getvalue())
            parse_project(draft_path)
            error_output = StringIO()
            with patch.object(sys, "argv", ["clipk", "scaffold", str(root)]), redirect_stderr(error_output):
                with self.assertRaises(SystemExit) as raised:
                    cli_main()
            self.assertEqual(raised.exception.code, 2)
            self.assertEqual(draft_path.read_text(encoding="utf-8"), generated)
            self.assertEqual(source.read_bytes(), original)

    def test_typed_draft_example_runs_through_cli_end_to_end(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root = Path(directory)
            source = root / "components.py"
            shutil.copyfile(ROOT / "examples" / "typed-draft" / "components.py", source)
            original = source.read_bytes()
            with patch.object(sys, "argv", ["clipk", "scaffold", str(root)]), redirect_stdout(StringIO()):
                cli_main()
            draft_path = root / "clipk.project.draft"
            plan_output = StringIO()
            with patch.object(sys, "argv", ["clipk", "plan", str(draft_path)]), redirect_stdout(plan_output):
                cli_main()
            self.assertIn("Plano validado para", plan_output.getvalue())
            run_output = StringIO()
            with patch.object(sys, "argv", ["clipk", "run", str(draft_path), "--approve-execution"]), redirect_stdout(run_output):
                cli_main()
            report = json.loads(run_output.getvalue())
            self.assertEqual(report["status"], "success")
            self.assertTrue(report["components"][-1]["result"])
            self.assertEqual(source.read_bytes(), original)

    def test_javascript_discovery_ignores_export_text_in_comments_and_strings(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root = Path(directory)
            (root / "sample.js").write_text(
                'const text = "module.exports.fake = function(x) {}";\n'
                "/*\nmodule.exports.alsoFake = function(x) {};\n*/\n"
                "module.exports.real = function(x) { return x; };\n", encoding="utf-8")
            result = discover_entries(root)
            self.assertEqual([item.name for item in result.candidates], ["real"])

    @unittest.skipUnless(shutil.which("powershell.exe") or shutil.which("pwsh"), "PowerShell parser host is not installed")
    def test_powershell_ast_discovery_does_not_execute_script(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root = Path(directory)
            marker = root / "must-not-exist.txt"
            (root / "sample.ps1").write_text(
                "function Convert-Payload {\n"
                "    param([int]$Value)\n"
                "    return $Value\n"
                "}\n"
                f"Set-Content -Path '{marker}' -Value 'executed'\n", encoding="utf-8")
            result = discover_entries(root)
            self.assertIn("PowerShell", result.analyzed_languages)
            self.assertFalse(result.as_dict()["executed_code"])
            self.assertFalse(marker.exists())
            candidate = next(item for item in result.candidates if item.name == "Convert-Payload")
            self.assertEqual(candidate.parameters, ("Value",))
            self.assertFalse(candidate.built_in_entrypoint_supported)

    def test_postgresql_mysql_module_blocks_known_dialect_features(self):
        report = analyze_sql("postgresql", "mysql", "SELECT value ILIKE 'a%';")
        self.assertEqual(report.status, "blocked")
        self.assertIn("ILIKE", [finding.feature for finding in report.findings])

    def test_postgresql_mysql_module_ignores_words_in_strings_and_comments(self):
        report = analyze_sql("postgresql", "mysql", "SELECT 'ILIKE; JSONB'; -- ON CONFLICT\nSELECT 2;")
        self.assertEqual(report.status, "candidate")
        self.assertEqual(len(report.statements), 2)

    def test_postgresql_limit_all_is_adapted_while_literals_and_comments_are_preserved(self):
        sql = "SELECT 'LIMIT ALL' AS note LIMIT /* keep this comment */ all;"
        report = analyze_sql("postgresql", "mysql", sql)
        self.assertEqual(report.status, "candidate")
        self.assertEqual(report.statements, ("SELECT 'LIMIT ALL' AS note LIMIT /* keep this comment */ all",))
        executable_text = report.adapted_statements[0].replace("'LIMIT ALL'", "")
        self.assertNotRegex(executable_text, r"(?i)\bLIMIT\s+ALL\b")
        self.assertIn("'LIMIT ALL'", report.adapted_statements[0])
        self.assertIn("/* keep this comment */", report.adapted_statements[0])
        self.assertEqual(len(report.transformations), 1)

    def test_postgresql_limit_all_with_offset_is_blocked(self):
        report = analyze_sql("postgresql", "mysql", "SELECT value FROM sample LIMIT ALL OFFSET 4;")
        self.assertEqual(report.status, "blocked")
        self.assertIn("LIMIT ALL with OFFSET/FETCH", [finding.feature for finding in report.findings])

    def test_sql_example_is_candidate_but_postgresql_only_example_is_blocked(self):
        from clipk.compat import analyze_sql
        shared = (ROOT / "examples" / "sql-compat" / "shared-subset.sql").read_text(encoding="utf-8")
        pg_only = (ROOT / "examples" / "sql-compat" / "postgresql-specific.sql").read_text(encoding="utf-8")
        self.assertEqual(analyze_sql("postgresql", "mysql", shared).status, "candidate")
        self.assertEqual(analyze_sql("postgresql", "mysql", pg_only).status, "blocked")

    def test_sql_module_blocks_writes_and_ddl_for_now(self):
        for sql in ("UPDATE users SET active = FALSE;", "DROP TABLE users;", "INSERT INTO users(id) VALUES (1);"):
            with self.subTest(sql=sql):
                self.assertEqual(analyze_sql("postgresql", "mysql", sql).status, "blocked")

    def test_sql_run_requires_explicit_approval_non_interactively(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            project = Path(directory)
            sql_file = project / "shared-subset.sql"
            shutil.copyfile(ROOT / "examples" / "sql-compat" / "shared-subset.sql", sql_file)
            arguments = ["clipk", "compat", "run", "--from", "postgresql", "--to", "mysql",
                         "--project", str(ROOT), str(sql_file)]
            error_output = StringIO()
            with patch.object(sys, "argv", arguments), patch.object(sys.stdin, "isatty", return_value=False), \
                    patch("clipk.cli.git_root", return_value=ROOT), \
                    patch("clipk.cli.record_compatibility", return_value=ROOT / ".clipk" / "history.jsonl"), \
                    redirect_stderr(error_output), redirect_stdout(StringIO()):
                with self.assertRaises(SystemExit) as raised:
                    cli_main()
            self.assertEqual(raised.exception.code, 2)
            self.assertIn("--approve-execution", error_output.getvalue())

    def test_desktop_frontend_imports_with_standard_tkinter(self):
        import clipk.desktop
        self.assertTrue(callable(clipk.desktop.main))

    def test_desktop_window_constructs_its_two_working_pages(self):
        import tkinter as tk
        from clipk.desktop import ClipKDesktop
        root = tk.Tk()
        try:
            root.withdraw()
            app = ClipKDesktop(root)
            root.update_idletasks()
            self.assertEqual(set(app.pages), {"compat", "workspace"})
            self.assertEqual(root.title(), "Clip K Engineer")
            self.assertIsNotNone(app.logo_image)
            self.assertLessEqual(app.logo_image.width(), 250)
            self.assertLessEqual(app.logo_image.height(), 54)
            self.assertEqual(app.selected_compatibility_module, "postgresql-to-mysql")
            self.assertEqual(app.module_selector.get(), "PostgreSQL → MySQL")
            self.assertIn("disabled", app.doctor_button.state())
            app.project_obj = parse_project(ROOT / "examples" / "python-powershell-python")
            app.check_toolchains()
            self.assertIn("Toolchain preflight", app.project_summary.get("1.0", "end-1c"))
        finally:
            root.destroy()

    def test_desktop_requires_reanalysis_after_sql_editor_changes(self):
        import subprocess
        import tkinter as tk
        from clipk.desktop import ClipKDesktop
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            project = Path(directory)
            subprocess.run(["git", "init", str(project)], check=True, capture_output=True)
            root = tk.Tk()
            try:
                root.withdraw()
                app = ClipKDesktop(root)
                app.patch_root = project
                app.analyze()
                self.assertEqual(app.last_report.status, "candidate")
                self.assertNotIn("disabled", app.run_button.state())
                app.sql_editor.insert("end", "\n-- edited after analysis")
                root.update()
                self.assertIsNone(app.last_report)
                self.assertIn("disabled", app.run_button.state())
            finally:
                root.destroy()

    def test_desktop_creates_reviewable_manifest_draft_from_discovery(self):
        import time
        import tkinter as tk
        from clipk.desktop import ClipKDesktop
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            project_root = Path(directory)
            source = project_root / "typed.py"
            source.write_text(
                "class Packet: pass\n"
                "def produce() -> Packet:\n    return Packet()\n"
                "def consume(value: Packet) -> bool:\n    return True\n", encoding="utf-8")
            original = source.read_bytes()
            root = tk.Tk()
            try:
                root.withdraw()
                app = ClipKDesktop(root)
                app.project_root = project_root
                app.discover_functions()
                self.assertTrue(app.worker_active)
                deadline = time.monotonic() + 10
                while app.worker_active and time.monotonic() < deadline:
                    root.update()
                    time.sleep(0.01)
                self.assertFalse(app.worker_active, "background discovery did not finish")
                self.assertNotIn("disabled", app.scaffold_button.state())
                target = project_root / "review.clipk"
                with patch("clipk.desktop.filedialog.asksaveasfilename", return_value=str(target)), \
                        patch("clipk.desktop.messagebox.askyesno", return_value=True):
                    app.create_manifest_draft()
                self.assertEqual(len(parse_project(target).components), 2)
                self.assertEqual(source.read_bytes(), original)
            finally:
                root.destroy()

    def test_desktop_discards_discovery_result_after_project_changes(self):
        import threading
        import time
        import tkinter as tk
        from clipk.desktop import ClipKDesktop
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            first_project = Path(directory) / "first"
            second_project = Path(directory) / "second"
            first_project.mkdir()
            second_project.mkdir()
            started = threading.Event()
            release = threading.Event()
            real_discovery = discover_entries

            def delayed_discovery(path):
                started.set()
                release.wait(5)
                return real_discovery(path)

            root = tk.Tk()
            try:
                root.withdraw()
                app = ClipKDesktop(root)
                app.project_root = first_project
                with patch("clipk.desktop.discover_entries", side_effect=delayed_discovery):
                    app.discover_functions()
                    self.assertTrue(started.wait(2), "discovery worker did not start")
                    root.update()
                    app.project_root = second_project
                    app._set_project_summary("Current project summary")
                    release.set()
                    deadline = time.monotonic() + 10
                    while app.worker_active and time.monotonic() < deadline:
                        root.update()
                        time.sleep(0.01)
                self.assertFalse(app.worker_active, "background discovery did not finish")
                self.assertIsNone(app.last_discovery)
                self.assertEqual(app.project_summary.get("1.0", "end-1c"), "Current project summary")
                self.assertIn("selected project changed", app.status.cget("text"))
            finally:
                release.set()
                root.destroy()

    def test_mysql_passthrough_helper_sends_input_unchanged(self):
        seen = []
        connection_options = {}

        class Cursor:
            description = None
            rowcount = 1
            def __enter__(self): return self
            def __exit__(self, *_): pass
            def execute(self, statement): seen.append(statement)

        class Connection:
            def cursor(self): return Cursor()
            def commit(self): pass
            def rollback(self): pass
            def close(self): pass

        def connect(**kwargs):
            connection_options.update(kwargs)
            return Connection()

        fake_driver = types.SimpleNamespace(connect=connect)
        sql = "SELECT 1;\n"
        with patch.dict("sys.modules", {"pymysql": fake_driver}), patch.dict("os.environ", {
            "CLIPK_MYSQL_HOST": "127.0.0.1", "CLIPK_MYSQL_USER": "test", "CLIPK_MYSQL_DATABASE": "db"
        }, clear=False):
            run_mysql_passthrough(sql)
        self.assertEqual(seen, ["SELECT 1"])
        self.assertIsInstance(connection_options["ssl"], ssl.SSLContext)
        self.assertEqual(connection_options["ssl"].verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(connection_options["ssl"].check_hostname)

    def test_mysql_compatibility_adapter_executes_memory_adaptation_without_changing_file(self):
        seen = []

        class Cursor:
            description = None
            rowcount = 1
            def __enter__(self): return self
            def __exit__(self, *_): pass
            def execute(self, statement): seen.append(statement)

        class Connection:
            def cursor(self): return Cursor()
            def commit(self): pass
            def rollback(self): pass
            def close(self): pass

        fake_driver = types.SimpleNamespace(connect=lambda **_kwargs: Connection())
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            sql_file = Path(directory) / "query.sql"
            sql_file.write_text("SELECT 1 LIMIT ALL;\n", encoding="utf-8")
            original = sql_file.read_bytes()
            with patch.dict("sys.modules", {"pymysql": fake_driver}), patch.dict("os.environ", {
                "CLIPK_MYSQL_HOST": "127.0.0.1", "CLIPK_MYSQL_USER": "test", "CLIPK_MYSQL_DATABASE": "db"
            }, clear=False):
                module = get_compatibility_module_by_pair("postgresql", "mysql")
                module.execute(sql_file.read_text(encoding="utf-8"))
            self.assertEqual(sql_file.read_bytes(), original)
        self.assertEqual(len(seen), 1)
        self.assertNotRegex(seen[0], r"(?i)\bLIMIT\s+ALL\b")
        self.assertEqual(" ".join(seen[0].split()), "SELECT 1")

    def test_mysql_module_marks_result_rows_truncated_at_display_limit(self):
        class Cursor:
            description = (("value",),)
            rowcount = 1001
            def __enter__(self): return self
            def __exit__(self, *_): pass
            def execute(self, _statement): pass
            def fetchmany(self, size):
                self.requested_size = size
                return [(value,) for value in range(size)]

        class Connection:
            def __init__(self): self.current_cursor = Cursor()
            def cursor(self): return self.current_cursor
            def commit(self): pass
            def rollback(self): pass
            def close(self): pass

        connection = Connection()
        fake_driver = types.SimpleNamespace(connect=lambda **_kwargs: connection)
        with patch.dict("sys.modules", {"pymysql": fake_driver}), patch.dict("os.environ", {
            "CLIPK_MYSQL_HOST": "127.0.0.1", "CLIPK_MYSQL_USER": "test", "CLIPK_MYSQL_DATABASE": "db"
        }, clear=False):
            result = run_mysql_passthrough("SELECT value FROM sample;")
        self.assertEqual(connection.current_cursor.requested_size, 1001)
        self.assertEqual(len(result[0]["rows"]), 1000)
        self.assertTrue(result[0]["rows_truncated"])

    def test_rust_python_example_plan_is_valid(self):
        project = parse_project(ROOT / "examples" / "rust-python")
        self.assertEqual([item.name for item in project.ordered_components()], ["produce", "validate"])

    def test_scanner_recognizes_extensions_and_skips_build_outputs(self):
        files, counts = inventory(ROOT / "examples" / "rust-python")
        self.assertEqual(counts["Rust"], 1)
        self.assertEqual(counts["Python"], 1)
        self.assertFalse(any(path.startswith("components/rust-producer/target/") for path in files))

    def test_python_component_runs_and_passes_json_to_next(self):
        project = parse_project(ROOT / "examples" / "python-pipeline")
        records = run_project(project)
        self.assertEqual(records[-1]["result"], {"accepted": True, "value": 42})

    def test_python_entrypoint_redirects_module_scope_print_away_from_protocol_stdout(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root = Path(directory)
            (root / "producer.py").write_text(
                "print('module startup log')\n"
                "def produce():\n    return 7\n", encoding="utf-8")
            (root / "clipk.project").write_text(
                "clipk 1\nproject startup-log\ncomponent produce\n language python\n input none\n"
                " output integer\n source producer.py\n entrypoint produce\nend\n", encoding="utf-8")
            records = run_project(parse_project(root))
            self.assertEqual(records[0]["result"], 7)

    @unittest.skipUnless(shutil.which("node"), "Node.js is not installed")
    def test_python_node_python_pipeline_executes_across_languages(self):
        project = parse_project(ROOT / "examples" / "python-node-python")
        original_sources = {
            component.name: (project.root / component.source).read_bytes()
            for component in project.components.values()
        }
        self.assertTrue(all(component.entrypoint for component in project.components.values()))
        records = run_project(project)
        self.assertEqual([record["language"] for record in records], ["python", "javascript", "python"])
        self.assertEqual(records[-1]["result"], {"accepted": True, "value": 43})
        for component in project.components.values():
            self.assertEqual((project.root / component.source).read_bytes(), original_sources[component.name])

    @unittest.skipUnless(shutil.which("node"), "Node.js is not installed")
    def test_javascript_entrypoint_with_none_input_receives_no_arguments(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root = Path(directory)
            (root / "make.js").write_text("module.exports.make = function () { return arguments.length; };\n", encoding="utf-8")
            (root / "clipk.project").write_text(
                "clipk 1\nproject no-argument-node\ncomponent make\n language javascript\n input none\n"
                " output integer\n source make.js\n entrypoint make\nend\n", encoding="utf-8")
            records = run_project(parse_project(root))
            self.assertEqual(records[0]["result"], 0)

    @unittest.skipUnless(shutil.which("powershell.exe"), "Windows PowerShell is not installed")
    def test_python_powershell_python_pipeline_uses_generic_json_command_protocol(self):
        project = parse_project(ROOT / "examples" / "python-powershell-python")
        _files, languages = inventory(project.root)
        self.assertEqual(languages["PowerShell"], 1)
        self.assertTrue(inspect_toolchains(project).ready)
        source_paths = [project.root / component.source for component in project.components.values()]
        original_sources = {path: path.read_bytes() for path in source_paths}
        records = run_project(project)
        self.assertEqual([record["language"] for record in records], ["python", "powershell", "python"])
        self.assertEqual(records[-1]["result"], {"accepted": True, "value": 43})
        for path, original in original_sources.items():
            self.assertEqual(path.read_bytes(), original)

    def test_rejects_incompatible_contracts(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root = Path(directory)
            (root / "one.py").write_text("print('{}')", encoding="utf-8")
            (root / "two.py").write_text("print('{}')", encoding="utf-8")
            (root / "clipk.project").write_text(
                "clipk 1\nproject bad\n"
                "component a\n language python\n input none\n output integer\n source one.py\n command python one.py\nend\n"
                "component b\n language python\n input text\n output report\n source two.py\n command python two.py\nend\n"
                "connect a.result -> b.value\n", encoding="utf-8")
            with self.assertRaisesRegex(ProjectError, "incompatível"):
                parse_project(root)

    def test_runtime_contract_schemas_validate_values_before_and_after_components(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root = Path(directory)
            (root / "producer.py").write_text("import json\nprint(json.dumps({'count': 3}))\n", encoding="utf-8")
            (root / "consumer.py").write_text("print('\\\"ok\\\"')\n", encoding="utf-8")
            (root / "input.json").write_text(json.dumps({
                "$schema": "https://json-schema.org/draft/2020-12/schema",
                "type": "object", "required": ["count"], "additionalProperties": False,
                "properties": {"count": {"type": "integer", "minimum": 1, "maximum": 5}},
            }), encoding="utf-8")
            (root / "output.json").write_text(json.dumps({"type": "string", "minLength": 2}), encoding="utf-8")
            (root / "clipk.project").write_text(
                "clipk 1\nproject schema-check\n"
                "component source\n language python\n input none\n output packet\n source producer.py\n command python producer.py\n output-schema input.json\nend\n"
                "component sink\n language python\n input packet\n output text\n source consumer.py\n command python consumer.py\n input-schema input.json\n output-schema output.json\nend\n"
                "connect source.result -> sink.value\n", encoding="utf-8")
            records = run_project(parse_project(root))
            self.assertEqual(records[-1]["result"], "ok")

    def test_json_contract_example_runs_end_to_end(self):
        project = parse_project(ROOT / "examples" / "json-contracts")
        records = run_project(project)
        self.assertEqual(records[-1]["result"], {"summary": "3 items / 2 labels"})

    def test_runtime_contract_rejects_bad_producer_output_before_downstream_execution(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root = Path(directory)
            marker = root / "consumer-ran.txt"
            (root / "producer.py").write_text("print('1')\n", encoding="utf-8")
            (root / "consumer.py").write_text(
                f"from pathlib import Path\nPath({str(marker)!r}).write_text('ran')\nprint('null')\n", encoding="utf-8")
            (root / "boolean.json").write_text('{"type":"boolean"}', encoding="utf-8")
            (root / "clipk.project").write_text(
                "clipk 1\nproject invalid-output\n"
                "component source\n language python\n input none\n output bool\n source producer.py\n command python producer.py\n output-schema boolean.json\nend\n"
                "component sink\n language python\n input bool\n output null\n source consumer.py\n command python consumer.py\n input-schema boolean.json\nend\n"
                "connect source.result -> sink.value\n", encoding="utf-8")
            with self.assertRaisesRegex(RunError, "Contrato de saída.*esperado boolean"):
                run_project(parse_project(root))
            self.assertFalse(marker.exists())

    def test_contract_schema_rejects_unsupported_keywords_and_bool_as_integer(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root = Path(directory)
            (root / "producer.py").write_text("print('true')\n", encoding="utf-8")
            (root / "schema.json").write_text('{"type":"integer","pattern":".*"}', encoding="utf-8")
            (root / "clipk.project").write_text(
                "clipk 1\nproject invalid-schema\ncomponent source\n language python\n input none\n"
                " output bool\n source producer.py\n command python producer.py\n output-schema schema.json\nend\n", encoding="utf-8")
            with self.assertRaisesRegex(ProjectError, "não suportada: pattern"):
                parse_project(root)
            from clipk.contracts import ContractError, validate_value
            with self.assertRaisesRegex(ContractError, "esperado integer"):
                validate_value({"type": "integer"}, True)

    def test_runtime_rejects_nonstandard_nan_output_as_invalid_json(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root = Path(directory)
            (root / "producer.py").write_text("print('NaN')\n", encoding="utf-8")
            (root / "clipk.project").write_text(
                "clipk 1\nproject nonstandard-json\ncomponent source\n language python\n input none\n"
                " output number\n source producer.py\n command python producer.py\nend\n", encoding="utf-8")
            with self.assertRaisesRegex(RunError, "valor JSON em stdout"):
                run_project(parse_project(root))

    def test_runtime_timeout_reports_the_component(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root = Path(directory)
            (root / "slow.py").write_text("import time\ntime.sleep(2)\nprint('null')\n", encoding="utf-8")
            (root / "clipk.project").write_text(
                "clipk 1\nproject timeout\ncomponent slow\n language python\n input none\n"
                " output json\n source slow.py\n command python slow.py\nend\n", encoding="utf-8")
            with self.assertRaisesRegex(RunError, "slow.*excedeu"):
                run_project(parse_project(root), timeout=0.05)

    def test_runtime_rejects_stdout_above_configured_capture_limit(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root = Path(directory)
            (root / "large.py").write_text("print('\\\"long output\\\"')\n", encoding="utf-8")
            (root / "clipk.project").write_text(
                "clipk 1\nproject output-limit\ncomponent large\n language python\n input none\n"
                " output json\n source large.py\n command python large.py\nend\n", encoding="utf-8")
            with self.assertRaisesRegex(RunError, "limite de saída"):
                run_project(parse_project(root), max_output=4)

    def test_runtime_preserves_component_failure_diagnostic(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root = Path(directory)
            (root / "failure.py").write_text("import sys\nsys.stderr.write('deliberate failure')\nsys.exit(7)\n", encoding="utf-8")
            (root / "clipk.project").write_text(
                "clipk 1\nproject failed-process\ncomponent failure\n language python\n input none\n"
                " output json\n source failure.py\n command python failure.py\nend\n", encoding="utf-8")
            with self.assertRaisesRegex(RunError, "failure.*deliberate failure"):
                run_project(parse_project(root))

    def test_runtime_rejects_malformed_json_stdout(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root = Path(directory)
            (root / "malformed.py").write_text("print('{')\n", encoding="utf-8")
            (root / "clipk.project").write_text(
                "clipk 1\nproject malformed-json\ncomponent malformed\n language python\n input none\n"
                " output json\n source malformed.py\n command python malformed.py\nend\n", encoding="utf-8")
            with self.assertRaisesRegex(RunError, "valor JSON em stdout"):
                run_project(parse_project(root))

    def test_rejects_project_path_escape(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root = Path(directory)
            (root / "clipk.project").write_text(
                "clipk 1\nproject bad\ncomponent a\n language python\n input none\n output integer\n"
                " source ../outside.py\n command python inside.py\nend\n", encoding="utf-8")
            (root / "inside.py").write_text("print('1')", encoding="utf-8")
            with self.assertRaisesRegex(ProjectError, "fora do projeto"):
                parse_project(root)

    def test_missing_toolchain_returns_actionable_error(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as directory:
            root = Path(directory)
            (root / "source.txt").write_text("fixture", encoding="utf-8")
            (root / "clipk.project").write_text(
                "clipk 1\nproject missing-tool\ncomponent a\n language rust\n input none\n output integer\n"
                " source source.txt\n command clipk-executable-that-does-not-exist source.txt\nend\n", encoding="utf-8")
            with self.assertRaisesRegex(RunError, "toolchain está instalada"):
                run_project(parse_project(root))


if __name__ == "__main__":
    unittest.main()

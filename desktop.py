"""Native Windows desktop shell for Clip K's currently verified workflows."""

from __future__ import annotations

import json
import math
import queue
import threading
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from .compat import get_compatibility_module, list_compatibility_modules
from .discovery import DiscoveryResult, discover_entries
from .doctor import inspect_toolchains
from .engine import run_project
from .git_patch import GitPatchError, git_root, initialize_patch, read_history, record_compatibility
from .project import Project, ProjectError, parse_project
from .scaffold import build_scaffold
from .scanner import LANGUAGES, inventory


INK = "#111111"
PAPER = "#f7f7f5"
WHITE = "#ffffff"
MUTED = "#727272"
LINE = "#dededb"
ACCENT = "#2d5a47"
WARNING = "#9a5c00"


class ClipKDesktop:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        root.title("Clip K Engineer")
        root.geometry("1180x780")
        root.minsize(920, 640)
        root.configure(bg=PAPER)
        self.project_root: Path | None = None
        self.patch_root: Path | None = None
        self.project_obj: Project | None = None
        self.last_discovery = None
        self.sql_path: Path | None = None
        self.last_report = None
        self.compatibility_modules = list_compatibility_modules()
        self.module_labels = {module.label: module.identifier for module in self.compatibility_modules}
        self.selected_compatibility_module = self.compatibility_modules[0].identifier if self.compatibility_modules else ""
        self.worker_queue: queue.Queue[tuple[str, object]] = queue.Queue()
        self.worker_active = False
        self._poll_after_id: str | None = None
        self._style()
        self._build_shell()
        self.show_page("compat")
        self._poll_after_id = self.root.after(120, self._poll_worker)
        self.root.bind("<Destroy>", self._on_root_destroy, add="+")

    def _style(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TFrame", background=PAPER)
        style.configure("White.TFrame", background=WHITE)
        style.configure("TLabel", background=PAPER, foreground=INK, font=("Segoe UI", 10))
        style.configure("Muted.TLabel", foreground=MUTED, font=("Segoe UI", 9))
        style.configure("Title.TLabel", font=("Segoe UI Variable Display", 25, "bold"), foreground=INK)
        style.configure("Section.TLabel", font=("Segoe UI Variable Display", 16, "bold"))
        style.configure("TButton", font=("Segoe UI", 10), padding=(12, 8), background=WHITE)
        style.map("TButton", background=[("active", "#ededeb"), ("disabled", "#eeeeec")])
        style.configure("Accent.TButton", background=INK, foreground=WHITE, borderwidth=0)
        style.map("Accent.TButton", background=[("active", "#333333"), ("disabled", "#aaaaaa")], foreground=[("disabled", "#f4f4f4")])
        style.configure("Nav.TButton", anchor="w", padding=(14, 11), background=PAPER, borderwidth=0)
        style.map("Nav.TButton", background=[("active", "#e9e9e6")])
        style.configure("Treeview", background=WHITE, fieldbackground=WHITE, rowheight=28, bordercolor=LINE)
        style.configure("Treeview.Heading", background=PAPER, foreground=MUTED, font=("Segoe UI", 9, "bold"))

    def _build_shell(self) -> None:
        header = tk.Frame(self.root, bg=WHITE, height=68, highlightbackground=LINE, highlightthickness=1)
        header.pack(side="top", fill="x")
        header.pack_propagate(False)
        logo_path = Path(__file__).parent / "assets" / "clip-k-logo.png"
        try:
            self.logo_image = tk.PhotoImage(file=str(logo_path))
            scale = max(1, math.ceil(self.logo_image.width() / 250), math.ceil(self.logo_image.height() / 54))
            if scale > 1:
                self.logo_image = self.logo_image.subsample(scale, scale)
            tk.Label(header, image=self.logo_image, bg=WHITE).pack(side="left", padx=(18, 10))
        except tk.TclError:
            self.logo_image = None
            tk.Label(header, text="<Clip K>", bg=WHITE, fg=INK, font=("Segoe UI Variable Display", 24, "bold")).pack(side="left", padx=(22, 12))
        tk.Label(header, text="ENGINEER", bg=WHITE, fg=MUTED, font=("Segoe UI", 9, "bold")).pack(side="left", pady=(8, 0))
        self.header_status = tk.Label(header, text="LOCAL WORKSPACE", bg=WHITE, fg=MUTED, font=("Segoe UI", 9))
        self.header_status.pack(side="right", padx=22)

        body = tk.Frame(self.root, bg=PAPER)
        body.pack(fill="both", expand=True)
        sidebar = tk.Frame(body, bg=PAPER, width=220)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        tk.Label(sidebar, text="ENGINEERING", bg=PAPER, fg=MUTED, font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=20, pady=(24, 10))
        ttk.Button(sidebar, text="⌂   Workspace", style="Nav.TButton", command=lambda: self.show_page("workspace")).pack(fill="x", padx=8, pady=2)
        ttk.Button(sidebar, text="⌘   SQL Compatibility", style="Nav.TButton", command=lambda: self.show_page("compat")).pack(fill="x", padx=8, pady=2)
        tk.Frame(sidebar, bg=LINE, height=1).pack(fill="x", padx=18, pady=(18, 14))
        tk.Label(sidebar, text="AVAILABLE MODULE", bg=PAPER, fg=MUTED, font=("Segoe UI", 8, "bold")).pack(anchor="w", padx=20, pady=(0, 10))
        if self.compatibility_modules:
            for item in self.compatibility_modules:
                module = tk.Frame(sidebar, bg=WHITE, highlightbackground=LINE, highlightthickness=1)
                module.pack(fill="x", padx=12, pady=(0, 6))
                tk.Label(module, text=item.label, bg=WHITE, fg=ACCENT, font=("Segoe UI", 9, "bold")).pack(anchor="w", padx=12, pady=(11, 4))
                tk.Label(module, text=item.summary, bg=WHITE, fg=INK, font=("Segoe UI", 9), justify="left", wraplength=176).pack(anchor="w", padx=12, pady=(0, 11))
        tk.Label(sidebar, text="Modules are installed independently.\nUnlisted pairs are not supported yet.", bg=PAPER, fg=MUTED, font=("Segoe UI", 9), justify="left").pack(anchor="w", padx=20, pady=(8, 0))

        self.content = tk.Frame(body, bg=PAPER)
        self.content.pack(side="left", fill="both", expand=True, padx=(4, 22), pady=20)
        self.pages: dict[str, tk.Frame] = {}
        self._build_compat_page()
        self._build_workspace_page()

        footer = tk.Frame(self.root, bg=WHITE, height=30, highlightbackground=LINE, highlightthickness=1)
        footer.pack(side="bottom", fill="x")
        footer.pack_propagate(False)
        self.status = tk.Label(footer, text="Ready · Original source is never overwritten", bg=WHITE, fg=MUTED, font=("Segoe UI", 9))
        self.status.pack(side="left", padx=16, pady=4)

    def _build_compat_page(self) -> None:
        page = tk.Frame(self.content, bg=PAPER)
        self.pages["compat"] = page
        top = tk.Frame(page, bg=PAPER)
        top.pack(fill="x", pady=(0, 16))
        title_block = tk.Frame(top, bg=PAPER)
        title_block.pack(side="left", fill="x", expand=True)
        ttk.Label(title_block, text="Dialect compatibility", style="Title.TLabel").pack(anchor="w")
        ttk.Label(title_block, text="Compile source syntax at the boundary, execute on the target, and keep a Git trace.", style="Muted.TLabel").pack(anchor="w", pady=(4, 0))
        ttk.Button(top, text="Open .sql", command=self.open_sql).pack(side="right", anchor="s", pady=(22, 0))
        ttk.Button(top, text="Git project…", command=self.open_patch_project).pack(side="right", anchor="s", padx=8, pady=(22, 0))

        module_row = tk.Frame(page, bg=WHITE, highlightbackground=LINE, highlightthickness=1)
        module_row.pack(fill="x", pady=(0, 12))
        tk.Label(module_row, text="COMPATIBILITY MODULE", bg=WHITE, fg=MUTED, font=("Segoe UI", 8, "bold")).pack(side="left", padx=(14, 10), pady=12)
        self.module_selector = ttk.Combobox(module_row, values=tuple(self.module_labels), state="readonly", width=28)
        if self.compatibility_modules:
            self.module_selector.current(0)
        self.module_selector.pack(side="left", pady=8)
        self.module_selector.bind("<<ComboboxSelected>>", self._on_module_selected)
        self.module_mode_label = tk.Label(module_row, text="", bg=WHITE, fg=WARNING, font=("Segoe UI", 8, "bold"))
        self.module_mode_label.pack(side="right", padx=14)

        editor_card = tk.Frame(page, bg=WHITE, highlightbackground=LINE, highlightthickness=1)
        editor_card.pack(fill="both", expand=True)
        editor_head = tk.Frame(editor_card, bg=WHITE)
        editor_head.pack(fill="x", padx=14, pady=(12, 4))
        tk.Label(editor_head, text="Source SQL", bg=WHITE, fg=INK, font=("Segoe UI", 10, "bold")).pack(side="left")
        self.source_label = tk.Label(editor_head, text="Paste SQL here or open a file", bg=WHITE, fg=MUTED, font=("Segoe UI", 9))
        self.source_label.pack(side="right")
        editor_wrap = tk.Frame(editor_card, bg=WHITE)
        editor_wrap.pack(fill="both", expand=True, padx=14, pady=(4, 12))
        editor_wrap.grid_columnconfigure(0, weight=1)
        editor_wrap.grid_rowconfigure(0, weight=1)
        self.sql_editor = tk.Text(editor_wrap, wrap="none", undo=True, font=("Cascadia Code", 10), bg="#fbfbfa", fg=INK, insertbackground=INK, relief="flat", padx=14, pady=12, height=9)
        self.sql_editor.grid(row=0, column=0, sticky="nsew")
        yscroll = ttk.Scrollbar(editor_wrap, orient="vertical", command=self.sql_editor.yview)
        yscroll.grid(row=0, column=1, sticky="ns")
        xscroll = ttk.Scrollbar(editor_wrap, orient="horizontal", command=self.sql_editor.xview)
        xscroll.grid(row=1, column=0, sticky="ew")
        self.sql_editor.configure(yscrollcommand=yscroll.set, xscrollcommand=xscroll.set)
        self.sql_editor.insert("1.0", "SELECT id, display_name\nFROM users\nWHERE active = TRUE\nORDER BY id\nLIMIT 20;\n")
        self.sql_editor.bind("<<Modified>>", self._on_sql_changed)
        self.sql_editor.edit_modified(False)

        actions = tk.Frame(page, bg=PAPER)
        actions.pack(fill="x", pady=12)
        ttk.Button(actions, text="Compile / preview", style="Accent.TButton", command=self.analyze).pack(side="left")
        self.run_button = ttk.Button(actions, text="Run on target…", command=self.run_sql, state="disabled")
        self.run_button.pack(side="left", padx=8)
        ttk.Button(actions, text="View Git trace", command=self.show_patch_history).pack(side="left")
        self._refresh_module_labels()
        ttk.Button(actions, text="Connection setup", command=self.show_connection_help).pack(side="right")

        result_card = tk.Frame(page, bg=WHITE, highlightbackground=LINE, highlightthickness=1)
        result_card.pack(fill="both", expand=False)
        result_header = tk.Frame(result_card, bg=WHITE)
        result_header.pack(fill="x", padx=14, pady=(11, 2))
        tk.Label(result_header, text="Compatibility report", bg=WHITE, fg=INK, font=("Segoe UI", 10, "bold")).pack(side="left")
        self.report_badge = tk.Label(result_header, text="NOT ANALYZED", bg="#eeeeec", fg=MUTED, font=("Segoe UI", 8, "bold"), padx=8, pady=4)
        self.report_badge.pack(side="right")
        report_wrap = tk.Frame(result_card, bg=WHITE)
        report_wrap.pack(fill="both", expand=True)
        report_wrap.grid_columnconfigure(0, weight=1)
        report_wrap.grid_rowconfigure(0, weight=1)
        self.report_text = tk.Text(report_wrap, height=4, wrap="word", state="disabled", font=("Segoe UI", 9), bg=WHITE, fg=INK, relief="flat", padx=14, pady=8)
        self.report_text.grid(row=0, column=0, sticky="nsew")
        report_scroll = ttk.Scrollbar(report_wrap, orient="vertical", command=self.report_text.yview)
        report_scroll.grid(row=0, column=1, sticky="ns")
        self.report_text.configure(yscrollcommand=report_scroll.set)
        self._set_report("Open a Git project, select source → target, paste SQL, and compile it. Clip K records the input, generated SQL, adapter and outcome under .clipk/.")

    def _build_workspace_page(self) -> None:
        page = tk.Frame(self.content, bg=PAPER)
        self.pages["workspace"] = page
        ttk.Label(page, text="Workspace", style="Title.TLabel").pack(anchor="w")
        ttk.Label(page, text="Inventory project files and inspect declared Clip K components.", style="Muted.TLabel").pack(anchor="w", pady=(4, 16))
        action_row = tk.Frame(page, bg=PAPER)
        action_row.pack(fill="x", pady=(0, 12))
        ttk.Button(action_row, text="Open project folder", style="Accent.TButton", command=self.open_project).pack(side="left")
        self.discover_button = ttk.Button(action_row, text="Discover functions", command=self.discover_functions)
        self.discover_button.pack(side="left", padx=(8, 0))
        self.project_label = ttk.Label(action_row, text="No project folder selected", style="Muted.TLabel")
        self.project_label.pack(side="left", padx=12)
        project_actions = tk.Frame(page, bg=PAPER)
        project_actions.pack(fill="x", pady=(0, 12))
        self.plan_button = ttk.Button(project_actions, text="View execution plan", command=self.show_plan, state="disabled")
        self.plan_button.pack(side="left")
        self.project_run_button = ttk.Button(project_actions, text="Run project…", command=self.run_project_ui, state="disabled")
        self.project_run_button.pack(side="left", padx=8)
        self.doctor_button = ttk.Button(project_actions, text="Check toolchains", command=self.check_toolchains, state="disabled")
        self.doctor_button.pack(side="left")
        self.scaffold_button = ttk.Button(project_actions, text="Create manifest draft", command=self.create_manifest_draft, state="disabled")
        self.scaffold_button.pack(side="left")
        self.project_summary = tk.Text(page, height=8, state="disabled", wrap="word", font=("Cascadia Code", 9), bg=WHITE, fg=INK, relief="flat", padx=14, pady=12)
        self.project_summary.pack(fill="x", pady=(0, 12))
        tree_frame = tk.Frame(page, bg=PAPER)
        tree_frame.pack(fill="both", expand=True)
        self.file_tree = ttk.Treeview(tree_frame, columns=("language",), show="tree headings")
        self.file_tree.heading("#0", text="File")
        self.file_tree.heading("language", text="Detected language")
        self.file_tree.column("#0", width=580)
        self.file_tree.column("language", width=200, anchor="w")
        self.file_tree.pack(side="left", fill="both", expand=True)
        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=self.file_tree.yview)
        scrollbar.pack(side="right", fill="y")
        self.file_tree.configure(yscrollcommand=scrollbar.set)
        self._set_project_summary("Choose a folder. Inventory uses file extensions only and never executes project code.")

    def show_page(self, name: str) -> None:
        for frame in self.pages.values():
            frame.pack_forget()
        self.pages[name].pack(fill="both", expand=True)

    def open_patch_project(self) -> None:
        selected = filedialog.askdirectory(title="Choose the Git project to attach this Clip K patch")
        if not selected:
            return
        try:
            root, manifest = initialize_patch(Path(selected))
        except GitPatchError as exc:
            messagebox.showerror("Git project required", str(exc), parent=self.root)
            return
        self.patch_root = root
        self.project_root = root
        self.status.configure(text="Clip K patch linked to Git · .clipk/patch.json")
        self._set_report(f"Git patch root: {root}\nVersioned manifest: {manifest}\nChoose a dialect pair, paste or open SQL, then compile it.")

    def _active_git_root(self) -> Path:
        candidate = self.patch_root or self.project_root
        if candidate is None and self.sql_path is not None:
            candidate = self.sql_path.parent
        if candidate is None:
            raise GitPatchError("Escolha primeiro o projeto Git em 'Git project…'.")
        root, _manifest = initialize_patch(candidate)
        self.patch_root = root
        return root

    def show_patch_history(self) -> None:
        try:
            root = self._active_git_root()
            entries = read_history(root)
        except GitPatchError as exc:
            self._set_report(str(exc))
            return
        if not entries:
            self._set_report(f"Nenhuma operação registrada em {root / '.clipk' / 'history.jsonl'}.")
            return
        self._set_report("Clip K Git patch history (most recent 100):\n" + json.dumps(entries, ensure_ascii=False, indent=2))
        self.status.configure(text=f"Loaded {len(entries)} patch history entries from Git")

    def open_sql(self) -> None:
        filename = filedialog.askopenfilename(title="Open SQL source", filetypes=[("SQL files", "*.sql"), ("All files", "*.*")])
        if not filename:
            return
        try:
            text = Path(filename).read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            messagebox.showerror("Could not open SQL", str(exc), parent=self.root)
            return
        self.sql_editor.delete("1.0", "end")
        self.sql_editor.insert("1.0", text)
        self.sql_path = Path(filename)
        try:
            self.patch_root, _manifest = initialize_patch(self.sql_path.parent)
        except GitPatchError:
            self.patch_root = None
        self.source_label.configure(text=str(self.sql_path))
        self.last_report = None
        self.run_button.configure(state="disabled")
        self.report_badge.configure(text="NOT ANALYZED", bg="#eeeeec", fg=MUTED)
        if self.patch_root:
            self._set_report(f"File loaded · source remains unchanged. Git patch: {self.patch_root / '.clipk'}")
        else:
            self._set_report("File loaded unchanged. Select its Git project with 'Git project…' before compiling so Clip K can record the operation.")
        self.status.configure(text="SQL loaded · source file untouched")

    def _refresh_module_labels(self) -> None:
        if not self.selected_compatibility_module:
            return
        module = get_compatibility_module(self.selected_compatibility_module)
        self.module_mode_label.configure(text=f"{module.mode.upper()} · EXPERIMENTAL")
        self.run_button.configure(text=f"Run on {module.target.title()}…")

    def _on_module_selected(self, _event: tk.Event | None = None) -> None:
        identifier = self.module_labels.get(self.module_selector.get())
        if not identifier or identifier == self.selected_compatibility_module:
            return
        self.selected_compatibility_module = identifier
        self.last_report = None
        self.run_button.configure(state="disabled")
        self.report_badge.configure(text="NOT ANALYZED", bg="#eeeeec", fg=MUTED)
        module = get_compatibility_module(identifier)
        self._set_report(f"Selected module: {module.label}\n{module.summary}\nAnalyze the source before execution.")
        self._refresh_module_labels()
        self.status.configure(text=f"Compatibility module selected · {module.identifier}")

    def analyze(self) -> None:
        sql = self.sql_editor.get("1.0", "end-1c")
        try:
            module = get_compatibility_module(self.selected_compatibility_module)
            report = module.analyze(sql)
            root = self._active_git_root()
            history = record_compatibility(
                root, action="compile-preview", module=module.identifier,
                source=module.source, target=module.target, source_sql=sql,
                target_sql=report.adapted_statements,
                transformations=(*report.transformations, *(f"{item.feature}: {item.message}" for item in report.findings)),
                status=report.status,
                source_file=str(self.sql_path) if self.sql_path else None,
            )
        except (ValueError, RuntimeError, GitPatchError, OSError) as exc:
            self.last_report = None
            self.run_button.configure(state="disabled")
            self.report_badge.configure(text="ERROR", bg="#f4e5e3", fg="#8e2118")
            details = str(exc)
            try:
                root = self._active_git_root()
                history = record_compatibility(
                    root, action="compile-failed", module=module.identifier,
                    source=module.source, target=module.target, source_sql=sql,
                    target_sql=(), transformations=(details,),
                    status=f"failed:{type(exc).__name__}",
                    source_file=str(self.sql_path) if self.sql_path else None,
                )
                details += f"\n\nCompile failure recorded in Git: {history.relative_to(root)}"
            except (GitPatchError, OSError) as audit_error:
                details += f"\n\nCould not record the failure in Git: {audit_error}"
            self._set_report(details)
            return
        self.last_report = report
        if report.status == "candidate":
            self.report_badge.configure(text="COMPILED · REVIEW", bg="#e4eee8", fg=ACCENT)
            self.run_button.configure(state="normal")
            lines = [f"{len(report.statements)} source statement(s) compiled: {module.source} → {module.target}."]
            if report.transformations:
                lines.append("Compiler trace and source/target diff:")
                lines.extend(f"• {action}" for action in report.transformations)
            lines.append("Generated target SQL:")
            for index, statement in enumerate(report.adapted_statements, 1):
                lines.append(f"--- statement {index} ---\n{statement}")
            lines.append("Review the translation. Compilation does not prove semantic equivalence or target-server acceptance.")
        else:
            self.report_badge.configure(text="BLOCKED", bg="#f4e5e3", fg="#8e2118")
            self.run_button.configure(state="disabled")
            lines = ["Execution is blocked by the current module."]
        lines.extend(f"• {finding.feature}: {finding.message}" for finding in report.findings)
        lines.append(f"\nRecorded in Git: {history.relative_to(root)}")
        self._set_report("\n".join(lines))
        self.status.configure(text=f"Compilation {report.status} · trace written to Git")

    def run_sql(self) -> None:
        if not self.last_report or self.last_report.status != "candidate" or self.worker_active:
            return
        module = get_compatibility_module(self.selected_compatibility_module)
        report = self.last_report
        try:
            root = self._active_git_root()
        except GitPatchError as exc:
            messagebox.showerror("Git patch required", str(exc), parent=self.root)
            return
        adaptations = "\n".join(f"• {action}" for action in self.last_report.transformations)
        adaptation_note = f"\n\nCompiler trace:\n{adaptations}" if adaptations else "\n\nNo syntax adaptation was needed."
        confirmed = messagebox.askyesno(
            f"Run SQL with {module.label}?",
            f"Execute {len(self.last_report.statements)} compiled statement(s) on the configured {module.target} server? This may change data or schema."
            f"{adaptation_note}\n\nThe original source stays unchanged. The operation and SQL trace will be stored in .clipk/.",
            icon="warning", parent=self.root,
        )
        if not confirmed:
            return
        sql = self.sql_editor.get("1.0", "end-1c")
        self.worker_active = True
        self.sql_editor.configure(state="disabled")
        self.module_selector.configure(state="disabled")
        self.run_button.configure(state="disabled")
        self.status.configure(text=f"Running compatibility module · {module.label}…")

        def worker() -> None:
            try:
                record_compatibility(
                    root, action="run-started", module=module.identifier,
                    source=module.source, target=module.target, source_sql=sql,
                    target_sql=report.adapted_statements, transformations=report.transformations,
                    status="running", source_file=str(self.sql_path) if self.sql_path else None,
                )
                result = module.execute(sql)
                history = record_compatibility(
                    root, action="run", module=module.identifier,
                    source=module.source, target=module.target, source_sql=sql,
                    target_sql=report.adapted_statements, transformations=report.transformations,
                    status="success", source_file=str(self.sql_path) if self.sql_path else None,
                )
                self.worker_queue.put(("success", {"results": result, "git_history": str(history)}))
            except Exception as exc:
                try:
                    record_compatibility(
                        root, action="run-failed", module=module.identifier,
                        source=module.source, target=module.target, source_sql=sql,
                        target_sql=report.adapted_statements, transformations=report.transformations,
                        status=f"failed:{type(exc).__name__}", source_file=str(self.sql_path) if self.sql_path else None,
                    )
                except Exception as audit_exc:
                    self.worker_queue.put(("error", f"{exc}\nGit trace error: {audit_exc}"))
                else:
                    self.worker_queue.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _poll_worker(self) -> None:
        self._poll_after_id = None
        try:
            while True:
                kind, value = self.worker_queue.get_nowait()
                if kind == "success":
                    self.worker_active = False
                    self.sql_editor.configure(state="normal")
                    self.module_selector.configure(state="readonly")
                    self.run_button.configure(state="normal" if self.last_report and self.last_report.status == "candidate" else "disabled")
                    self.status.configure(text="Target execution complete · result and trace recorded")
                    self._set_report("Execution results and Git trace:\n" + json.dumps(value, ensure_ascii=False, indent=2, default=str))
                elif kind == "error":
                    self.worker_active = False
                    self.sql_editor.configure(state="normal")
                    self.module_selector.configure(state="readonly")
                    self.run_button.configure(state="normal" if self.last_report and self.last_report.status == "candidate" else "disabled")
                    self.status.configure(text="Target execution failed · failure recorded in Git")
                    self._set_report(f"Execution failed.\n{value}")
                    messagebox.showerror("Target execution failed", str(value), parent=self.root)
                elif kind in {"project_success", "project_error"}:
                    self.worker_active = False
                    self.project_run_button.configure(state="normal" if self.project_obj is not None else "disabled")
                    if kind == "project_success":
                        self.status.configure(text="Project run complete")
                        self._set_project_summary("Execution results:\n" + json.dumps(value, ensure_ascii=False, indent=2, default=str))
                    else:
                        self.status.configure(text="Project execution failed")
                        self._set_project_summary(f"Execution failed:\n{value}")
                        messagebox.showerror("Project execution failed", str(value), parent=self.root)
                elif kind == "discovery_success":
                    snapshot_root, result = value
                    self.worker_active = False
                    self.discover_button.configure(state="normal")
                    if self.project_root is None or self.project_root.resolve() != snapshot_root:
                        self.status.configure(text="Discovery result discarded · selected project changed")
                        continue
                    self._show_discovery_result(result)
                elif kind == "discovery_error":
                    snapshot_root, error = value
                    self.worker_active = False
                    self.discover_button.configure(state="normal")
                    if self.project_root is None or self.project_root.resolve() != snapshot_root:
                        self.status.configure(text="Discovery result discarded · selected project changed")
                        continue
                    messagebox.showerror("Discovery failed", str(error), parent=self.root)
                    self.status.configure(text="Static discovery failed")
        except queue.Empty:
            pass
        try:
            if self.root.winfo_exists():
                self._poll_after_id = self.root.after(120, self._poll_worker)
        except tk.TclError:
            self._poll_after_id = None

    def _on_root_destroy(self, event: tk.Event) -> None:
        if event.widget is not self.root or self._poll_after_id is None:
            return
        try:
            self.root.after_cancel(self._poll_after_id)
        except tk.TclError:
            pass
        self._poll_after_id = None

    def show_connection_help(self) -> None:
        messagebox.showinfo(
            "Database connections",
            "Install drivers with the Clip K package extras: pip install '.[mysql]' and/or pip install '.[postgres]'. Set connection variables before starting Clip K.\n\n"
            "MySQL: CLIPK_MYSQL_HOST, CLIPK_MYSQL_USER, CLIPK_MYSQL_DATABASE; optional CLIPK_MYSQL_PORT, CLIPK_MYSQL_PASSWORD, CLIPK_MYSQL_SSL_CA.\n\n"
            "PostgreSQL: CLIPK_POSTGRES_HOST, CLIPK_POSTGRES_USER, CLIPK_POSTGRES_DATABASE; optional CLIPK_POSTGRES_PORT, CLIPK_POSTGRES_PASSWORD, CLIPK_POSTGRES_SSLMODE (default verify-full), CLIPK_POSTGRES_SSLROOTCERT.\n\n"
            "Credentials are not stored in Git. SQL traces are stored in .clipk/history.jsonl and include the SQL text; review literals before committing. The compiler can execute DDL/DML, not only SELECT. MySQL DDL may commit implicitly and may not roll back.",
            parent=self.root,
        )

    def open_project(self) -> None:
        selected = filedialog.askdirectory(title="Choose a project folder")
        if not selected:
            return
        root = Path(selected)
        self.project_root = root
        self.last_discovery = None
        self.scaffold_button.configure(state="disabled")
        self.project_label.configure(text=str(root))
        for child in self.file_tree.get_children():
            self.file_tree.delete(child)
        try:
            files, languages = inventory(root)
            for relative in files:
                suffix = Path(relative).suffix.lower()
                language = LANGUAGES.get(suffix, "Unknown")
                self.file_tree.insert("", "end", text=relative, values=(language,))
            summary = [f"Files inventoried: {len(files)}", "Languages by extension:"]
            summary.extend(f"  {language}: {count}" for language, count in sorted(languages.items()))
            manifest = root / "clipk.project"
            if manifest.is_file():
                project = parse_project(root)
                self.project_obj = project
                self.plan_button.configure(state="normal")
                self.project_run_button.configure(state="normal")
                self.doctor_button.configure(state="normal")
                summary.extend(["", f"Clip K project: {project.name}", f"Declared components: {len(project.components)}", f"Connections: {len(project.connections)}"])
                summary.extend(f"  {item.name} · {item.language} · {item.input_type} → {item.output_type} · {item.entrypoint or 'command: ' + ' '.join(item.command)}" for item in project.ordered_components())
            else:
                self.project_obj = None
                self.plan_button.configure(state="disabled")
                self.project_run_button.configure(state="disabled")
                self.doctor_button.configure(state="disabled")
                summary.extend(["", "No clipk.project manifest found.", "Inventory only; project code was not executed."])
            self._set_project_summary("\n".join(summary))
            self.status.configure(text="Project inventory complete · source files untouched")
        except (OSError, ProjectError, ValueError) as exc:
            self.project_obj = None
            self.plan_button.configure(state="disabled")
            self.project_run_button.configure(state="disabled")
            self.doctor_button.configure(state="disabled")
            self._set_project_summary(f"Project inspection failed:\n{exc}")
            self.status.configure(text="Project inspection failed")

    def show_plan(self) -> None:
        if self.project_obj is None:
            return
        project = self.project_obj
        lines = [f"Execution plan · {project.name}"]
        for index, component in enumerate(project.ordered_components(), 1):
            source = "user input" if component.input_type == "none" else "connected component result"
            adapter = f"entrypoint {component.entrypoint}" if component.entrypoint else f"command {' '.join(component.command)}"
            lines.append(f"{index}. {component.name} [{component.language}] · input: {source} · output: {component.output_type} · {adapter}")
        lines.append("\nReview commands and trusted source files before approving execution.")
        self._set_project_summary("\n".join(lines))

    def check_toolchains(self) -> None:
        if self.project_obj is None:
            return
        report = inspect_toolchains(self.project_obj)
        lines = [f"Toolchain preflight · {report.project}", "No project code was executed.", ""]
        for check in report.checks:
            status = "available" if check.available else "MISSING"
            location = f" · {check.resolved}" if check.resolved else ""
            lines.append(f"{status} · {check.component} [{check.language}] requires {check.requested}{location}")
        if report.ready:
            lines.append("\nDeclared executables are present. This does not verify package dependencies or runtime compatibility.")
            self.status.configure(text="Toolchain preflight complete · all declared executables found")
        else:
            lines.append("\nInstall or configure missing toolchains before execution.")
            self.status.configure(text="Toolchain preflight found missing executables")
        self._set_project_summary("\n".join(lines))

    def discover_functions(self) -> None:
        if self.project_root is None:
            messagebox.showinfo("Choose a project", "Open a project folder first.", parent=self.root)
            return
        if self.worker_active:
            return
        snapshot_root = self.project_root.resolve()
        self.worker_active = True
        self.discover_button.configure(state="disabled")
        self.scaffold_button.configure(state="disabled")
        self.status.configure(text="Discovering functions in the background · no code executed")

        def worker() -> None:
            try:
                result = discover_entries(snapshot_root)
                self.worker_queue.put(("discovery_success", (snapshot_root, result)))
            except Exception as exc:
                self.worker_queue.put(("discovery_error", (snapshot_root, str(exc))))

        threading.Thread(target=worker, daemon=True).start()

    def _show_discovery_result(self, result: DiscoveryResult) -> None:
        self.last_discovery = result
        try:
            build_scaffold(result)
        except ValueError:
            self.scaffold_button.configure(state="disabled")
        else:
            self.scaffold_button.configure(state="normal")
        lines = [
            f"Static discovery · {result.recognized_files} files inventoried",
            "Code was not executed. No connections were created.",
            f"Analyzers: {', '.join(result.analyzed_languages) or 'none'}",
            "",
        ]
        for item in result.candidates:
            args = ", ".join(item.parameters) if item.parameters else "signature unavailable"
            status = "built-in signature supported" if item.built_in_entrypoint_supported else "signature/adapter review required"
            lines.append(f"{item.source}:{item.line} · {item.language} · {item.name}({args}) · {status}")
            lines.append(f"  {item.evidence} · {item.confidence}")
        if not result.candidates:
            lines.append("No callable candidates found by the available analyzers.")
        lines.append("")
        lines.append("Connection suggestions · explicit type evidence · review required")
        for suggestion in result.suggestions:
            lines.append(
                f"{suggestion.producer_source}:{suggestion.producer_line} {suggestion.producer} → "
                f"{suggestion.consumer_source}:{suggestion.consumer_line} {suggestion.consumer}"
            )
            lines.append(f"  {suggestion.matched_type} · {suggestion.confidence}")
        if not result.suggestions:
            lines.append("No matching explicit type annotations found.")
        for diagnostic in result.diagnostics:
            lines.append(f"Warning · {diagnostic.source}: {diagnostic.message}")
        self._set_project_summary("\n".join(lines))
        self.status.configure(text=f"Static discovery complete · {len(result.candidates)} candidates · no code executed")

    def create_manifest_draft(self) -> None:
        if self.project_root is None or self.last_discovery is None:
            return
        target_name = filedialog.asksaveasfilename(
            parent=self.root,
            title="Save Clip K manifest draft",
            initialdir=str(self.project_root),
            initialfile="clipk.project.draft",
            defaultextension=".clipk",
            filetypes=(("Clip K manifest", "*.clipk"), ("All files", "*.*")),
        )
        if not target_name:
            return
        target = Path(target_name).resolve()
        project_root = self.project_root.resolve()
        if target.parent != project_root:
            messagebox.showerror("Choose a file in the project folder", "The draft must stay in the analyzed project folder so its relative source paths remain valid.", parent=self.root)
            return
        if target.exists():
            messagebox.showerror("Draft already exists", "Choose a new file name. Existing files are never overwritten.", parent=self.root)
            return
        try:
            # Re-scan immediately before writing so this draft reflects the current source files.
            current = discover_entries(project_root)
            draft = build_scaffold(current)
            source_paths = {(project_root / item.source).resolve() for item in current.candidates}
            if target in source_paths:
                raise ValueError("The selected destination is one of the discovered source files.")
        except (OSError, ValueError) as exc:
            messagebox.showerror("Could not create manifest draft", str(exc), parent=self.root)
            self.scaffold_button.configure(state="disabled")
            return
        warning_text = ""
        if draft.warnings:
            warning_text = "\n\nSuggestions omitted from this draft:\n" + "\n".join(f"• {warning}" for warning in draft.warnings)
        confirmed = messagebox.askyesno(
            "Create review-only draft?",
            f"Write {draft.components} component(s) and {draft.connections} connection(s) to:\n{target}\n\n"
            "This is a draft based on exact textual type annotations. It does not prove runtime compatibility, execute code, or modify source files. Review it before use."
            + warning_text,
            parent=self.root,
        )
        if not confirmed:
            return
        try:
            with target.open("x", encoding="utf-8", newline="\n") as handle:
                handle.write(draft.text)
        except OSError as exc:
            messagebox.showerror("Could not create manifest draft", str(exc), parent=self.root)
            return
        self.last_discovery = current
        self.status.configure(text=f"Review-only manifest draft created · {target.name} · source files untouched")
        summary = self.project_summary.get("1.0", "end-1c")
        self._set_project_summary(summary + f"\n\nManifest draft created: {target}")

    def run_project_ui(self) -> None:
        if self.project_obj is None or self.worker_active:
            return
        project = self.project_obj
        confirmed = messagebox.askyesno(
            "Run project components?",
            f"Execute {len(project.components)} declared component(s) from:\n{project.root}\n\n"
            "This runs project code with your Windows account permissions. Only continue if you trust this project.",
            icon="warning", parent=self.root,
        )
        if not confirmed:
            return
        self.worker_active = True
        self.project_run_button.configure(state="disabled")
        self.status.configure(text="Running declared components…")

        def worker() -> None:
            try:
                result = run_project(project)
                self.worker_queue.put(("project_success", result))
            except Exception as exc:
                self.worker_queue.put(("project_error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def _set_report(self, text: str) -> None:
        self.report_text.configure(state="normal")
        self.report_text.delete("1.0", "end")
        self.report_text.insert("1.0", text)
        self.report_text.configure(state="disabled")

    def _on_sql_changed(self, _event: tk.Event) -> None:
        if not self.sql_editor.edit_modified():
            return
        self.sql_editor.edit_modified(False)
        if self.last_report is not None:
            self.last_report = None
            self.run_button.configure(state="disabled")
            self.report_badge.configure(text="STALE · REANALYZE", bg="#fff0d8", fg=WARNING)
            self.status.configure(text="SQL changed · analyze again before execution")

    def _set_project_summary(self, text: str) -> None:
        self.project_summary.configure(state="normal")
        self.project_summary.delete("1.0", "end")
        self.project_summary.insert("1.0", text)
        self.project_summary.configure(state="disabled")


def main() -> None:
    root = tk.Tk()
    ClipKDesktop(root)
    root.mainloop()


if __name__ == "__main__":
    main()

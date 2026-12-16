from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from . import __version__
from .compat import get_compatibility_module_by_pair, list_compatibility_modules
from .discovery import discover_entries
from .doctor import inspect_toolchains
from .engine import RunError, run_project
from .git_patch import GitPatchError, git_root, initialize_patch, read_history, record_compatibility
from .project import ProjectError, parse_project
from .scaffold import build_scaffold
from .scanner import inventory


def main() -> None:
    _configure_console_encoding()
    parser = argparse.ArgumentParser(prog="clipk", description="Clip K Engineer — análise e execução explícita de projetos poliglotas")
    parser.add_argument("--version", action="version", version=f"clipk {__version__}")
    subparsers = parser.add_subparsers(dest="action", required=True)
    for name in ("inspect", "plan", "run"):
        sub = subparsers.add_parser(name)
        sub.add_argument("project", nargs="?", default=".")
        if name == "run":
            sub.add_argument("--timeout", type=float, default=10.0)
            sub.add_argument("--approve-execution", action="store_true", help="confirma explicitamente a execução dos componentes declarados")
    discover = subparsers.add_parser("discover", help="descobre funções candidatas sem executar o código")
    discover.add_argument("path", nargs="?", default=".", help="pasta de projeto ou arquivo Python/JavaScript")
    scaffold = subparsers.add_parser("scaffold", help="gera um rascunho revisável de manifesto a partir de sugestões tipadas")
    scaffold.add_argument("path", nargs="?", default=".", help="pasta do projeto a analisar")
    scaffold.add_argument("--output", type=Path, help="nome do manifesto de rascunho dentro da pasta analisada")
    doctor = subparsers.add_parser("doctor", help="verifica executáveis declarados sem iniciar código do projeto")
    doctor.add_argument("project", nargs="?", default=".")
    doctor.add_argument("--json", action="store_true", help="imprime o resultado em JSON")
    compat = subparsers.add_parser("compat", help="módulos de compatibilidade entre dialetos")
    compat_actions = compat.add_subparsers(dest="compat_action", required=True)
    compat_actions.add_parser("modules", help="lista módulos de compatibilidade instalados")
    for name in ("analyze", "run"):
        sub = compat_actions.add_parser(name)
        sub.add_argument("--from", dest="source", required=True, help="dialeto de origem, por exemplo postgresql")
        sub.add_argument("--to", dest="target", required=True, help="dialeto alvo, por exemplo mysql")
        sub.add_argument("file", type=Path, help="arquivo SQL original; nunca é modificado")
        sub.add_argument("--project", type=Path, help="raiz do projeto Git onde o remendo e o histórico .clipk serão versionados")
        if name == "run":
            sub.add_argument("--approve-execution", action="store_true", help="autoriza executar no banco configurado")
    patch = subparsers.add_parser("patch", help="gerencia a especificação e o histórico Git do remendo")
    patch_actions = patch.add_subparsers(dest="patch_action", required=True)
    patch_init = patch_actions.add_parser("init", help="cria .clipk/patch.json em um repositório Git existente")
    patch_init.add_argument("project", nargs="?", type=Path, default=Path("."))
    patch_history = patch_actions.add_parser("history", help="exibe as operações Clip K registradas em Git")
    patch_history.add_argument("project", nargs="?", type=Path, default=Path("."))
    args = parser.parse_args()
    try:
        if args.action == "discover":
            result = discover_entries(Path(args.path))
            print(json.dumps(result.as_dict(), ensure_ascii=False, indent=2))
            return
        if args.action == "scaffold":
            discovery = discover_entries(Path(args.path))
            draft = build_scaffold(discovery)
            target = (args.output if args.output is not None else discovery.root / "clipk.project.draft").resolve()
            if target.parent != discovery.root.resolve():
                raise ProjectError("O rascunho deve ficar dentro da pasta analisada para manter os caminhos de fonte relativos válidos.")
            source_paths = {(discovery.root / item.source).resolve() for item in discovery.candidates}
            if target in source_paths:
                raise ProjectError("O destino do rascunho coincide com um arquivo-fonte descoberto.")
            with target.open("x", encoding="utf-8", newline="\n") as handle:
                handle.write(draft.text)
            print(f"Rascunho criado: {target}\nComponentes: {draft.components}\nConexões: {draft.connections}")
            print("Nenhum código foi executado ou modificado; revise assinaturas, tipos e conexões antes de usar o manifesto.")
            for warning in draft.warnings:
                print(f"Aviso: {warning}")
            return
        if args.action == "compat":
            if args.compat_action == "modules":
                modules = list_compatibility_modules()
                print(json.dumps([{
                    "id": module.identifier,
                    "source": module.source,
                    "target": module.target,
                    "label": module.label,
                    "mode": module.mode,
                    "summary": module.summary,
                } for module in modules], ensure_ascii=False, indent=2))
                return
            module = get_compatibility_module_by_pair(args.source, args.target)
            sql = args.file.read_text(encoding="utf-8")
            project_path = args.project or args.file.resolve().parent
            try:
                project_git_root = git_root(project_path)
            except GitPatchError as exc:
                raise GitPatchError(f"Operações de compatibilidade são registradas em Git. Inicialize o remendo com 'clipk patch init <projeto>' ou informe --project. Detalhe: {exc}") from exc
            try:
                report = module.analyze(sql)
            except (ValueError, RuntimeError) as exc:
                history = record_compatibility(
                    project_git_root, action="compile-failed", module=module.identifier,
                    source=module.source, target=module.target, source_sql=sql,
                    target_sql=(), transformations=(str(exc),),
                    status=f"failed:{type(exc).__name__}",
                    source_file=str(args.file.resolve()),
                )
                raise ProjectError(f"Compilação bloqueada; motivo registrado em {history.relative_to(project_git_root)}: {exc}") from exc
            output = {
                "module": module.identifier,
                "status": report.status,
                "statements": len(report.statements),
                "source_modified": False,
                "execution_mode": "AST compilation in memory" if module.mode == "ast-compilation" else "checked adaptation in memory",
                "transformations": list(report.transformations),
                "target_statements": list(report.adapted_statements),
                "confidence_limit": "translated to target dialect; successful parsing is not a complete semantic-equivalence or target-execution proof",
                "findings": [{"feature": item.feature, "message": item.message} for item in report.findings],
            }
            history = record_compatibility(
                project_git_root, action=args.compat_action, module=module.identifier,
                source=module.source, target=module.target, source_sql=sql,
                target_sql=report.adapted_statements,
                transformations=(*report.transformations, *(f"{item.feature}: {item.message}" for item in report.findings)),
                status=report.status, source_file=str(args.file.resolve()),
            )
            output["git_history"] = str(history.relative_to(project_git_root))
            if args.compat_action == "analyze":
                print(json.dumps(output, ensure_ascii=False, indent=2))
                if report.status == "blocked":
                    raise SystemExit(3)
                return
            if report.status != "candidate":
                print(json.dumps(output, ensure_ascii=False, indent=2))
                raise ProjectError("Execução negada: o módulo detectou recursos sem regra de adaptação ou compatibilidade confirmada.")
            if not args.approve_execution:
                if not sys.stdin.isatty():
                    raise ProjectError("Execução bloqueada. Revise a análise e use --approve-execution para autorizar.")
                try:
                    answer = input(f"Executar {len(report.statements)} instruções em {module.target} após a tradução? [s/N] ").strip().lower()
                except EOFError:
                    raise ProjectError("Execução bloqueada sem confirmação interativa. Revise a análise e use --approve-execution para autorizar.") from None
                if answer not in {"s", "sim"}:
                    record_compatibility(
                        project_git_root, action="run-cancelled", module=module.identifier,
                        source=module.source, target=module.target, source_sql=sql,
                        target_sql=report.adapted_statements, transformations=report.transformations,
                        status="cancelled-by-user", source_file=str(args.file.resolve()),
                    )
                    print("Execução cancelada.")
                    return
            try:
                record_compatibility(
                    project_git_root, action="run-started", module=module.identifier,
                    source=module.source, target=module.target, source_sql=sql,
                    target_sql=report.adapted_statements, transformations=report.transformations,
                    status="running", source_file=str(args.file.resolve()),
                )
                output["results"] = module.execute(sql)
            except Exception as exc:
                record_compatibility(
                    project_git_root, action="run-failed", module=module.identifier,
                    source=module.source, target=module.target, source_sql=sql,
                    target_sql=report.adapted_statements, transformations=report.transformations,
                    status=f"failed:{type(exc).__name__}", source_file=str(args.file.resolve()),
                )
                raise
            history = record_compatibility(
                project_git_root, action="run", module=module.identifier,
                source=module.source, target=module.target, source_sql=sql,
                target_sql=report.adapted_statements, transformations=report.transformations,
                status="success", source_file=str(args.file.resolve()),
            )
            output["git_history"] = str(history.relative_to(project_git_root))
            print(json.dumps(output, ensure_ascii=False, indent=2, default=str))
            return
        if args.action == "patch":
            if args.patch_action == "init":
                root, manifest = initialize_patch(args.project)
                print(f"Remendo Clip K inicializado: {manifest}\nRepositório Git: {root}")
            else:
                print(json.dumps(read_history(args.project), ensure_ascii=False, indent=2))
            return
        project = parse_project(Path(args.project))
        if args.action == "doctor":
            report = inspect_toolchains(project)
            if args.json:
                print(json.dumps(report.as_dict(), ensure_ascii=False, indent=2))
            else:
                print(f"Pré-voo de toolchains para {report.project}:")
                for check in report.checks:
                    status = "disponível" if check.available else "AUSENTE"
                    location = f" — {check.resolved}" if check.resolved else ""
                    print(f"  {status}: {check.component} [{check.language}] precisa {check.requested}{location}")
                print("Nenhum código foi executado.")
            if not report.ready:
                raise SystemExit(4)
            return
        if args.action == "inspect":
            files, languages = inventory(project.root)
            print(f"Projeto: {project.name}\nComponentes: {len(project.components)}\nConexões: {len(project.connections)}")
            print(f"Arquivos inventariados: {len(files)}")
            print("Linguagens reconhecidas por extensão:")
            for language, count in sorted(languages.items()):
                print(f"  {language}: {count}")
            print("Reconhecimento por extensão não implica análise sintática, semântica ou execução.")
            for component in project.ordered_components():
                entry = f", entrypoint {component.entrypoint}" if component.entrypoint else f", command {' '.join(component.command)}"
                print(f"  {component.name}: {component.language} ({component.input_type} -> {component.output_type}{entry}) [fonte: {component.source}]")
        elif args.action == "plan":
            print(f"Plano validado para {project.name}:")
            for index, component in enumerate(project.ordered_components(), 1):
                source = "entrada do usuário" if component.input_type == "none" else "componente conectado"
                adapter = f"entrypoint {component.entrypoint}" if component.entrypoint else f"command {' '.join(component.command)}"
                print(f"  {index}. {component.name} [{component.language}] recebe {source}, produz {component.output_type}; {adapter}")
            print("As conexões são declarações explícitas do projeto; nenhuma inferência automática foi feita.")
        else:
            if not args.approve_execution:
                if not sys.stdin.isatty():
                    raise ProjectError("Execução bloqueada. Revise 'clipk plan' e use --approve-execution para autorizar.")
                try:
                    answer = input(f"Executar {len(project.components)} componentes de '{project.name}'? [s/N] ").strip().lower()
                except EOFError:
                    raise ProjectError("Execução bloqueada sem confirmação interativa. Revise 'clipk plan' e use --approve-execution para autorizar.") from None
                if answer not in {"s", "sim"}:
                    print("Execução cancelada.")
                    return
            records = run_project(project, timeout=args.timeout)
            print(json.dumps({"project": project.name, "status": "success", "components": records}, ensure_ascii=False, indent=2))
    except (ProjectError, RunError, GitPatchError, RuntimeError, ValueError, OSError) as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc


def _configure_console_encoding() -> None:
    """Keep Portuguese labels and arrows readable on legacy Windows code pages."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="backslashreplace")


if __name__ == "__main__":
    main()

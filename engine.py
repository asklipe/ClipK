"""Constrained subprocess runtime for explicit, approved pipeline graphs."""

from __future__ import annotations

import os
import subprocess
import sys
import json
from typing import Any

from .contracts import ContractError, reject_json_constant, validate_value
from .project import Project


class RunError(RuntimeError):
    pass


def run_project(project: Project, timeout: float = 10.0, max_output: int = 1_000_000) -> list[dict[str, Any]]:
    results: dict[str, Any] = {}
    records: list[dict[str, Any]] = []
    incoming = {edge.consumer: edge for edge in project.connections}
    for component in project.ordered_components():
        if component.input_type == "none":
            payload = None
        else:
            edge = incoming[component.name]
            payload = results[edge.producer]
        if component.input_schema is not None:
            try:
                validate_value(component.input_schema, payload)
            except ContractError as exc:
                raise RunError(f"Contrato de entrada do componente '{component.name}' violado: {exc}") from exc
        if component.entrypoint:
            source_path = str((project.root / component.source).resolve())
            if component.language.lower() == "python":
                adapter = (
                    "import contextlib, inspect, json, runpy, sys; "
                    "source, name = sys.argv[1], sys.argv[2]; "
                    "has_input = sys.argv[3] == '1'; "
                    "protocol_out = sys.stdout; "
                    "payload = json.load(sys.stdin)['input']; "
                    "context = contextlib.redirect_stdout(sys.stderr); context.__enter__(); "
                    "namespace = runpy.run_path(source); "
                    "function = namespace.get(name); "
                    "callable(function) or (_ for _ in ()).throw(RuntimeError('entrypoint is not callable')); "
                    "result = function(payload) if has_input else function(); context.__exit__(None, None, None); "
                    "inspect.isawaitable(result) and (_ for _ in ()).throw(TypeError('async Python entrypoints are not supported')); "
                    "protocol_out.write(json.dumps(result, ensure_ascii=False)); protocol_out.write('\\n')"
                )
                command = [sys.executable, "-c", adapter, source_path, component.entrypoint,
                           "1" if component.input_type != "none" else "0"]
            else:
                adapter = (
                    "const fs=require('fs'),path=require('path');"
                    "console.log=(...args)=>process.stderr.write(args.join(' ')+'\\n');"
                    "const source=process.argv[1],name=process.argv[2];"
                    "const hasInput=process.argv[3]==='1';"
                    "const request=JSON.parse(fs.readFileSync(0,'utf8'));"
                    "let mod; try{mod=require(path.resolve(source));}catch(e){console.error(e.stack||e);process.exit(1)}"
                    "const fn=name==='default'?(typeof mod==='function'?mod:mod.default):mod[name];"
                    "if(typeof fn!=='function'){console.error('entrypoint is not callable');process.exit(2)}"
                    "Promise.resolve().then(()=>fn(...(hasInput?[request.input]:[]))).then(value=>{"
                    "const json=JSON.stringify(value);if(json===undefined)throw new Error('entrypoint returned undefined');"
                    "process.stdout.write(json+'\\n');"
                    "}).catch(e=>{console.error(e.stack||e);process.exitCode=1});"
                )
                command = ["node", "-e", adapter, source_path, component.entrypoint,
                           "1" if component.input_type != "none" else "0"]
        else:
            command = list(component.command)
            executable = command[0]
            if executable in {"python", "python3", "py"}:
                command[0] = sys.executable
        env = {key: value for key, value in os.environ.items() if key in {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP"}}
        try:
            request = json.dumps({"input": payload}, ensure_ascii=False, allow_nan=False)
        except ValueError as exc:
            raise RunError(f"Entrada do componente '{component.name}' não é um valor JSON válido.") from exc
        try:
            process = subprocess.run(
                command, input=request,
                text=True, capture_output=True, cwd=project.root, env=env,
                timeout=timeout, shell=False, check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise RunError(f"Componente '{component.name}' excedeu {timeout:g}s.") from exc
        except OSError as exc:
            raise RunError(
                f"Não foi possível iniciar o componente '{component.name}' "
                f"({command[0]}): {exc}. Verifique se a toolchain está instalada e no PATH."
            ) from exc
        stdout = process.stdout
        if len(stdout.encode("utf-8")) > max_output or len(process.stderr.encode("utf-8")) > max_output:
            raise RunError(f"Componente '{component.name}' excedeu o limite de saída.")
        if process.returncode != 0:
            detail = process.stderr.strip() or f"código de saída {process.returncode}"
            raise RunError(f"Componente '{component.name}' falhou: {detail}")
        try:
            result = json.loads(stdout, parse_constant=reject_json_constant)
        except ValueError as exc:
            raise RunError(f"Componente '{component.name}' deve escrever somente um valor JSON em stdout.") from exc
        if component.output_schema is not None:
            try:
                validate_value(component.output_schema, result)
            except ContractError as exc:
                raise RunError(f"Contrato de saída do componente '{component.name}' violado: {exc}") from exc
        results[component.name] = result
        records.append({"component": component.name, "language": component.language, "result": result})
    return records

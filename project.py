"""Parser and validator for the initial, line-oriented .clipk project format."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import json
import shlex
import re

from .contracts import ContractError, reject_json_constant, validate_schema


class ProjectError(ValueError):
    pass


@dataclass
class Component:
    name: str
    language: str = ""
    command: list[str] = field(default_factory=list)
    input_type: str = ""
    output_type: str = ""
    source: str = ""
    entrypoint: str = ""
    input_schema: dict | None = None
    output_schema: dict | None = None


@dataclass
class Connection:
    producer: str
    output_port: str
    consumer: str
    input_port: str
    line: int


@dataclass
class Project:
    root: Path
    name: str
    components: dict[str, Component]
    connections: list[Connection]
    manifest: Path

    def ordered_components(self) -> list[Component]:
        incoming = {name: 0 for name in self.components}
        outgoing: dict[str, list[str]] = {name: [] for name in self.components}
        for edge in self.connections:
            incoming[edge.consumer] += 1
            outgoing[edge.producer].append(edge.consumer)
        ready = sorted(name for name, degree in incoming.items() if degree == 0)
        order: list[str] = []
        while ready:
            current = ready.pop(0)
            order.append(current)
            for target in sorted(outgoing[current]):
                incoming[target] -= 1
                if incoming[target] == 0:
                    ready.append(target)
                    ready.sort()
        if len(order) != len(self.components):
            raise ProjectError("Conexões cíclicas: o protótipo aceita apenas fluxos acíclicos.")
        return [self.components[name] for name in order]


def parse_project(path: Path) -> Project:
    manifest = path / "clipk.project" if path.is_dir() else path
    try:
        text = manifest.read_text(encoding="utf-8")
    except OSError as exc:
        raise ProjectError(f"Não foi possível ler {manifest}: {exc}") from exc
    return parse_project_text(text, manifest)


def parse_project_text(text: str, manifest: Path) -> Project:
    """Parse and validate manifest text relative to its intended project location."""
    manifest = manifest.resolve()
    lines = text.splitlines()
    if not lines or lines[0].strip() != "clipk 1":
        raise ProjectError("A primeira linha deve ser 'clipk 1'.")

    name = ""
    components: dict[str, Component] = {}
    connections: list[Connection] = []
    current: Component | None = None
    for number, raw in enumerate(lines[1:], start=2):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        words = shlex.split(line)
        if words[0] == "project" and len(words) == 2 and current is None:
            if name:
                raise ProjectError(f"Linha {number}: declaração project duplicada.")
            name = words[1]
        elif words[0] == "component" and len(words) == 2:
            current = Component(name=words[1])
            if current.name in components:
                raise ProjectError(f"Linha {number}: componente duplicado: {current.name}.")
            components[current.name] = current
        elif words[0] == "end" and len(words) == 1 and current is not None:
            current = None
        elif words[0] == "connect" and len(words) in {2, 4} and current is None:
            try:
                if len(words) == 4:
                    if words[2] != "->":
                        raise ValueError("missing arrow")
                    left, right = words[1], words[3]
                else:
                    left, right = words[1].split("->", 1)
                producer, output_port = left.split(".", 1)
                consumer, input_port = right.split(".", 1)
            except ValueError as exc:
                raise ProjectError(f"Linha {number}: use connect origem.porta -> destino.porta.") from exc
            connections.append(Connection(producer, output_port, consumer, input_port, number))
        elif current is not None and words[0] in {"language", "input", "output", "source", "command", "entrypoint", "input-schema", "output-schema"}:
            key, values = words[0], words[1:]
            if not values:
                raise ProjectError(f"Linha {number}: {key} requer um valor.")
            if key == "command":
                current.command = values
            elif key == "entrypoint":
                current.entrypoint = " ".join(values)
            elif key in {"input-schema", "output-schema"}:
                schema_path = " ".join(values)
                schema = _load_schema(manifest.parent, schema_path)
                setattr(current, "input_schema" if key == "input-schema" else "output_schema", schema)
            else:
                setattr(current, {"language": "language", "input": "input_type", "output": "output_type", "source": "source"}[key], " ".join(values))
        else:
            raise ProjectError(f"Linha {number}: declaração inválida ou fora de componente: {line}")
    if current is not None:
        raise ProjectError(f"Componente '{current.name}' sem end.")
    if not name:
        raise ProjectError("Declaração project obrigatória.")
    if not components:
        raise ProjectError("O projeto não declara componentes.")

    for component in components.values():
        if not all((component.language, component.input_type, component.output_type, component.source)):
            raise ProjectError(f"Componente '{component.name}' exige language, input, output e source.")
        if bool(component.command) == bool(component.entrypoint):
            raise ProjectError(f"Componente '{component.name}' deve declarar command ou entrypoint, exclusivamente.")
        if component.command and len(component.command) < 2:
            raise ProjectError(f"Componente '{component.name}': command deve indicar executor e argumentos.")
        if component.entrypoint:
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", component.entrypoint):
                raise ProjectError(f"Componente '{component.name}': entrypoint deve ser um nome simples de função.")
            if component.language.lower() not in {"python", "javascript", "node"}:
                raise ProjectError(f"Componente '{component.name}': adaptadores embutidos aceitam Python e JavaScript/Node.js; use command para outro runtime.")
        _safe_project_path(manifest.parent, component.source)
        if component.input_type == "none" and component.input_schema is not None:
            raise ProjectError(f"Componente '{component.name}': input-schema não se aplica a input none.")

    seen_inputs: set[tuple[str, str]] = set()
    for edge in connections:
        if edge.producer not in components or edge.consumer not in components:
            raise ProjectError(f"Linha {edge.line}: conexão referencia componente inexistente.")
        source, target = components[edge.producer], components[edge.consumer]
        if edge.output_port != "result" or edge.input_port != "value":
            raise ProjectError(f"Linha {edge.line}: portas aceitas nesta versão: result -> value.")
        if source.output_type != target.input_type:
            raise ProjectError(f"Linha {edge.line}: tipo incompatível ({source.output_type} -> {target.input_type}).")
        key = (edge.consumer, edge.input_port)
        if key in seen_inputs:
            raise ProjectError(f"Linha {edge.line}: entrada recebe mais de uma conexão; junções ainda não são suportadas.")
        seen_inputs.add(key)
    for component in components.values():
        if component.input_type != "none" and (component.name, "value") not in seen_inputs:
            raise ProjectError(f"Componente '{component.name}' requer entrada '{component.input_type}' sem conexão.")
        if component.input_type == "none" and (component.name, "value") in seen_inputs:
            raise ProjectError(f"Componente '{component.name}' não aceita entrada, mas recebeu uma conexão.")
    project = Project(manifest.parent.resolve(), name, components, connections, manifest.resolve())
    project.ordered_components()
    return project


def _safe_project_path(root: Path, value: str) -> Path:
    candidate = (root / value).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError as exc:
        raise ProjectError(f"Caminho fora do projeto não permitido: {value}") from exc
    if not candidate.is_file():
        raise ProjectError(f"Arquivo do projeto não encontrado: {value}")
    return candidate


def _load_schema(root: Path, value: str) -> dict:
    path = _safe_project_path(root, value)
    try:
        schema = json.loads(path.read_text(encoding="utf-8"), parse_constant=reject_json_constant)
        validate_schema(schema, value)
    except (OSError, UnicodeError, json.JSONDecodeError, ContractError) as exc:
        raise ProjectError(f"Schema inválido em '{value}': {exc}") from exc
    return schema

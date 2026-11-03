"""Generate review-only .clipk manifests from explicit type-evidence suggestions."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import re
import shlex

from .discovery import DiscoveryResult, EntryPointCandidate
from .project import parse_project_text


@dataclass(frozen=True)
class Scaffold:
    text: str
    components: int
    connections: int
    warnings: tuple[str, ...]


def build_scaffold(result: DiscoveryResult, project_name: str | None = None) -> Scaffold:
    candidates: dict[tuple[str, str], EntryPointCandidate] = {}
    ambiguous: set[tuple[str, str]] = set()
    for item in result.candidates:
        if item.language != "Python" or not item.built_in_entrypoint_supported:
            continue
        key = (item.source, item.name)
        if key in candidates:
            ambiguous.add(key)
        else:
            candidates[key] = item
    for key in ambiguous:
        candidates.pop(key, None)
    edges = []
    warnings: list[str] = []
    for key in sorted(ambiguous):
        warnings.append(f"Símbolo ambíguo ignorado por definições duplicadas: {key[0]}:{key[1]}.")
    for suggestion in result.suggestions:
        producer_key = (suggestion.producer_source, suggestion.producer)
        consumer_key = (suggestion.consumer_source, suggestion.consumer)
        producer, consumer = candidates.get(producer_key), candidates.get(consumer_key)
        if not producer or not consumer:
            warnings.append(f"Ignorada sugestão sem entrypoint Python embutido: {suggestion.producer} -> {suggestion.consumer}.")
            continue
        if not producer.return_annotation or len(producer.parameters) > 1:
            warnings.append(f"Ignorado produtor com assinatura não suportada: {producer.source}:{producer.name}.")
            continue
        if (len(consumer.parameters) != 1 or len(consumer.parameter_annotations) != 1
                or not consumer.parameter_annotations[0] or consumer.parameters[0].startswith(("*", "**"))):
            warnings.append(f"Ignorado consumidor sem exatamente um parâmetro anotado: {consumer.source}:{consumer.name}.")
            continue
        if producer.parameters and (len(producer.parameter_annotations) != 1
                                    or not producer.parameter_annotations[0]
                                    or producer.parameters[0].startswith(("*", "**"))):
            warnings.append(f"Ignorado produtor com entrada não suportada: {producer.source}:{producer.name}.")
            continue
        if _input_type(consumer) == "none":
            warnings.append(f"Ignorado tipo reservado 'none' na entrada: {consumer.source}:{consumer.name}.")
            continue
        if producer.asynchronous or consumer.asynchronous:
            warnings.append(f"Ignorada função async sem adaptador embutido: {producer.name} -> {consumer.name}.")
            continue
        edges.append((producer_key, consumer_key, suggestion))

    # Keep at most one predecessor for each input and reject any edge that would create a cycle.
    adjacency: dict[tuple[str, str], set[tuple[str, str]]] = {}
    incoming: set[tuple[str, str]] = set()
    accepted = []
    for producer_key, consumer_key, suggestion in sorted(edges, key=lambda edge: (edge[0], edge[1])):
        if consumer_key in incoming:
            warnings.append(f"Entrada já conectada; sugestão ignorada: {suggestion.producer} -> {suggestion.consumer}.")
            continue
        if _reachable(adjacency, consumer_key, producer_key):
            warnings.append(f"Aresta cíclica ignorada: {suggestion.producer} -> {suggestion.consumer}.")
            continue
        adjacency.setdefault(producer_key, set()).add(consumer_key)
        incoming.add(consumer_key)
        accepted.append((producer_key, consumer_key))

    roots = {key for key, candidate in candidates.items() if not candidate.parameters}
    reachable = _reachable_nodes(adjacency, roots)
    selected_edges = [(source, target) for source, target in accepted if source in reachable and target in reachable]
    used = {node for edge in selected_edges for node in edge}
    if not selected_edges:
        raise ValueError("Nenhuma sugestão tipada elegível para gerar um rascunho.")
    component_names = {key: _component_name(key) for key in used}
    if len(set(component_names.values())) != len(component_names):
        raise ValueError("Nomes de componentes colidem após normalização; renomeie os arquivos/fontes antes de gerar o rascunho.")

    lines = [
        "clipk 1",
        "# Rascunho gerado por descoberta estática. Revise os contratos e as conexões antes de executar.",
        "# Nenhum código-fonte foi modificado; sugestões não provam compatibilidade em runtime.",
        f"project {shlex.quote(project_name or _project_slug(result.root.name))}",
        "",
    ]
    for key in sorted(used, key=lambda item: component_names[item]):
        candidate = candidates[key]
        incoming_type = _input_type(candidate) if key in incoming else "none"
        output_type = candidate.return_annotation or "json"
        lines.extend([
            f"component {component_names[key]}",
            "  language python",
            f"  input {shlex.quote(incoming_type)}",
            f"  output {shlex.quote(output_type)}",
            f"  source {shlex.quote(candidate.source)}",
            f"  entrypoint {candidate.name}",
            "end",
            "",
        ])

    emitted_edges = 0
    for producer_key, consumer_key in selected_edges:
        lines.append(f"connect {component_names[producer_key]}.result -> {component_names[consumer_key]}.value")
        emitted_edges += 1
    if emitted_edges == 0:
        raise ValueError("Nenhuma conexão elegível restou depois da validação do rascunho.")
    text = "\n".join(lines) + "\n"
    _validate_rendered_manifest(text, result.root)
    return Scaffold(text, len(used), emitted_edges, tuple(warnings))


def _input_type(candidate: EntryPointCandidate) -> str:
    if not candidate.parameters:
        return "none"
    if len(candidate.parameters) == 1 and candidate.parameter_annotations:
        return candidate.parameter_annotations[0] or ""
    return ""


def _reachable_nodes(graph: dict[tuple[str, str], set[tuple[str, str]]], roots: set[tuple[str, str]]) -> set[tuple[str, str]]:
    seen: set[tuple[str, str]] = set()
    pending = list(roots)
    while pending:
        node = pending.pop()
        if node in seen:
            continue
        seen.add(node)
        pending.extend(graph.get(node, ()))
    return seen


def _validate_rendered_manifest(text: str, root: Path) -> None:
    """Validate syntax/contracts against the real project sources without executing them."""
    parse_project_text(text, root / "clipk.project.draft")


def _component_name(key: tuple[str, str]) -> str:
    source, function = key
    raw = f"{Path(source).with_suffix('').as_posix()}__{function}"
    name = re.sub(r"[^A-Za-z0-9_-]+", "_", raw).strip("_")
    if not name or not name[0].isalpha():
        name = "component_" + name
    return name


def _project_slug(value: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_-]+", "-", value).strip("-")
    return slug or "clipk-draft"


def _reachable(graph: dict[tuple[str, str], set[tuple[str, str]]], start: tuple[str, str], goal: tuple[str, str]) -> bool:
    pending = [start]
    seen: set[tuple[str, str]] = set()
    while pending:
        node = pending.pop()
        if node == goal:
            return True
        if node in seen:
            continue
        seen.add(node)
        pending.extend(graph.get(node, ()))
    return False

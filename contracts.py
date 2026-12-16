"""Small, explicit JSON Schema subset used for runtime component contracts."""

from __future__ import annotations

import math
from typing import Any


class ContractError(ValueError):
    """A schema is invalid or a runtime value violates its contract."""


_SCHEMA_URI = "https://json-schema.org/draft/2020-12/schema"
_KEYWORDS = {
    "$schema", "title", "description", "type", "enum", "const", "required",
    "properties", "additionalProperties", "items", "minLength", "maxLength",
    "minItems", "maxItems", "minimum", "maximum",
}
_TYPES = {"null", "boolean", "object", "array", "number", "integer", "string"}


def reject_json_constant(value: str) -> None:
    """Reject Python json's permissive NaN/Infinity extensions."""
    raise ValueError(f"valor não permitido em JSON: {value}")


def validate_schema(schema: Any, path: str = "schema") -> None:
    """Reject malformed or unsupported schema keywords before a project can run."""
    if not isinstance(schema, dict):
        raise ContractError(f"{path}: o schema deve ser um objeto JSON.")
    unknown = set(schema) - _KEYWORDS
    if unknown:
        keyword = sorted(unknown)[0]
        raise ContractError(f"{path}: keyword JSON Schema não suportada: {keyword}.")
    if "$schema" in schema and schema["$schema"] != _SCHEMA_URI:
        raise ContractError(f"{path}: somente JSON Schema Draft 2020-12 é aceito.")
    if "type" in schema:
        value = schema["type"]
        types = value if isinstance(value, list) else [value]
        if not types or any(not isinstance(item, str) or item not in _TYPES for item in types):
            raise ContractError(f"{path}: type deve nomear tipos JSON suportados.")
        if len(set(types)) != len(types):
            raise ContractError(f"{path}: type não pode repetir valores.")
    if "enum" in schema and (not isinstance(schema["enum"], list) or not schema["enum"]):
        raise ContractError(f"{path}: enum deve ser uma lista não vazia.")
    if "required" in schema:
        required = schema["required"]
        if not isinstance(required, list) or any(not isinstance(item, str) for item in required):
            raise ContractError(f"{path}: required deve ser uma lista de nomes.")
        if len(set(required)) != len(required):
            raise ContractError(f"{path}: required não pode repetir nomes.")
    if "properties" in schema:
        properties = schema["properties"]
        if not isinstance(properties, dict) or any(not isinstance(key, str) for key in properties):
            raise ContractError(f"{path}: properties deve ser um objeto de schemas.")
        for key, child in properties.items():
            validate_schema(child, f"{path}.properties.{key}")
    if "items" in schema:
        validate_schema(schema["items"], f"{path}.items")
    if "additionalProperties" in schema and not isinstance(schema["additionalProperties"], bool):
        validate_schema(schema["additionalProperties"], f"{path}.additionalProperties")
    for keyword in ("minLength", "maxLength", "minItems", "maxItems"):
        if keyword in schema and (type(schema[keyword]) is not int or schema[keyword] < 0):
            raise ContractError(f"{path}: {keyword} deve ser inteiro não negativo.")
    for keyword in ("minimum", "maximum"):
        if keyword in schema and (type(schema[keyword]) not in (int, float) or not math.isfinite(schema[keyword])):
            raise ContractError(f"{path}: {keyword} deve ser um número finito.")
    if "minLength" in schema and "maxLength" in schema and schema["minLength"] > schema["maxLength"]:
        raise ContractError(f"{path}: minLength não pode exceder maxLength.")
    if "minItems" in schema and "maxItems" in schema and schema["minItems"] > schema["maxItems"]:
        raise ContractError(f"{path}: minItems não pode exceder maxItems.")
    if "minimum" in schema and "maximum" in schema and schema["minimum"] > schema["maximum"]:
        raise ContractError(f"{path}: minimum não pode exceder maximum.")


def validate_value(schema: dict[str, Any], value: Any, path: str = "$") -> None:
    """Validate one JSON value against the supported Draft 2020-12 subset."""
    expected = schema.get("type")
    if expected is not None:
        expected_types = expected if isinstance(expected, list) else [expected]
        if not any(_matches_type(value, item) for item in expected_types):
            raise ContractError(f"{path}: esperado {' ou '.join(expected_types)}.")
    if "enum" in schema and not any(_json_equal(value, allowed) for allowed in schema["enum"]):
        raise ContractError(f"{path}: valor não pertence ao enum declarado.")
    if "const" in schema and not _json_equal(value, schema["const"]):
        raise ContractError(f"{path}: valor difere do const declarado.")
    if isinstance(value, dict):
        missing = [key for key in schema.get("required", ()) if key not in value]
        if missing:
            raise ContractError(f"{path}: propriedade obrigatória ausente: {missing[0]}.")
        properties = schema.get("properties", {})
        extra = schema.get("additionalProperties", True)
        for key, item in value.items():
            child_path = f"{path}.{key}"
            if key in properties:
                validate_value(properties[key], item, child_path)
            elif extra is False:
                raise ContractError(f"{child_path}: propriedade adicional não permitida.")
            elif isinstance(extra, dict):
                validate_value(extra, item, child_path)
    if isinstance(value, list):
        if len(value) < schema.get("minItems", 0):
            raise ContractError(f"{path}: array tem menos itens que o mínimo declarado.")
        if "maxItems" in schema and len(value) > schema["maxItems"]:
            raise ContractError(f"{path}: array excede o máximo de itens declarado.")
        if "items" in schema:
            for index, item in enumerate(value):
                validate_value(schema["items"], item, f"{path}[{index}]")
    if isinstance(value, str):
        if len(value) < schema.get("minLength", 0):
            raise ContractError(f"{path}: string menor que o mínimo declarado.")
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            raise ContractError(f"{path}: string excede o máximo declarado.")
    if type(value) in (int, float):
        if "minimum" in schema and value < schema["minimum"]:
            raise ContractError(f"{path}: número menor que o mínimo declarado.")
        if "maximum" in schema and value > schema["maximum"]:
            raise ContractError(f"{path}: número excede o máximo declarado.")


def _matches_type(value: Any, expected: str) -> bool:
    return {
        "null": value is None,
        "boolean": type(value) is bool,
        "object": isinstance(value, dict),
        "array": isinstance(value, list),
        "number": type(value) in (int, float),
        "integer": type(value) is int,
        "string": isinstance(value, str),
    }[expected]


def _json_equal(left: Any, right: Any) -> bool:
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(_json_equal(left[key], right[key]) for key in left)
    if isinstance(left, list):
        return len(left) == len(right) and all(_json_equal(a, b) for a, b in zip(left, right))
    return left == right

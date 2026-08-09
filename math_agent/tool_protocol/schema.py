"""Small deterministic JSON Schema validator for tool boundaries."""

from __future__ import annotations

from typing import Any, Mapping

from .errors import ToolProtocolError


def validate_json_schema(value: Any, schema: Mapping[str, Any], *, path: str) -> None:
    if not isinstance(schema, Mapping):
        raise ToolProtocolError("INVALID_REQUEST", f"{path} schema must be an object")
    alternatives = schema.get("anyOf")
    if isinstance(alternatives, list):
        errors: list[str] = []
        for option in alternatives:
            try:
                validate_json_schema(value, option, path=path)
                return
            except ToolProtocolError as exc:
                errors.append(exc.message)
        raise ToolProtocolError("INVALID_ARGUMENTS", f"{path} does not match any allowed schema: {'; '.join(errors)}")

    expected = schema.get("type")
    checks = {
        "null": value is None,
        "boolean": isinstance(value, bool),
        "integer": isinstance(value, int) and not isinstance(value, bool),
        "number": isinstance(value, (int, float)) and not isinstance(value, bool),
        "string": isinstance(value, str),
        "array": isinstance(value, list),
        "object": isinstance(value, dict),
    }
    if expected in checks and not checks[expected]:
        raise ToolProtocolError("INVALID_ARGUMENTS", f"{path} must be {expected}")
    if "enum" in schema and value not in schema["enum"]:
        raise ToolProtocolError("INVALID_ARGUMENTS", f"{path} is outside enum")
    if expected == "object":
        properties = schema.get("properties", {})
        required = schema.get("required", [])
        missing = [name for name in required if name not in value]
        if missing:
            raise ToolProtocolError("INVALID_ARGUMENTS", f"{path} is missing required fields: {', '.join(missing)}")
        if schema.get("additionalProperties") is False:
            extras = sorted(set(value).difference(properties))
            if extras:
                raise ToolProtocolError("INVALID_ARGUMENTS", f"{path} contains unknown fields: {', '.join(extras)}")
        for name, item in value.items():
            child = properties.get(name)
            if isinstance(child, Mapping):
                validate_json_schema(item, child, path=f"{path}.{name}")
    if expected == "array":
        if len(value) < int(schema.get("minItems", 0)):
            raise ToolProtocolError("INVALID_ARGUMENTS", f"{path} contains too few items")
        item_schema = schema.get("items")
        if isinstance(item_schema, Mapping):
            for index, item in enumerate(value):
                validate_json_schema(item, item_schema, path=f"{path}[{index}]")

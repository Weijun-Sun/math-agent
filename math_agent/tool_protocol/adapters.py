"""Adapters from the existing math dispatcher registry to local definitions."""

from __future__ import annotations

from typing import Any

from .models import LocalToolDefinition
from .registry import LocalToolRegistry


def registry_from_math_dispatcher(dispatcher: Any) -> LocalToolRegistry:
    """Expose existing `ToolSpec` entries without duplicating executors."""
    definitions: list[LocalToolDefinition] = []
    for name, spec in dispatcher.registry.items():
        if getattr(spec, "exposure", "reasoning") != "reasoning":
            continue
        input_schema = dispatcher._openai_parameters(spec)
        # `ToolSpec.output_type` is descriptive metadata, not a JSON Schema.
        # Do not manufacture an object schema for scalar tools: an incorrect
        # inferred schema would reject valid dispatcher results.
        output_schema = None
        definitions.append(
            LocalToolDefinition(
                name=str(name),
                title=str(name).replace("_", " ").title(),
                description=str(getattr(spec, "description", "") or ""),
                input_schema=input_schema,
                output_schema=output_schema,
                annotations={
                    "readOnlyHint": True,
                    "localExecutionMode": "model_assisted" if getattr(spec, "reliability", "") == "model_assisted" else "deterministic",
                },
                meta={
                    "domains": list(getattr(spec, "domains", ()) or ()),
                    "operations": list(getattr(spec, "operations", ()) or ()),
                    "timeout_seconds": float(getattr(spec, "timeout_seconds", 0) or 0),
                },
                executor=spec.func,
            )
        )
    return LocalToolRegistry(definitions)

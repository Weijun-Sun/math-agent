"""Single source of truth for local tool definitions."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from .errors import ToolProtocolError
from .models import LocalToolDefinition


class LocalToolRegistry:
    def __init__(self, definitions: Iterable[LocalToolDefinition] = ()) -> None:
        self._definitions: dict[str, LocalToolDefinition] = {}
        for definition in definitions:
            self.register(definition)

    def register(self, definition: LocalToolDefinition) -> None:
        if definition.name in self._definitions:
            raise ValueError(f"duplicate local tool definition: {definition.name}")
        if definition.executor is None:
            raise ValueError(f"local tool definition has no executor: {definition.name}")
        self._definitions[definition.name] = definition

    def get(self, name: str) -> LocalToolDefinition:
        normalized = str(name or "").strip()
        definition = self._definitions.get(normalized)
        if definition is None:
            raise ToolProtocolError("UNKNOWN_TOOL", f"unknown tool: {normalized or '<empty>'}")
        return definition

    def has(self, name: str) -> bool:
        return str(name or "").strip() in self._definitions

    def list_tools(self) -> list[dict[str, Any]]:
        return [self._definitions[name].to_dict() for name in sorted(self._definitions)]

    def names(self) -> tuple[str, ...]:
        return tuple(sorted(self._definitions))

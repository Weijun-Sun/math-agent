from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List

from .tool_dispatcher import MathToolDispatcher


@dataclass
class MathMCPRegistry:
    tools: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    skills: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    @classmethod
    def from_dispatcher(cls, dispatcher: MathToolDispatcher | None = None) -> "MathMCPRegistry":
        dispatcher = dispatcher or MathToolDispatcher()
        tools = {
            name: {
                "name": name,
                "description": spec.description,
                "exposure": spec.exposure,
                "domains": list(spec.domains),
                "subfields": list(spec.subfields),
                "operations": list(spec.operations),
                "input_schema": spec.input_schema or {},
                "output_type": spec.output_type,
            }
            for name, spec in dispatcher.registry.items()
        }
        return cls(tools=tools, skills={})

    def list_tools(self) -> List[str]:
        return sorted(self.tools)

    def get_tool(self, name: str) -> Dict[str, Any] | None:
        return self.tools.get(name)

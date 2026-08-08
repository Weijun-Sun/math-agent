from __future__ import annotations

from typing import Any, Dict, Iterable

from ..tool_executor import MathMCPToolExecutor


class InProcessMathMCPAdapter:
    def __init__(self) -> None:
        self.executor = MathMCPToolExecutor()

    def execute_tool(self, request: Dict[str, Any], *, active_tools: Iterable[str] | None = None) -> Dict[str, Any]:
        return self.executor.execute(request, active_tools=active_tools)

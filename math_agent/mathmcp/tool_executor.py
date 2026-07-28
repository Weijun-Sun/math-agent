from __future__ import annotations

from typing import Any, Dict, Iterable, List

from .tool_dispatcher import MathToolDispatcher
from .action_validator import validate_action


class MathMCPToolExecutor:
    def __init__(self, dispatcher: MathToolDispatcher | None = None) -> None:
        self.dispatcher = dispatcher or MathToolDispatcher()

    def execute(self, request: Dict[str, Any], *, active_tools: Iterable[str] | None = None) -> Dict[str, Any]:
        result = self.dispatcher.execute(request, active_tools=active_tools)
        return result.to_dict()

    def execute_many(self, requests: List[Dict[str, Any]], *, active_tools: Iterable[str] | None = None, max_calls: int = 3) -> List[Dict[str, Any]]:
        return self.dispatcher.execute_many(requests, max_calls=max_calls, active_tools=active_tools)

    def validate_action(self, action: str):
        return validate_action(action)

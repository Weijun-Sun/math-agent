from __future__ import annotations

from typing import Any, Dict

from math_agent.mathmcp.transitions import transition_state


def advance(state: Dict[str, Any], action: str, *, event: Dict[str, Any] | None = None) -> Dict[str, Any]:
    return transition_state(state, action, event=event)


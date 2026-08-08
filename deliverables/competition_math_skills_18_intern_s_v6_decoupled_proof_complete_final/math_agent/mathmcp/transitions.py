from __future__ import annotations

from typing import Any, Dict


def transition_state(state: Dict[str, Any], action: str, *, event: Dict[str, Any] | None = None) -> Dict[str, Any]:
    next_state = dict(state)
    next_state["last_action"] = str(action or "").strip().lower()
    if event is not None:
        next_state.setdefault("trace", []).append(dict(event))
    return next_state

from __future__ import annotations

from typing import Iterable, Set

from .error_codes import build_error


ALLOWED_ACTIONS: Set[str] = {
    "call_tools",
    "submit_answer",
    "request_reroute",
    "stop",
}


def validate_action(action: str, allowed_actions: Iterable[str] | None = None):
    allowed = set(allowed_actions) if allowed_actions is not None else ALLOWED_ACTIONS
    normalized = str(action or "").strip().lower()
    if normalized not in allowed:
        return build_error(
            "INVALID_ACTION",
            f"action '{action}' is not allowed",
            recoverable=True,
            suggested_action="choose an allowed action",
        )
    return None


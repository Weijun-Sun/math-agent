from __future__ import annotations

from typing import Iterable, Set

from .error_codes import build_error
from .protocol import MathMCPActionRequest, PROTOCOL_VERSION


ALLOWED_ACTIONS: Set[str] = {
    "call_tools",
    "submit_step_result",
    "submit_answer",
    "request_reroute",
    "handoff_to_fallback",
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


def validate_action_request(
    request: MathMCPActionRequest,
    *,
    active_tools: Iterable[str] | None = None,
    available_tools: Iterable[str] | None = None,
    remaining_tool_calls: int | None = None,
    allowed_actions: Iterable[str] | None = None,
):
    if request.protocol_version != PROTOCOL_VERSION:
        return build_error(
            "UNSUPPORTED_PROTOCOL_VERSION",
            f"unsupported protocol version '{request.protocol_version}'",
            recoverable=True,
            suggested_action="repair_action_request",
        )
    if request.message_type != "action_request":
        return build_error(
            "INVALID_MESSAGE_TYPE",
            f"expected action_request, got '{request.message_type}'",
            recoverable=True,
            suggested_action="repair_action_request",
        )

    action_error = validate_action(request.action, allowed_actions)
    if action_error is not None:
        return action_error

    if request.action == "call_tools":
        if not request.tool_calls:
            return build_error(
                "INVALID_ARGUMENTS",
                "call_tools requires at least one tool call",
                recoverable=True,
                suggested_action="repair_action_request",
            )
        if remaining_tool_calls is not None and remaining_tool_calls <= 0:
            return build_error(
                "BUDGET_EXHAUSTED",
                "tool-call budget is exhausted",
                recoverable=False,
                suggested_action="submit_answer",
            )
        if remaining_tool_calls is not None and len(request.tool_calls) > remaining_tool_calls:
            return build_error(
                "BUDGET_EXHAUSTED",
                f"requested {len(request.tool_calls)} tools with only {remaining_tool_calls} calls remaining",
                recoverable=True,
                suggested_action="reduce_tool_calls",
            )
        active = {str(name).strip() for name in active_tools or [] if str(name).strip()}
        available = {str(name).strip() for name in available_tools or [] if str(name).strip()}
        for call in request.tool_calls:
            tool_name = str(call.get("tool_name") or "").strip()
            if not tool_name:
                return build_error(
                    "INVALID_ARGUMENTS",
                    "tool_name is required",
                    recoverable=True,
                    suggested_action="repair_action_request",
                )
            if not isinstance(call.get("arguments"), dict):
                return build_error(
                    "INVALID_ARGUMENTS",
                    f"arguments for '{tool_name}' must be an object",
                    recoverable=True,
                    suggested_action="repair_action_request",
                )
            if available_tools is not None and tool_name not in available:
                return build_error(
                    "TOOL_NOT_FOUND",
                    f"tool '{tool_name}' is not registered by the host",
                    recoverable=False,
                    suggested_action="fallback_reason",
                    tool_name=tool_name,
                )
            enforce_active_whitelist = available_tools is not None or bool(active)
            if enforce_active_whitelist and tool_name not in active:
                return build_error(
                    "TOOL_NOT_ACTIVE",
                    f"tool '{tool_name}' is not active for this problem",
                    recoverable=True,
                    suggested_action="request_reroute",
                    tool_name=tool_name,
                )

    if request.action == "submit_answer":
        usable_conclusions = [conclusion for conclusion in request.conclusions if str(conclusion.get("content") or "").strip()]
        if not usable_conclusions:
            return build_error(
                "INVALID_ARGUMENTS",
                "submit_answer requires at least one non-empty conclusion",
                recoverable=True,
                suggested_action="repair_action_request",
            )

    if request.action == "submit_step_result":
        step_result = request.step_result if isinstance(request.step_result, dict) else {}
        step_id = str(step_result.get("step_id") or "").strip()
        result = str(step_result.get("result") or "").strip()
        status = str(step_result.get("status") or "").strip().lower()
        if not step_id or not result or status not in {"success", "blocked"}:
            return build_error(
                "INVALID_ARGUMENTS",
                "submit_step_result requires step_id, result, and status=success|blocked",
                recoverable=True,
                suggested_action="repair_action_request",
            )

    if request.action == "request_reroute" and not request.reroute:
        return build_error(
            "INVALID_ARGUMENTS",
            "request_reroute requires reroute details",
            recoverable=True,
            suggested_action="repair_action_request",
        )
    if request.action == "handoff_to_fallback" and not request.reroute:
        return build_error(
            "INVALID_ARGUMENTS",
            "handoff_to_fallback requires a reason",
            recoverable=True,
            suggested_action="repair_action_request",
        )
    return None


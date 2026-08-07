# OpenAI-Math 动作解析模块：把模型输出解析成受控的 ActionRequest。
from __future__ import annotations

from typing import Any, Dict, Iterable

from math_agent.mathmcp import protocol as mathmcp_protocol
from math_agent.mathmcp.action_validator import validate_action_request
from math_agent.mathmcp.error_codes import build_error


_PROTOCOL_PLACEHOLDER_MARKERS = (
    "protocol repair",
    "no mathematical claim",
    "no new mathematical claim",
    "repair response submitted",
    "awaiting proper task context",
    "awaiting task context",
)


def parse_action_request(
    artifact: Dict[str, Any],
    *,
    session_id: str,
    active_tools: Iterable[str],
    available_tools: Iterable[str] | None = None,
    remaining_tool_calls: int | None,
    allowed_actions: Iterable[str] | None = None,
    current_step_id: str = "",
):
    request = mathmcp_protocol.build_action_request(
        artifact,
        session_id=session_id,
    )
    if not bool(artifact.get("parse_ok", False)):
        return request, build_error(
            "PROTOCOL_PARSE_ERROR",
            "model output could not be parsed as a MathMCP action",
            recoverable=True,
            suggested_action="repair_action_request",
        )
    if not bool(artifact.get("action_explicit", False)):
        return request, build_error(
            "INVALID_ACTION",
            "MathMCP action must be explicitly provided",
            recoverable=True,
            suggested_action="repair_action_request",
        )
    error = validate_action_request(
        request,
        active_tools=active_tools,
        available_tools=available_tools,
        remaining_tool_calls=remaining_tool_calls,
        allowed_actions=allowed_actions,
    )
    if error is None:
        _bind_submit_step_result(request, current_step_id=current_step_id)
        error = _validate_control_semantics(request)
    return request, error


def _validate_control_semantics(request: Any) -> Any:
    """Reject protocol-repair metadata before it can become a math Artifact."""

    if str(getattr(request, "action", "") or "") != "submit_step_result":
        return None
    step_result = getattr(request, "step_result", None)
    if not isinstance(step_result, dict):
        return None
    result = " ".join(str(step_result.get("result") or "").casefold().split())
    if any(marker in result for marker in _PROTOCOL_PLACEHOLDER_MARKERS):
        return build_error(
            "PROTOCOL_PARSE_ERROR",
            "protocol-repair metadata cannot be submitted as a mathematical step result",
            recoverable=True,
            suggested_action="retry_current_step_without_committing_artifact",
        )
    return None


def _bind_submit_step_result(request: Any, *, current_step_id: str) -> None:
    """Bind a local result to the host-owned active Step.

    The model may copy a stale or malformed ID, but it cannot choose which
    planned Step receives a result. Only submit_step_result is exposed while
    one active Step exists, so the Harness owns this routing field.
    """

    if str(getattr(request, "action", "") or "") != "submit_step_result":
        return
    active_step_id = str(current_step_id or "").strip()
    step_result = getattr(request, "step_result", None)
    if not active_step_id or not isinstance(step_result, dict):
        return
    submitted_step_id = str(step_result.get("step_id") or "").strip()
    if submitted_step_id != active_step_id:
        normalized = dict(step_result)
        normalized["_original_step_id"] = submitted_step_id
        normalized["step_id"] = active_step_id
        request.step_result = normalized



# OpenAI-Math 动作解析模块：把模型输出解析成受控的 ActionRequest。
from __future__ import annotations

from typing import Any, Dict, Iterable

from math_agent.mathmcp import protocol as mathmcp_protocol
from math_agent.mathmcp.action_validator import validate_action_request
from math_agent.mathmcp.error_codes import build_error


def parse_action_request(
    artifact: Dict[str, Any],
    *,
    session_id: str,
    active_tools: Iterable[str],
    available_tools: Iterable[str] | None = None,
    remaining_tool_calls: int | None,
    allowed_actions: Iterable[str] | None = None,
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
    return request, error



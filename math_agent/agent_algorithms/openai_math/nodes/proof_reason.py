# OpenAI-Math 证明推理节点：每轮生成一个工具动作或一份结构化完整证明。
from __future__ import annotations

import json
from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.proof import proof_parts_from_conclusions
from math_agent.agent_algorithms.openai_math.reasoning import action_parser, conversation, progress_context
from math_agent.mathmcp import protocol as mathmcp_protocol
from math_agent.schemas.model_response_adapter import ModelResponse

from .reason import model_response_trace
from .route import select_active_tools
from ..state import (
    NodeResult,
    merge_solve_state,
    parsed_problem_from_graph_state,
    refresh_remaining_budget,
    route_from_graph_state,
    safe_int,
    state_value,
)


def proof_reason_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Run one proof-search turn and commit its MathMCP action."""

    parsed = parsed_problem_from_graph_state(state)
    route = route_from_graph_state(state)
    round_id = safe_int(state_value(state, "round_id", 0), 0)
    active_tools = list(state_value(state, "active_tools", []) or []) or select_active_tools(agent, route, parsed)
    history = list(state_value(state, "conversation_messages", []) or [])
    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="proof_reasoning",
        active_tools=active_tools,
        loaded_tools=active_tools,
    )
    solve_state["used_reasoning_rounds"] = safe_int(solve_state.get("used_reasoning_rounds"), 0) + 1
    solve_state = refresh_remaining_budget(solve_state)
    prompt = _build_prompt(state, solve_state, parsed, route)

    response: ModelResponse | None = None
    request_error = ""
    try:
        kwargs: Dict[str, Any] = {
            "temperature": min(0.3, float(agent.config.policy_temperature)),
            "max_tokens": max(6144, int(agent.config.policy_max_tokens)),
            "thinking_mode": True,
        }
        if agent.config.enable_dynamic_tools and active_tools:
            kwargs.update(
                {
                    "tools": agent.tool_dispatcher.openai_tools_for_names(active_tools),
                    "tool_choice": "auto",
                }
            )
        response = agent.openai_proof_reason_llm(prompt, conversation_messages=history, **kwargs)
        artifact = _response_artifact(response)
    except Exception as exc:
        request_error = f"{type(exc).__name__}: {exc}"
        artifact = _empty_artifact("model_request_failed")

    remaining_tool_calls = safe_int(solve_state.get("remaining_budget", {}).get("tool_calls"), 0)
    action_request, action_error = action_parser.parse_action_request(
        artifact,
        session_id=str(solve_state.get("session_id") or state.get("session_id") or ""),
        active_tools=active_tools,
        available_tools=agent.tool_dispatcher.available_tool_names(),
        remaining_tool_calls=remaining_tool_calls,
    )
    action_data = action_request.to_dict()
    protocol_error = action_error.to_dict() if action_error is not None else {}
    error_code = str(protocol_error.get("error_code") or "")
    rejected_tool = str((protocol_error.get("details") or {}).get("tool_name") or "")
    reroute_request = action_request.reroute or {}
    if error_code == "TOOL_NOT_ACTIVE" and rejected_tool:
        policy_action = "request_reroute"
        reroute_request = {
            "reason": f"activate registered tool '{rejected_tool}'",
            "capability": rejected_tool,
            "tool_name": rejected_tool,
        }
    else:
        policy_action = action_request.action if not protocol_error else "stop"

    pending_requests = [
        {
            "id": call.get("request_id"),
            "tool_name": call.get("tool_name"),
            "arguments": call.get("arguments"),
        }
        for call in action_request.tool_calls
    ] if not protocol_error else []
    proof_parts = proof_parts_from_conclusions(action_request.conclusions)
    proof_candidate = {
        "round": round_id,
        "source": "proof_reason",
        "parts": [part.to_dict() for part in proof_parts],
        "part_count": len(proof_parts),
        "raw_response": artifact.get("raw_response", ""),
    } if proof_parts else {}

    conversation_messages = history
    if response is not None:
        conversation_messages = conversation.append_turn(
            history,
            user_content=prompt,
            response=response,
            max_messages=int(agent.config.max_conversation_messages),
            max_chars=int(agent.config.max_conversation_chars),
        )
        if protocol_error and response.tool_calls:
            conversation_messages = conversation.append_tool_results(
                conversation_messages,
                [
                    {
                        "request_id": call.call_id,
                        "tool_name": call.name,
                        "status": "failed",
                        "error": error_code or "action_rejected",
                        "message": str(protocol_error.get("message") or "tool call rejected by host"),
                    }
                    for call in response.tool_calls
                ],
                max_messages=int(agent.config.max_conversation_messages),
                max_chars=int(agent.config.max_conversation_chars),
            )

    solve_state = merge_solve_state(
        solve_state,
        policy_action=policy_action,
        action_request=action_data,
        action_request_error=protocol_error,
        policy_reroute_request=reroute_request,
        pending_tool_requests=pending_requests,
        proof_candidate=proof_candidate,
        proof_submissions=proof_candidate.get("parts", []),
        conversation_messages=conversation_messages,
        errors=[protocol_error] if protocol_error else [],
        model_request_error=request_error,
    )
    return {
        "solve_state": solve_state,
        "trace": [
            {
                "step": f"proof_reason_{round_id}",
                "event_type": "action_rejected" if protocol_error else "proof_action_proposed",
                "content": {
                    "round": round_id,
                    "action": action_data.get("action", ""),
                    "proof_part_count": len(proof_parts),
                    "tool_call_count": len(action_data.get("tool_calls", []) or []),
                    "error_code": error_code,
                    "model": model_response_trace(response),
                },
            }
        ],
    }


def after_proof_reason(agent: Any, state: Dict[str, Any]) -> str:
    del agent
    remaining = dict(state_value(state, "remaining_budget", {}) or {})
    remaining_tools = safe_int(remaining.get("tool_calls"), 0)
    remaining_rounds = safe_int(remaining.get("reasoning_rounds"), 0)
    remaining_reroutes = safe_int(remaining.get("reroutes"), 0)
    action_error = state_value(state, "action_request_error", {}) or {}
    if isinstance(action_error, dict) and action_error:
        if action_error.get("error_code") == "TOOL_NOT_ACTIVE" and remaining_reroutes > 0:
            return "reroute"
        if action_error.get("error_code") == "TOOL_NOT_FOUND":
            return "proof_fallback"
        return "proof_recover" if remaining_rounds > 0 else "proof_fallback"

    action = str(state_value(state, "policy_action", "") or "").strip().lower()
    if action == "call_tools":
        pending = list(state_value(state, "pending_tool_requests", []) or [])
        if pending and remaining_tools > 0 and remaining_rounds > 0:
            return "execute"
        return "proof_fallback"
    if action == "submit_answer":
        return "proof_precheck"
    if action == "request_reroute":
        return "reroute" if remaining_reroutes > 0 else "proof_fallback"
    return "proof_recover" if remaining_rounds > 0 else "proof_fallback"


def _build_prompt(state: Dict[str, Any], solve_state: Dict[str, Any], parsed: Any, route: Any) -> str:
    context = progress_context.build({**state, "solve_state": solve_state}).to_dict()
    payload = {
        "problem": state.get("raw_problem", ""),
        "parts": [
            {"part_id": part.id, "target": part.target, "answer_type": part.answer_type}
            for part in parsed.parts
        ],
        "route": {
            "subject": route.subject,
            "subfield": route.subfield,
            "methods": route.method_candidates,
        },
        "progress": context,
        "latest_proof_feedback": state_value(state, "proof_repair_hint", ""),
    }
    return (
        "根据当前证明状态完成一个下一步动作。保留已经验证的工具结果和有效推导；"
        "需要计算时调用工具，证明完整时提交 statement 与 proof。\n"
        f"{json.dumps(payload, ensure_ascii=False, default=str)}"
    )


def _response_artifact(response: ModelResponse) -> Dict[str, Any]:
    if response.tool_calls:
        return {
            "action": "call_tools",
            "action_explicit": True,
            "tool_calls": [
                {
                    "request_id": call.call_id or f"tool_{index}",
                    "tool_name": call.name,
                    "arguments": call.arguments,
                }
                for index, call in enumerate(response.tool_calls, start=1)
            ],
            "conclusions": [],
            "reroute": None,
            "parse_ok": not response.has_argument_errors,
            "raw_response": response.content or "",
        }
    raw = response.content or ""
    data = mathmcp_protocol.extract_json_object(raw)
    if not isinstance(data, dict):
        return _empty_artifact("no_valid_proof_action_json", raw)
    return {
        **data,
        "action_explicit": bool(str(data.get("action") or "").strip()),
        "parse_ok": True,
        "raw_response": raw,
    }


def _empty_artifact(error: str, raw: str = "") -> Dict[str, Any]:
    return {
        "action": "stop",
        "action_explicit": False,
        "tool_calls": [],
        "conclusions": [],
        "reroute": None,
        "parse_ok": False,
        "parse_error": error,
        "raw_response": raw,
    }


__all__ = ["after_proof_reason", "proof_reason_node"]

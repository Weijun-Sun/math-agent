# OpenAI-Math 证明推理节点：每轮生成一个工具动作或一份结构化完整证明。
from __future__ import annotations

import json
from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.proof import proof_parts_from_conclusions
from math_agent.agent_algorithms.openai_math.reasoning import action_parser, control_tools, conversation, progress_context
from math_agent.mathmcp import protocol as mathmcp_protocol
from math_agent.schemas.model_response_adapter import ModelResponse

from .reason import complete_prefilled_json, model_response_trace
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
        assistant_prefix = ""
        kwargs: Dict[str, Any] = {
            "temperature": min(0.3, float(agent.config.policy_temperature)),
            "max_tokens": int(agent.config.policy_max_tokens),
        }
        remaining_before_request = safe_int(solve_state.get("remaining_budget", {}).get("tool_calls"), 0)
        math_tools: list[Dict[str, Any]] = []
        if agent.config.enable_dynamic_tools and active_tools and remaining_before_request > 0:
            math_tools = agent.tool_dispatcher.openai_tools_for_names(active_tools)
        tools = [*math_tools, *control_tools.control_tool_schemas()]
        if tools:
            kwargs["tools"] = tools
        if not tools:
            assistant_prefix = "{\n"
            kwargs["assistant_prefix"] = assistant_prefix
        response = agent.openai_proof_reason_llm(prompt, conversation_messages=history, **kwargs)
        if assistant_prefix and not response.tool_calls:
            response.content = complete_prefilled_json(response.content)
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
        elif response.tool_calls and policy_action in control_tools.CONTROL_TOOL_NAMES:
            conversation_messages = conversation.append_tool_results(
                conversation_messages,
                [
                    {
                        "request_id": call.call_id,
                        "tool_name": call.name,
                        "status": "success",
                        "result": {"accepted": True, "action": policy_action},
                    }
                    for call in response.tool_calls
                    if control_tools.is_control_tool(call.name)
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
        current_strategy=_current_strategy(route, action_data, protocol_error),
        active_hypothesis=_active_hypothesis(parsed, route, action_data),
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
        if action_error.get("error_code") == "BUDGET_EXHAUSTED":
            return "proof_fallback"
        return "proof_recover"

    action = str(state_value(state, "policy_action", "") or "").strip().lower()
    if action == "call_tools":
        pending = list(state_value(state, "pending_tool_requests", []) or [])
        if pending and remaining_tools > 0 and remaining_rounds > 0:
            return "execute"
        return "proof_recover"
    if action == "submit_answer":
        return "proof_precheck" if agent.config.enable_verifier else "proof_finalize"
    if action == "request_reroute":
        request = state_value(state, "policy_reroute_request", {}) or {}
        if isinstance(request, dict) and not _reroute_has_global_tool(agent, request):
            return "proof_fallback"
        return "reroute" if remaining_reroutes > 0 else "proof_recover"
    if action == "handoff_to_fallback":
        return "proof_fallback"
    return "proof_recover"


def _reroute_has_global_tool(agent: Any, request: Dict[str, Any]) -> bool:
    tool_name = str(request.get("tool_name") or request.get("tool") or "").strip()
    if tool_name:
        return bool(agent.tool_dispatcher.has_available_tool(tool_name))
    capability = str(request.get("capability") or "").strip()
    if not capability:
        return False
    return bool(agent.tool_dispatcher.matching_tool_names([capability], limit=1))


def _build_prompt(state: Dict[str, Any], solve_state: Dict[str, Any], parsed: Any, route: Any) -> str:
    context = progress_context.build({**state, "solve_state": solve_state}).to_dict()
    payload = {
        "problem": state.get("problem", ""),
        "target": parsed.target,
        "answer_type": parsed.answer_type,
        "route": {
            "subject": route.subject,
            "subfield": route.subfield,
            "methods": route.methods,
        },
        "progress": context,
        "latest_proof_feedback": state_value(state, "proof_repair_hint", ""),
    }
    return (
        "根据当前证明状态完成一个下一步动作。保留已经验证的工具结果和有效推导；"
        "证明中的可执行计算必须优先调用本轮匹配工具；没有匹配工具时请求重路由，证明完整时提交 statement 与 proof。\n"
        f"{json.dumps(payload, ensure_ascii=False, default=str)}"
    )


def _current_strategy(route: Any, action_data: Dict[str, Any], protocol_error: Dict[str, Any]) -> str:
    if protocol_error:
        error_code = str(protocol_error.get("error_code") or "").strip()
        if error_code:
            return f"recover_from_{error_code.lower()}"
    action = str(action_data.get("action") or "").strip().lower()
    parts = [str(route.subject or "").strip(), str(route.subfield or "").strip(), action]
    return ":".join(part for part in parts if part) or "proof_reasoning"


def _active_hypothesis(parsed: Any, route: Any, action_data: Dict[str, Any]) -> str:
    conclusions = list(action_data.get("conclusions", []) or [])
    if conclusions:
        first = conclusions[0]
        if isinstance(first, dict):
            text = str(first.get("statement") or first.get("proof") or first.get("content") or "").strip()
            if text:
                return text[:240]
    target = str(getattr(parsed, "target", "") or "").strip()
    if target:
        return target[:240]
    return f"{route.subject}:{route.subfield}"


def _response_artifact(response: ModelResponse) -> Dict[str, Any]:
    if response.tool_calls:
        native_control_calls = [
            call for call in response.tool_calls if control_tools.is_control_tool(call.name)
        ]
        if native_control_calls:
            if len(response.tool_calls) != 1:
                return _empty_artifact("control_tool_must_be_called_alone", response.content or "")
            call = native_control_calls[0]
            if call.argument_parse_error is not None:
                return _empty_artifact("invalid_control_tool_arguments", response.content or "")
            try:
                data = control_tools.control_action_from_call(call.name, call.parsed_arguments)
            except ValueError as exc:
                return _empty_artifact(str(exc), response.content or "")
            return {
                **data,
                "action_explicit": True,
                "parse_ok": True,
                "raw_response": response.content or "",
                "control_tool_name": call.name,
                "control_tool_call_id": call.call_id,
            }
        return {
            "action": "call_tools",
            "action_explicit": True,
            "tool_calls": [
                {
                    "request_id": call.call_id or f"tool_{index}",
                    "tool_name": call.name,
                    "arguments": call.parsed_arguments,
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

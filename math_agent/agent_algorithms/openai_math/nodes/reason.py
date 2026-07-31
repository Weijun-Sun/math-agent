# OpenAI-Math 推理节点：每次调用一次模型并生成一个受控 MathMCP 动作。
from __future__ import annotations

import json
from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.answering import compiler as answer_compiler
from math_agent.agent_algorithms.openai_math.reasoning import action_parser, control_tools, conversation, progress_context
from math_agent.mathmcp import protocol as mathmcp_protocol
from math_agent.schemas.model_response_adapter import ModelResponse

from .route import select_active_tools
from ..state import (
    NodeResult,
    merge_solve_state,
    parsed_problem_from_graph_state,
    refresh_remaining_budget,
    route_from_graph_state,
    rule_context_from_graph_state,
    safe_int,
    state_value,
)


def reason_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Run exactly one model turn and commit its proposed action."""

    parsed = parsed_problem_from_graph_state(state)
    route = route_from_graph_state(state)
    rule_context = rule_context_from_graph_state(state)
    round_id = safe_int(state_value(state, "round_id", 0), 0)
    active_tools = list(state_value(state, "active_tools", []) or []) or select_active_tools(agent, route, parsed)
    conversation_in = list(state_value(state, "conversation_messages", []) or [])
    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="reasoning",
        active_tools=active_tools,
        loaded_tools=active_tools,
    )
    solve_state["used_reasoning_rounds"] = safe_int(solve_state.get("used_reasoning_rounds"), 0) + 1
    solve_state = refresh_remaining_budget(solve_state)

    reasoning_context = progress_context.build({**state, "solve_state": solve_state})
    prompt = _build_reason_prompt(
        problem=state["problem"],
        parsed=parsed,
        route=route,
        rule_context=rule_context,
        reasoning_context=reasoning_context,
        is_first_round=not conversation_in,
    )
    response: ModelResponse | None = None
    request_error = ""
    try:
        assistant_prefix = ""
        request_kwargs: Dict[str, Any] = {
            "temperature": agent.config.policy_temperature,
            "max_tokens": _max_tokens_for_route(agent, route),
        }
        remaining_before_request = safe_int(solve_state.get("remaining_budget", {}).get("tool_calls"), 0)
        math_tools: list[Dict[str, Any]] = []
        if agent.config.enable_dynamic_tools and remaining_before_request > 0:
            math_tools = agent.tool_dispatcher.openai_tools_for_names(active_tools)
        tools = [*math_tools, *control_tools.control_tool_schemas()]
        if tools:
            request_kwargs["tools"] = tools
        if not tools:
            assistant_prefix = "{\n"
            request_kwargs["assistant_prefix"] = assistant_prefix
        response = agent.openai_reason_llm(prompt, conversation_messages=conversation_in, **request_kwargs)
        if assistant_prefix and not response.tool_calls:
            response.content = complete_prefilled_json(response.content)
        artifact = _parse_model_action(response, route)
    except Exception as exc:  # A model transport failure is recoverable by the controller.
        request_error = f"{type(exc).__name__}: {exc}"
        artifact = _empty_artifact(route, parse_error="model_request_failed", raw_response="")

    artifact["active_tools"] = active_tools
    artifact["tool_feedback"] = list(state_value(state, "tool_feedback", []) or [])
    artifact["request_error"] = request_error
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
    artifact["action_request"] = action_data
    if protocol_error:
        artifact["protocol_error"] = protocol_error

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
    compiler_artifact, _ = answer_compiler.compile_answer(artifact, route, parsed)
    candidate = _candidate_from_artifact(
        artifact,
        compiler_artifact,
        round_id=round_id,
        route_subject=route.subject,
        route_subfield=route.subfield,
    )
    candidates = [candidate] if artifact.get("conclusions") else []

    conversation_out = conversation_in
    if response is not None:
        conversation_out = conversation.append_turn(
            conversation_in,
            user_content=prompt,
            response=response,
            max_messages=int(agent.config.max_conversation_messages),
            max_chars=int(agent.config.max_conversation_chars),
        )
        if protocol_error and response.tool_calls:
            conversation_out = conversation.append_tool_results(
                conversation_out,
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
            conversation_out = conversation.append_tool_results(
                conversation_out,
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
        pending_tool_requests=pending_requests,
        action_request=action_data,
        action_request_error=protocol_error,
        policy_artifact=artifact,
        policy_plan=[],
        policy_current_step=0,
        policy_decision_summary="",
        policy_candidate_answer=compiler_artifact.get("answer", ""),
        policy_reroute_request=reroute_request,
        current_strategy=_current_strategy(route, action_data, protocol_error),
        active_hypothesis=_active_hypothesis(parsed, route, action_data),
        compiled_candidates=candidates,
        policy_candidates=candidates,
        attempts=candidates,
        errors=[protocol_error] if protocol_error else [],
        conversation_messages=conversation_out,
    )
    event_type = "action_rejected" if protocol_error else "action_proposed"
    return {
        "solve_state": solve_state,
        "trace": [
            {
                "step": f"reason_{round_id}",
                "event_type": event_type,
                "content": {
                    "round": round_id,
                    "action": action_data.get("action", ""),
                    "tool_call_count": len(action_data.get("tool_calls", []) or []),
                    "conclusion_count": len(action_data.get("conclusions", []) or []),
                    "error_code": protocol_error.get("error_code", ""),
                    "model": model_response_trace(response),
                    "context": progress_context.diagnostics(reasoning_context),
                },
            }
        ],
    }


def after_reason(agent: Any, state: Dict[str, Any]) -> str:
    """Choose the next graph edge using state only; never perform business work."""

    action_error = state_value(state, "action_request_error", {})
    candidates = list(state_value(state, "compiled_candidates", []) or [])
    remaining = dict(state_value(state, "remaining_budget", {}) or {})
    remaining_tools = safe_int(remaining.get("tool_calls"), 0)
    remaining_rounds = safe_int(remaining.get("reasoning_rounds"), 0)
    remaining_reroutes = safe_int(remaining.get("reroutes"), 0)
    if action_error:
        error_code = str(action_error.get("error_code") or "")
        if error_code == "TOOL_NOT_ACTIVE" and remaining_reroutes > 0:
            return "reroute"
        if error_code == "TOOL_NOT_FOUND":
            return "fallback_reason"
        if error_code == "BUDGET_EXHAUSTED":
            return "fallback_reason"
        return "recover"

    action = str(state_value(state, "policy_action", "") or "").strip().lower()
    if action == "call_tools":
        pending = state_value(state, "pending_tool_requests", [])
        if remaining_tools <= 0 or remaining_rounds <= 0:
            return "recover"
        return "execute" if isinstance(pending, list) and pending else "recover"
    if action == "submit_answer":
        return "format_answer"
    if action == "request_reroute":
        request = state_value(state, "policy_reroute_request", {}) or {}
        if isinstance(request, dict) and not _reroute_has_global_tool(agent, request):
            return "fallback_reason"
        return "reroute" if remaining_reroutes > 0 else "recover"
    if action == "handoff_to_fallback":
        return "fallback_reason"
    if candidates:
        return "format_answer"
    return "recover"


def _reroute_has_global_tool(agent: Any, request: Dict[str, Any]) -> bool:
    tool_name = str(request.get("tool_name") or request.get("tool") or "").strip()
    if tool_name:
        return bool(agent.tool_dispatcher.has_available_tool(tool_name))
    capability = str(request.get("capability") or "").strip()
    if not capability:
        return False
    return bool(agent.tool_dispatcher.matching_tool_names([capability], limit=1))


def _build_reason_prompt(
    *,
    problem: str,
    parsed: Any,
    route: Any,
    rule_context: Any,
    reasoning_context: Any,
    is_first_round: bool,
) -> str:
    if is_first_round:
        payload = {
            "problem": problem,
            "parsed": {
                "problem_type": parsed.problem_type,
                "subfield_candidates": parsed.subfield_candidates,
                "variables": parsed.variables,
                "conditions": parsed.conditions,
                "target": parsed.target,
                "domain": parsed.domain,
                "answer_type": parsed.answer_type,
            },
            "route": {
                "subject": route.subject,
                "subfield": route.subfield,
                "methods": route.methods,
                "fallback_methods": route.fallback_methods,
                "rules": route.rules,
            },
            "rule_context": {
                "applicable_rules": [
                    {
                        key: rule[key]
                        for key in ("name", "form", "conditions")
                        if key in rule
                    }
                    for rule in rule_context.applicable_rules
                    if isinstance(rule, dict)
                ],
                "forbidden_steps": rule_context.forbidden_steps,
            },
            "budget": reasoning_context.remaining_budget,
        }
    else:
        context_data = reasoning_context.to_dict()
        payload = {
            "problem": reasoning_context.problem,
            "parsed": {
                "problem_type": parsed.problem_type,
                "target": parsed.target,
                "answer_type": parsed.answer_type,
            },
        }
        if reasoning_context.recent_tool_results:
            payload["recent_tool_results"] = context_data["recent_tool_results"]
        payload["route"] = {
            "subject": route.subject,
            "subfield": route.subfield,
            "methods": route.methods,
        }
        payload["rule_context"] = {
            "applicable_rules": [
                {
                    key: rule[key]
                    for key in ("name", "form", "conditions")
                    if key in rule
                }
                for rule in rule_context.applicable_rules
                if isinstance(rule, dict)
            ],
            "forbidden_steps": rule_context.forbidden_steps,
        }
        payload["remaining_budget"] = reasoning_context.remaining_budget
    return (
        "根据下面的当前求解状态只选择并完成一个下一步动作。计算任务必须优先使用本轮匹配工具；"
        "本轮没有匹配工具时请求重路由，纯概念推理或已有充分工具结果时才直接提交答案。\n"
        f"{json.dumps(payload, ensure_ascii=False, default=str)}"
    )


def _parse_model_action(response: ModelResponse, route: Any) -> Dict[str, Any]:
    if response.tool_calls:
        native_control_calls = [
            call for call in response.tool_calls if control_tools.is_control_tool(call.name)
        ]
        if native_control_calls:
            if len(response.tool_calls) != 1:
                artifact = _empty_artifact(
                    route,
                    parse_error="control_tool_must_be_called_alone",
                    raw_response=response.content or "",
                )
                artifact["model_response"] = response.to_dict()
                return artifact
            call = native_control_calls[0]
            if call.argument_parse_error is not None:
                artifact = _empty_artifact(
                    route,
                    parse_error="invalid_control_tool_arguments",
                    raw_response=response.content or "",
                )
                artifact["model_response"] = response.to_dict()
                return artifact
            try:
                data = control_tools.control_action_from_call(call.name, call.parsed_arguments)
            except ValueError as exc:
                artifact = _empty_artifact(
                    route,
                    parse_error=str(exc),
                    raw_response=response.content or "",
                )
                artifact["model_response"] = response.to_dict()
                return artifact
            artifact = _artifact_from_data(data, route, raw_response=response.content or "")
            artifact["control_tool_name"] = call.name
            artifact["control_tool_call_id"] = call.call_id
            artifact["model_response"] = response.to_dict()
            return artifact

        calls = [
            {
                "request_id": call.call_id or f"tool_{index}",
                "tool_name": call.name,
                "arguments": call.parsed_arguments,
            }
            for index, call in enumerate(response.tool_calls, start=1)
        ]
        data: Dict[str, Any] = {"action": "call_tools", "tool_calls": calls, "conclusions": [], "reroute": None}
        artifact = _artifact_from_data(data, route, raw_response=response.content or "")
        if response.has_argument_errors:
            artifact.update({"parse_ok": False, "parse_error": "invalid_tool_arguments"})
        artifact["model_response"] = response.to_dict()
        return artifact

    raw = response.content or ""
    data = mathmcp_protocol.extract_json_object(raw)
    if not isinstance(data, dict):
        return _empty_artifact(route, parse_error="no_valid_action_json", raw_response=raw)
    artifact = _artifact_from_data(data, route, raw_response=raw)
    artifact["model_response"] = response.to_dict()
    return artifact


def complete_prefilled_json(content: Any) -> str:
    text = str(content or "").lstrip()
    return text if text.startswith("{") else f"{{\n{text}"


def _artifact_from_data(data: Dict[str, Any], route: Any, *, raw_response: str) -> Dict[str, Any]:
    request = mathmcp_protocol.build_action_request(data)
    conclusions = [
        {
            "conclusion_id": conclusion.get("conclusion_id", ""),
            "part_id": conclusion.get("part_id", 1),
            "role": conclusion.get("role", "") or "logical",
            "conclusion_type": _host_conclusion_type(conclusion, route),
            "conclusion": conclusion.get("content", ""),
            "content": conclusion.get("content", ""),
            "tool_ids": list(conclusion.get("tool_ids", []) or []),
            "depends_on": list(conclusion.get("depends_on", []) or []),
            "status": "proposed",
        }
        for conclusion in request.conclusions
    ]
    tool_requests = [
        {
            "id": call.get("request_id", ""),
            "request_id": call.get("request_id", ""),
            "tool_name": call.get("tool_name", ""),
            "arguments": call.get("arguments", {}),
        }
        for call in request.tool_calls
    ]
    return {
        "protocol_version": mathmcp_protocol.PROTOCOL_VERSION,
        "message_type": "action_request",
        "action": request.action,
        "action_explicit": bool(str(data.get("action") or "").strip()),
        "conclusions": conclusions,
        "tool_requests": tool_requests,
        "reroute_request": request.reroute,
        "parse_ok": True,
        "parse_error": "",
        "status": "complete" if request.action == "submit_answer" else "partial",
        "method": (
            "tool_call"
            if request.action == "call_tools"
            else "fallback_handoff"
            if request.action == "handoff_to_fallback"
            else "model_reasoning"
        ),
        "route_subject": route.subject,
        "route_subfield": route.subfield,
        "part_count": 1,
        "is_multi_part": False,
        "raw_response": raw_response,
        "normalized_response": json.dumps(data, ensure_ascii=False, default=str),
    }


def _empty_artifact(route: Any, *, parse_error: str, raw_response: str) -> Dict[str, Any]:
    return {
        "action": "stop",
        "action_explicit": False,
        "conclusions": [],
        "tool_requests": [],
        "reroute_request": None,
        "parse_ok": False,
        "parse_error": parse_error,
        "status": "partial",
        "method": "unknown",
        "route_subject": route.subject,
        "route_subfield": route.subfield,
        "part_count": 1,
        "is_multi_part": False,
        "raw_response": raw_response,
        "normalized_response": "",
    }


def _candidate_from_artifact(
    artifact: Dict[str, Any],
    compiled: Dict[str, Any],
    *,
    round_id: int,
    route_subject: str,
    route_subfield: str,
) -> Dict[str, Any]:
    answer = str(compiled.get("answer") or "")
    valid = bool(compiled.get("answer_valid", False))
    return {
        "round": round_id,
        "candidate_id": 0,
        "source": "reason",
        "raw_response": artifact.get("raw_response", ""),
        "policy_artifact": artifact,
        "compiled_artifact": compiled,
        "tool_feedback": artifact.get("tool_feedback", []),
        "content": answer,
        "answer": answer,
        "answer_valid": valid,
        "precheck_valid": valid,
        "failure_type": "" if valid else "invalid_final_answer",
        "route_subject": route_subject,
        "route_subfield": route_subfield,
    }


def _current_strategy(route: Any, action_data: Dict[str, Any], protocol_error: Dict[str, Any]) -> str:
    if protocol_error:
        error_code = str(protocol_error.get("error_code") or "").strip()
        if error_code:
            return f"recover_from_{error_code.lower()}"
    action = str(action_data.get("action") or "").strip().lower()
    parts = [str(route.subject or "").strip(), str(route.subfield or "").strip(), action]
    return ":".join(part for part in parts if part) or "general_reasoning"


def _active_hypothesis(parsed: Any, route: Any, action_data: Dict[str, Any]) -> str:
    conclusions = list(action_data.get("conclusions", []) or [])
    if conclusions:
        first = conclusions[0]
        if isinstance(first, dict):
            text = str(first.get("content") or first.get("proof") or "").strip()
            if text:
                return text[:240]
    target = str(getattr(parsed, "target", "") or "").strip()
    if target:
        return target[:240]
    return f"{route.subject}:{route.subfield}"


def _host_conclusion_type(conclusion: Dict[str, Any], route: Any) -> str:
    declared = mathmcp_protocol.normalize_conclusion_type(conclusion.get("conclusion_type")) or "logical"
    route_hint = mathmcp_protocol.route_conclusion_type_hint(route.subfield)
    if declared == "logical" and route_hint in mathmcp_protocol.CONCLUSION_TYPES_REQUIRING_EVIDENCE:
        return route_hint
    return declared


def _tool_hints(route: Any, parsed: Any) -> list[str]:
    values = [
        *route.tools,
        *route.rules,
        *route.methods,
        parsed.problem_type,
    ]
    return [str(value) for value in values if str(value).strip()]


def _max_tokens_for_route(agent: Any, route: Any) -> int:
    return int(agent.config.policy_max_tokens)


def model_response_trace(response: ModelResponse | None) -> Dict[str, Any]:
    if response is None:
        return {}
    return {
        "finish_reason": response.finish_reason or "",
        "content_length": len(response.content or ""),
        "tool_call_count": len(response.tool_calls),
        "argument_error_count": sum(
            1 for call in response.tool_calls if call.argument_parse_error is not None
        ),
        "usage": response.usage.to_dict(),
    }


__all__ = ["after_reason", "model_response_trace", "reason_node"]

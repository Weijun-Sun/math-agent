# OpenAI-Math 推理节点：每次调用一次模型并生成一个受控 MathMCP 动作。
from __future__ import annotations

import json
from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.answering import compiler as answer_compiler
from math_agent.agent_algorithms.openai_math.reasoning import action_parser, conversation, progress_context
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
        capabilities=route.capabilities,
        required_evidence=route.required_evidence,
    )
    solve_state["used_reasoning_rounds"] = safe_int(solve_state.get("used_reasoning_rounds"), 0) + 1
    solve_state = refresh_remaining_budget(solve_state)

    reasoning_context = progress_context.build({**state, "solve_state": solve_state})
    prompt = _build_reason_prompt(
        problem=state["raw_problem"],
        parsed=parsed,
        route=route,
        rule_context=rule_context,
        reasoning_context=reasoning_context,
    )
    response: ModelResponse | None = None
    request_error = ""
    try:
        request_kwargs: Dict[str, Any] = {
            "temperature": agent.config.policy_temperature,
            "max_tokens": _max_tokens_for_route(agent, route),
            "thinking_mode": True,
        }
        if agent.config.enable_dynamic_tools:
            tools = agent.tool_dispatcher.openai_tools_for_names(active_tools)
            if tools:
                request_kwargs.update({"tools": tools, "tool_choice": "auto"})
        response = agent.openai_reason_llm(prompt, conversation_messages=conversation_in, **request_kwargs)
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
    evidence = _check_conclusion_evidence(action_request.conclusions, solve_state)
    evidence_blocked = policy_action == "submit_answer" and not evidence["valid"]
    if evidence_blocked:
        protocol_error = {
            "message_type": "protocol_error",
            "error_code": "MISSING_REQUIRED_EVIDENCE",
            "message": evidence["message"],
            "recoverable": True,
            "suggested_action": "call_tool",
            "details": {"invalid_conclusions": evidence["invalid_conclusions"]},
        }
        artifact["protocol_error"] = protocol_error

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
    method_history = progress_context.record_method(
        list(solve_state.get("method_history", []) or []),
        artifact,
        round_id=round_id,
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
        evidence_blocked=evidence_blocked,
        compiled_candidates=candidates,
        policy_candidates=candidates,
        attempts=candidates,
        errors=[protocol_error] if protocol_error else [],
        conversation_messages=conversation_out,
        method_history=method_history,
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

    del agent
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
        return "fallback_reason"

    action = str(state_value(state, "policy_action", "") or "").strip().lower()
    if action == "call_tools":
        pending = state_value(state, "pending_tool_requests", [])
        if remaining_tools <= 0 or remaining_rounds <= 0:
            return "fallback_reason"
        return "execute" if isinstance(pending, list) and pending else "fallback_reason"
    if action == "submit_answer":
        return "format_answer"
    if action == "request_reroute":
        return "reroute" if remaining_reroutes > 0 else "fallback_reason"
    if candidates:
        return "format_answer"
    return "fallback_reason"


def _build_reason_prompt(
    *,
    problem: str,
    parsed: Any,
    route: Any,
    rule_context: Any,
    reasoning_context: Any,
) -> str:
    payload = reasoning_context.to_dict()
    payload["problem_parts"] = [
        {"id": part.id, "target": part.target, "answer_type": part.answer_type}
        for part in parsed.parts
    ]
    payload["route"] = {
        "subject": route.subject,
        "subfield": route.subfield,
        "methods": route.method_candidates,
        "active_evidence_types": route.required_evidence,
    }
    payload["rules"] = {
        "applicable": [rule.get("name", "") for rule in rule_context.applicable_rules],
        "forbidden": rule_context.forbidden_steps,
    }
    return (
        "根据下面的当前求解状态只选择并完成一个下一步动作。需要精确计算就调用工具；"
        "没有适用工具时继续数学推理并提交 logical conclusion。\n"
        f"{json.dumps(payload, ensure_ascii=False, default=str)}"
    )


def _parse_model_action(response: ModelResponse, route: Any) -> Dict[str, Any]:
    if response.tool_calls:
        calls = [
            {
                "request_id": call.call_id or f"tool_{index}",
                "tool_name": call.name,
                "arguments": call.arguments,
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
            "evidence_ids": list(conclusion.get("evidence_ids", []) or []),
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
        "method": "tool_call" if request.action == "call_tools" else "model_reasoning",
        "route_subject": route.subject,
        "route_subfield": route.subfield,
        "part_count": route.part_count,
        "is_multi_part": route.is_multi_part,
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
        "part_count": route.part_count,
        "is_multi_part": route.is_multi_part,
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


def _check_conclusion_evidence(conclusions: list[Dict[str, Any]], solve_state: Dict[str, Any]) -> Dict[str, Any]:
    tool_evidence = dict(solve_state.get("tool_evidence", {}) or {})
    valid_refs = {
        str(evidence_id)
        for evidence_id, tool_evidence_record in tool_evidence.items()
        if isinstance(tool_evidence_record, dict)
        and tool_evidence_record.get("status") == "success"
        and bool(tool_evidence_record.get("verified"))
    }
    valid_refs.update(
        str(tool_evidence_record.get("request_id") or "")
        for tool_evidence_record in tool_evidence.values()
        if isinstance(tool_evidence_record, dict)
        and tool_evidence_record.get("status") == "success"
        and bool(tool_evidence_record.get("verified"))
    )
    invalid: list[int] = []
    for index, conclusion in enumerate(conclusions, start=1):
        conclusion_type = mathmcp_protocol.normalize_conclusion_type(conclusion.get("conclusion_type")) or "logical"
        if conclusion_type not in mathmcp_protocol.CONCLUSION_TYPES_REQUIRING_EVIDENCE:
            continue
        refs = [str(ref) for ref in conclusion.get("evidence_ids", []) if str(ref).strip()]
        if not refs or any(ref not in valid_refs for ref in refs):
            invalid.append(safe_int(conclusion.get("part_id"), index))
    return {
        "valid": not invalid,
        "invalid_conclusions": invalid,
        "message": "computed conclusions must reference successful tool tool_evidence" if invalid else "",
    }


def _host_conclusion_type(conclusion: Dict[str, Any], route: Any) -> str:
    declared = mathmcp_protocol.normalize_conclusion_type(conclusion.get("conclusion_type")) or "logical"
    route_hint = mathmcp_protocol.route_conclusion_type_hint(route.subfield)
    if declared == "logical" and route_hint in mathmcp_protocol.CONCLUSION_TYPES_REQUIRING_EVIDENCE:
        return route_hint
    return declared


def _tool_hints(route: Any, parsed: Any) -> list[str]:
    values = [
        *route.need_tools,
        *route.rule_priority,
        *(item.method for item in route.subroutes),
        *route.method_candidates,
        *route.capabilities,
        *route.required_evidence,
        *parsed.possible_methods,
        *parsed.problem_type,
    ]
    return [str(value) for value in values if str(value).strip()]


def _max_tokens_for_route(agent: Any, route: Any) -> int:
    if route.part_count >= 3:
        return max(int(agent.config.policy_max_tokens), 8192)
    if route.is_multi_part:
        return max(int(agent.config.policy_max_tokens), 6144)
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

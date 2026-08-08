# OpenAI-Math 接力求解节点：主循环失败后用已有事实完成一次受控接力推理。
from __future__ import annotations

import json
from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.answering import compiler as answer_compiler
from math_agent.agent_algorithms.openai_math.reasoning import control_tools, progress_context
from math_agent.mathmcp import protocol as mathmcp_protocol

from .reason import complete_prefilled_json, model_response_trace
from .route import route_to_dict
from ..state import (
    NodeResult,
    merge_solve_state,
    parsed_problem_from_graph_state,
    refresh_remaining_budget,
    route_from_graph_state,
    safe_int,
    state_value,
)


def fallback_reason_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Run one fallback model turn from compact, previously produced material."""

    parsed = parsed_problem_from_graph_state(state)
    route = route_from_graph_state(state)
    round_id = safe_int(state_value(state, "round_id", 0), 0)
    used = safe_int(state_value(state, "fallback_calls_used", 0), 0) + 1
    candidate_id = 900 + used
    prompt = _build_prompt(state, route_to_dict(route))
    response = None
    request_error = ""
    try:
        response = agent.openai_fallback_reason_llm(
            prompt,
            temperature=float(agent.config.intern_s_reasoning_temperature),
            max_tokens=max(4096, int(agent.config.fallback_max_tokens)),
            top_p=1.0,
            top_k=50,
            min_p=0.0,
            enable_thinking=True,
            assistant_prefix="{\n",
        )
        if not response.tool_calls:
            response.content = complete_prefilled_json(response.content)
        artifact = _parse_fallback_model_response(response, route)
    except Exception as exc:
        request_error = f"{type(exc).__name__}: {exc}"
        artifact = _failed_artifact("fallback_model_request_failed")

    artifact.update(
        {
            "fallback_reason_used": True,
            "fallback_source": "llm",
            "request_error": request_error,
            "tool_feedback": list(state_value(state, "tool_feedback", []) or []),
            "active_tools": list(state_value(state, "active_tools", []) or []),
        }
    )
    compiler_artifact, compiler_event = answer_compiler.compile_answer(artifact, route, parsed)
    answer = str(compiler_artifact.get("answer") or "").strip()
    valid = bool(compiler_artifact.get("answer_valid")) and _usable_answer(answer)
    candidate = {
        "round": round_id,
        "candidate_id": candidate_id,
        "source": "fallback_reason",
        "raw_response": artifact.get("raw_response", ""),
        "policy_artifact": artifact,
        "compiled_artifact": compiler_artifact,
        "tool_feedback": artifact["tool_feedback"],
        "content": answer,
        "answer": answer,
        "answer_valid": valid,
        "precheck_valid": valid,
        "failure_type": "" if valid else "invalid_final_answer",
        "route_subject": route.subject,
        "route_subfield": route.subfield,
        "fallback_reason_used": True,
    }
    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="fallback_reason",
        fallback_calls_used=used,
        fallback_reason_used=True,
        policy_artifact=artifact,
        policy_action=str(artifact.get("action") or "stop"),
        policy_candidate_answer=answer,
        pending_tool_requests=[],
        policy_candidates=[candidate],
        attempts=[candidate],
        compiled_candidates=[candidate],
        conversation_messages=[],
    )
    solve_state["used_reasoning_rounds"] = safe_int(solve_state.get("used_reasoning_rounds"), 0) + 1
    solve_state = refresh_remaining_budget(solve_state)
    compiler_event.update({"step": f"fallback_reason_{round_id}", "event_type": "answer_compiled"})
    return {
        "solve_state": solve_state,
        "trace": [
            {
                "step": f"fallback_reason_{round_id}",
                "event_type": "fallback_generated",
                "content": {
                    "accepted": valid,
                    "conclusion_count": len(artifact.get("conclusions", [])),
                    "parse_error": artifact.get("parse_error", ""),
                    "model": model_response_trace(response),
                },
            },
            compiler_event,
        ],
    }


def _build_prompt(state: Dict[str, Any], route: Dict[str, Any]) -> str:
    solve_state = state.get("solve_state", {}) or {}
    progress = progress_context.build(state).to_dict()
    payload = {
        "problem": state.get("problem", ""),
        "parsed_problem": state.get("parsed", {}) or {},
        "current_status": progress.get("current_status", {}),
        "route_history": progress.get("route_history", []),
        "route": {key: route.get(key) for key in ("subject", "subfield")},
        "solve_progress": progress.get("solve_progress", []),
        "remaining_budget": progress.get("remaining_budget", {}),
    }
    return (
        "主循环请求了全局工具库中不存在的工具。请放弃该工具并接续已有数学信息独立完成题目，"
        "不得再次请求工具，也不得篡改已验证工具结果。"
        "必须调用原生 submit_answer 工具提交完整最终答案，不要输出 MathMCP JSON。"
        "使用过工具时引用对应 tool_id 或 request_id；未使用工具时允许直接提交推理结论。\n"
        f"{json.dumps(payload, ensure_ascii=False, default=str)}"
    )


def _parse_fallback_model_response(response: Any, route: Any) -> Dict[str, Any]:
    if response.tool_calls:
        if len(response.tool_calls) != 1:
            return _failed_artifact("fallback_control_tool_must_be_called_alone")
        call = response.tool_calls[0]
        if call.name != "submit_answer":
            return _failed_artifact("fallback_must_call_submit_answer")
        if call.argument_parse_error is not None:
            return _failed_artifact("invalid_submit_answer_arguments")
        try:
            data = control_tools.control_action_from_call(call.name, call.parsed_arguments)
        except ValueError as exc:
            return _failed_artifact(str(exc))
        return _parse_fallback_response(
            json.dumps(data, ensure_ascii=False, default=str),
            route,
        )
    return _parse_fallback_response(response.content or "", route)


def _parse_fallback_response(raw: str, route: Any) -> Dict[str, Any]:
    data = mathmcp_protocol.extract_json_object(raw)
    if not isinstance(data, dict):
        return _failed_artifact("no_valid_fallback_json", raw)
    request = mathmcp_protocol.build_action_request(data)
    conclusions = [
        {
            "conclusion_id": item.get("conclusion_id", ""),
            "part_id": item.get("part_id", 1),
            "role": item.get("role", "logical") or "logical",
            "conclusion_type": _host_conclusion_type(item, route),
            "content": item.get("content", ""),
            "conclusion": item.get("content", ""),
            "tool_ids": list(item.get("tool_ids", []) or []),
            "depends_on": list(item.get("depends_on", []) or []),
            "status": "proposed",
        }
        for item in request.conclusions
        if str(item.get("content") or "").strip()
    ]
    valid = request.action == "submit_answer" and bool(conclusions)
    return {
        "action": request.action if valid else "stop",
        "action_explicit": bool(str(data.get("action") or "").strip()),
        "status": "best_effort" if valid else "blocked",
        "method": "fallback_reasoning",
        "confidence": 0.45 if valid else 0.0,
        "conclusions": conclusions if valid else [],
        "tool_requests": [],
        "reroute_request": None,
        "parse_ok": valid,
        "parse_error": "" if valid else "fallback_must_submit_nonempty_conclusions",
        "route_subject": route.subject,
        "route_subfield": route.subfield,
        "raw_response": raw,
        "normalized_response": json.dumps(data, ensure_ascii=False, default=str),
    }


def _failed_artifact(error: str, raw: str = "") -> Dict[str, Any]:
    return {
        "action": "stop",
        "action_explicit": False,
        "status": "blocked",
        "method": "fallback_reasoning",
        "confidence": 0.0,
        "conclusions": [],
        "tool_requests": [],
        "reroute_request": None,
        "parse_ok": False,
        "parse_error": error,
        "raw_response": raw,
    }


def _host_conclusion_type(conclusion: Dict[str, Any], route: Any) -> str:
    declared = mathmcp_protocol.normalize_conclusion_type(conclusion.get("conclusion_type")) or "logical"
    route_hint = mathmcp_protocol.route_conclusion_type_hint(route.subfield)
    if declared == "logical" and route_hint in mathmcp_protocol.CONCLUSION_TYPES_REQUIRING_EVIDENCE:
        return route_hint
    return declared


def _usable_answer(answer: str) -> bool:
    normalized = answer.strip().upper()
    return bool(normalized) and normalized not in {"UNKNOWN", "NONE", "NULL", "N/A"}


__all__ = ["fallback_reason_node"]

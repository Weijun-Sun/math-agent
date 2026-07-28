# OpenAI-Math 接力推理模块：在主循环失败时基于已验证信息、工具反馈和上一轮推理片段生成低置信候选。
from __future__ import annotations

import json
from typing import Any, Dict, List

from math_agent.agent_algorithms.openai_math.reasoning import conversation

_FALLBACK_RAW_TAIL_LIMIT = 2400
_FALLBACK_TOOL_RESULT_LIMIT = 1600
_MIN_FALLBACK_MAX_TOKENS = 4096


def _state_value(agent: Any, state: Dict[str, Any], key: str, default: Any = None) -> Any:
    """Read one value from the graph envelope or its canonical solve_state."""

    return agent._state_value(state, key, default)


def latest_raw_response(agent: Any, state: Dict[str, Any]) -> str:
    policy_artifact = _state_value(agent, state, "policy_artifact", {})
    if isinstance(policy_artifact, dict):
        raw = str(policy_artifact.get("raw_response") or policy_artifact.get("normalized_response") or "").strip()
        if raw:
            return raw

    for collection_name in ("compiled_candidates", "policy_candidates", "attempts", "candidate_pool"):
        for candidate in reversed(list(_state_value(agent, state, collection_name, []) or [])):
            if not isinstance(candidate, dict):
                continue
            artifact = candidate.get("policy_artifact", {})
            if isinstance(artifact, dict):
                raw = str(artifact.get("raw_response") or artifact.get("normalized_response") or "").strip()
                if raw:
                    return raw
            raw = str(candidate.get("raw_response") or "").strip()
            if raw:
                return raw
    return ""


def successful_tool_feedback(agent: Any, state: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [
        item
        for item in list(_state_value(agent, state, "tool_feedback", []) or [])
        if isinstance(item, dict) and str(item.get("status") or "").strip().lower() == "success"
    ]


def _compact_problem_spec(parsed: Dict[str, Any]) -> Dict[str, Any]:
    return {
        key: parsed.get(key)
        for key in ("target", "parts", "variables", "conditions", "answer_format")
        if parsed.get(key) not in (None, "", [], {})
    }


def _compact_route(route: Dict[str, Any]) -> Dict[str, Any]:
    return {
        key: route.get(key)
        for key in ("subject", "subfield", "answer_format", "required_evidence")
        if route.get(key) not in (None, "", [], {})
    }


def _compact_tool_feedback(tool_feedback: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    compact: List[Dict[str, Any]] = []
    for item in tool_feedback[-8:]:
        result = item.get("result")
        serialized_result = json.dumps(result, ensure_ascii=False, default=str)
        if len(serialized_result) > _FALLBACK_TOOL_RESULT_LIMIT:
            serialized_result = serialized_result[:_FALLBACK_TOOL_RESULT_LIMIT] + "..."
        compact.append(
            {
                "request_id": item.get("request_id") or item.get("id") or "",
                "tool_name": item.get("tool_name") or "",
                "result": serialized_result,
                "result_type": item.get("result_type") or "",
            }
        )
    return compact


def build_prompt(
    *,
    problem: str,
    parsed: Dict[str, Any],
    route: Dict[str, Any],
    verified_facts: List[str],
    tool_feedback: List[Dict[str, Any]],
    raw_response: str,
    repair_hint: str,
) -> str:
    raw_tail = raw_response[-_FALLBACK_RAW_TAIL_LIMIT:]
    compact_problem = _compact_problem_spec(parsed)
    compact_route = _compact_route(route)
    compact_feedback = _compact_tool_feedback(tool_feedback)
    return (
        "你是 OpenAI-Math 的 fallback_reason 接力求解节点。\n"
        "主流程已经失败，但前面可能留下了有用的数学推导、工具结果或错误反馈。\n"
        "请基于已有信息完成必要推理，并给出简短、完整、可验证的候选答案。\n\n"
        f"原题：\n{problem}\n\n"
        f"题目结构：\n{json.dumps(compact_problem, ensure_ascii=False)}\n\n"
        f"路由：\n{json.dumps(compact_route, ensure_ascii=False)}\n\n"
        f"已验证事实：\n{json.dumps(verified_facts[-8:], ensure_ascii=False)}\n\n"
        f"成功工具结果：\n{json.dumps(compact_feedback, ensure_ascii=False)}\n\n"
        f"上一轮失败原因：\n{(repair_hint or 'unknown')[:500]}\n\n"
        f"上一轮 LLM 原始推理片段：\n{raw_tail}\n\n"
        "请只输出 JSON 对象，格式如下：\n"
        "{\n"
        '  "action": "submit_answer",\n'
        '  "tool_calls": [],\n'
        '  "claims": [\n'
        '    {"part_id": 1, "role": "logical", "claim_type": "logical", "content": "string", "evidence_refs": [], "depends_on": []}\n'
        "  ],\n"
        '  "reroute": null\n'
        "}\n\n"
        "要求：只输出一个完整闭合的 JSON 对象，不要输出分析过程或字段说明。"
        "不要复述提示词中的标题、失败原因或原始推理片段。"
        "不要伪造工具结果；若使用工具结果，必须在 evidence_refs 中引用对应 request_id。"
        "每个小问输出一个简短 claim；若证据不足，可以基于数学推理给出 logical claim。"
    )


def build_repair_prompt(
    *,
    problem: str,
    tool_feedback: List[Dict[str, Any]],
    partial_response: str,
    failure_reason: str,
) -> str:
    compact_feedback = _compact_tool_feedback(tool_feedback)
    return (
        "上一次 fallback_reason 响应未形成可解析的完整动作。\n"
        f"失败类型：{failure_reason}\n"
        f"原题：{problem}\n"
        f"成功工具结果：{json.dumps(compact_feedback, ensure_ascii=False)}\n"
        f"未完成响应：{partial_response[-1600:]}\n\n"
        "请修复并压缩为一个完整闭合的 MathMCP JSON 对象。"
        "action 必须是 submit_answer，tool_calls 必须是空数组，reroute 必须是 null。"
        "claims 中每个小问只保留最终数学结论，不要写推理过程、标题或说明。"
        "如果引用工具结果，evidence_refs 必须填写对应 request_id。"
        "只输出 JSON，总长度尽量控制在 800 字以内。"
    )


def _reject_invalid_artifact(
    artifact: Dict[str, Any],
    *,
    raw_response: str,
    reason: str,
) -> Dict[str, Any]:
    return {
        "action": "stop",
        "action_explicit": False,
        "status": "blocked",
        "method": "fallback_reasoning",
        "confidence": 0.0,
        "derived_conclusions": [],
        "open_questions": [],
        "notes": "",
        "tool_requests": [],
        "candidate_answer": None,
        "reroute_request": None,
        "parse_ok": False,
        "parse_error": reason,
        "parse_source": "fallback_rejected",
        "raw_response": raw_response,
        "normalized_response": "",
        "rejected_artifact": agent_summary(artifact),
    }


def agent_summary(artifact: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "action": str(artifact.get("action") or ""),
        "parse_ok": bool(artifact.get("parse_ok", False)),
        "claim_count": len(artifact.get("derived_conclusions", []) or []),
        "parse_error": str(artifact.get("parse_error") or ""),
    }


def _rejection_reason(model_response: Any, artifact: Dict[str, Any]) -> str:
    claims = [
        claim
        for claim in list(artifact.get("derived_conclusions", []) or [])
        if isinstance(claim, dict)
        and str(claim.get("conclusion") or "").strip()
        and str(claim.get("conclusion") or "").strip().upper() != "UNKNOWN"
    ]
    if model_response.was_truncated:
        return "fallback_response_truncated"
    if not bool(artifact.get("parse_ok", False)):
        return str(artifact.get("parse_error") or "fallback_protocol_parse_error")
    if str(artifact.get("action") or "").strip().lower() != "submit_answer":
        return "fallback_action_not_submit_answer"
    if not claims:
        return "fallback_contains_no_claims"
    return ""


def generate(agent: Any, state: Dict[str, Any]) -> tuple[Dict[str, Any], Dict[str, Any]]:
    parsed = agent._parsed_problem_from_graph_state(state)
    route = agent._route_from_graph_state(state)
    raw_response = latest_raw_response(agent, state)
    repair_hint = str(_state_value(agent, state, "repair_hint", "") or "").strip()
    parsed_data = _state_value(agent, state, "parsed", {}) or {}
    if not isinstance(parsed_data, dict):
        parsed_data = {}
    problem = str(_state_value(agent, state, "raw_problem", "") or "")
    verified_facts = list(_state_value(agent, state, "verified_facts", []) or [])
    tool_feedback = successful_tool_feedback(agent, state)
    conversation_messages = list(_state_value(agent, state, "conversation_messages", []) or [])
    round_id = _state_value(agent, state, "round_id", 0)
    prompt = build_prompt(
        problem=problem,
        parsed=parsed_data,
        route=agent._route_to_dict(route),
        verified_facts=verified_facts,
        tool_feedback=tool_feedback,
        raw_response=raw_response,
        repair_hint=repair_hint,
    )
    try:
        fallback_max_tokens = max(
            _MIN_FALLBACK_MAX_TOKENS,
            int(getattr(agent.config, "fallback_max_tokens", _MIN_FALLBACK_MAX_TOKENS) or _MIN_FALLBACK_MAX_TOKENS),
        )
        model_response = agent.openai_reason_llm(
            prompt,
            conversation_messages=conversation_messages,
            temperature=min(0.2, float(agent.config.policy_temperature)),
            max_tokens=fallback_max_tokens,
            thinking_mode=False,
        )
        response = model_response.content or ""
        initial_response = response
        artifact = agent._parse_model_action(model_response, route, parsed)
        initial_rejection_reason = _rejection_reason(model_response, artifact)
        rejection_reason = initial_rejection_reason
        repair_model_response = None
        repair_response = ""
        repair_prompt = ""
        repair_used = False
        if rejection_reason:
            try:
                repair_prompt = build_repair_prompt(
                    problem=problem,
                    tool_feedback=tool_feedback,
                    partial_response=response,
                    failure_reason=rejection_reason,
                )
                repair_model_response = agent.openai_reason_llm(
                    repair_prompt,
                    conversation_messages=conversation_messages,
                    temperature=0.0,
                    max_tokens=fallback_max_tokens,
                    thinking_mode=False,
                )
                repair_response = repair_model_response.content or ""
                repaired_artifact = agent._parse_model_action(repair_model_response, route, parsed)
                repaired_rejection_reason = _rejection_reason(repair_model_response, repaired_artifact)
                if not repaired_rejection_reason:
                    artifact = repaired_artifact
                    response = repair_response
                    rejection_reason = ""
                    repair_used = True
                else:
                    artifact = repaired_artifact
                    rejection_reason = repaired_rejection_reason
            except Exception as exc:  # noqa: BLE001 - preserve the original fallback result in trace.
                rejection_reason = f"fallback_repair_request_failed: {type(exc).__name__}: {exc}"
        if rejection_reason:
            artifact = _reject_invalid_artifact(
                artifact,
                raw_response=repair_response or response,
                reason=rejection_reason,
            )
        artifact["fallback_reason_used"] = True
        artifact["fallback_source"] = "llm"
        artifact["fallback_raw_response"] = raw_response
        effective_response = repair_model_response if repair_model_response is not None else model_response
        artifact["_conversation_turn"] = {
            "user_content": f"原题：\n{problem}\n\n当前进入 fallback_reason，请提交可验证的最终 Claims。",
            "model_response": effective_response,
        }
        event = {
            "step": f"fallback_reason_{round_id}",
            "event_type": "model_response",
            "content": {
                "repair_hint": repair_hint,
                "tool_feedback_count": len(tool_feedback),
                "raw_response_available": bool(raw_response),
                "policy": agent._policy_trace_summary(artifact),
                "model": agent._model_response_trace(model_response),
                "repair_model": agent._model_response_trace(repair_model_response),
                "response_preview": agent._preview(initial_response, limit=800),
                "repair_preview": agent._preview(repair_response, limit=800),
                "accepted": not bool(rejection_reason),
                "rejection_reason": rejection_reason,
                "initial_rejection_reason": initial_rejection_reason,
                "repair_used": repair_used,
                "context": conversation.diagnostics(conversation_messages),
            },
        }
        return artifact, event
    except Exception as exc:  # noqa: BLE001 - fallback must not break the batch.
        artifact = agent._parse_policy_artifact(raw_response, route, parsed) if raw_response else {}
        if not artifact:
            artifact = {
                "action": "stop",
                "status": "blocked",
                "method": "fallback_reasoning",
                "confidence": 0.0,
                "derived_conclusions": [],
                "open_questions": [],
                "notes": "",
                "tool_requests": [],
                "candidate_answer": None,
                "parse_ok": False,
            }
        artifact["fallback_reason_used"] = True
        artifact["fallback_source"] = "raw_response_reparse"
        artifact["fallback_error"] = f"{type(exc).__name__}: {exc}"
        event = {
            "step": f"fallback_reason_{round_id}",
            "event_type": "model_response",
            "content": {
                "repair_hint": repair_hint,
                "tool_feedback_count": len(tool_feedback),
                "raw_response_available": bool(raw_response),
                "policy": agent._policy_trace_summary(artifact),
                "model": {},
                "response_preview": "",
                "error": artifact["fallback_error"],
            },
        }
        return artifact, event


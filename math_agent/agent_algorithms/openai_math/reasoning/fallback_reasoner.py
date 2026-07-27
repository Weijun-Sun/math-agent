# OpenAI-Math 接力推理模块：在主循环失败时基于已验证信息、工具反馈和上一轮推理片段生成低置信候选。
from __future__ import annotations

import json
from typing import Any, Dict, List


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
    raw_tail = raw_response[-5000:] if len(raw_response) > 5000 else raw_response
    return (
        "你是 OpenAI-Math 的 fallback_reason 接力求解节点。\n"
        "主流程已经失败，但前面可能留下了有用的数学推导、工具结果或错误反馈。\n"
        "你的任务不是自由重启整套系统，而是基于下列已知信息整理一个可验证的候选答案。\n\n"
        f"原题：\n{problem}\n\n"
        f"ProblemSpec：\n{json.dumps(parsed, ensure_ascii=False, indent=2)}\n\n"
        f"RoutePlan：\n{json.dumps(route, ensure_ascii=False, indent=2)}\n\n"
        f"已验证事实：\n{json.dumps(verified_facts[-8:], ensure_ascii=False, indent=2)}\n\n"
        f"成功工具结果：\n{json.dumps(tool_feedback, ensure_ascii=False, indent=2)}\n\n"
        f"上一轮失败原因：\n{repair_hint or 'unknown'}\n\n"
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
        "要求：不要伪造工具结果；若使用工具结果，必须在 evidence_refs 中引用对应请求。"
        "若证据不足，不要把猜测写成 claim。"
    )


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
        model_response = agent.openai_reason_llm(
            prompt,
            temperature=min(0.4, float(agent.config.policy_temperature)),
            max_tokens=agent._policy_max_tokens_for_route(route),
        )
        response = model_response.content or ""
        artifact = agent._parse_model_action(model_response, route, parsed)
        artifact["fallback_reason_used"] = True
        artifact["fallback_source"] = "llm"
        artifact["fallback_raw_response"] = raw_response
        event = {
            "step": f"fallback_openai_reason_llm_{round_id}",
            "content": {
                "repair_hint": repair_hint,
                "tool_feedback_count": len(tool_feedback),
                "raw_response_available": bool(raw_response),
                "policy": agent._policy_trace_summary(artifact),
                "model": agent._model_response_trace(model_response),
                "response_preview": agent._preview(response, limit=800),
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
            "step": f"fallback_openai_reason_llm_{round_id}",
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


# OpenAI-Math 证明接力节点：主证明循环失败后基于已有上下文进行一次无工具接力。
from __future__ import annotations

import json
from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.proof import proof_parts_from_conclusions
from math_agent.agent_algorithms.openai_math.reasoning import control_tools, conversation
from math_agent.mathmcp import protocol as mathmcp_protocol

from .proof_reason import _empty_artifact, _response_artifact
from .reason import model_response_trace
from ..state import NodeResult, merge_solve_state, refresh_remaining_budget, safe_int, state_value


def proof_fallback_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    history = list(state_value(state, "conversation_messages", []) or [])
    prompt = _build_prompt(state)
    response = None
    request_error = ""
    try:
        response = agent.openai_proof_reason_llm(
            prompt,
            conversation_messages=history,
            temperature=0.1,
            max_tokens=int(agent.config.fallback_max_tokens),
            tools=control_tools.control_tool_schemas(["submit_answer"]),
        )
        artifact = _response_artifact(response)
    except Exception as exc:
        request_error = f"{type(exc).__name__}: {exc}"
        artifact = _empty_artifact("proof_fallback_request_failed")

    request = mathmcp_protocol.build_action_request(
        artifact,
        session_id=str(state_value(state, "session_id", "") or state.get("session_id") or ""),
    )
    parts = proof_parts_from_conclusions(request.conclusions) if request.action == "submit_answer" else []
    submissions = [part.to_dict() for part in parts]
    conversation_messages = history
    if response is not None:
        conversation_messages = conversation.append_turn(
            history,
            user_content=prompt,
            response=response,
            max_messages=int(agent.config.max_conversation_messages),
            max_chars=int(agent.config.max_conversation_chars),
        )

    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="proof_fallback",
        proof_fallback_used=True,
        fallback_calls_used=safe_int(state_value(state, "fallback_calls_used", 0), 0) + 1,
        proof_submissions=submissions,
        proof_candidate={"source": "proof_fallback", "parts": submissions},
        conversation_messages=conversation_messages,
        model_request_error=request_error,
    )
    solve_state["used_reasoning_rounds"] = safe_int(solve_state.get("used_reasoning_rounds"), 0) + 1
    solve_state = refresh_remaining_budget(solve_state)
    return {
        "solve_state": solve_state,
        "trace": [
            {
                "step": "proof_fallback",
                "event_type": "proof_fallback_generated",
                "content": {
                    "proof_part_count": len(submissions),
                    "parse_ok": bool(artifact.get("parse_ok")) and request.action == "submit_answer",
                    "request_error": request_error,
                    "model": model_response_trace(response),
                },
            }
        ],
    }


def _build_prompt(state: Dict[str, Any]) -> str:
    solve_state = state.get("solve_state", {}) or {}
    evidence = [
        {
            "tool_id": item.get("tool_id", ""),
            "tool": (item.get("source") or {}).get("name", ""),
            "result": item.get("result"),
        }
        for item in dict(solve_state.get("tool_evidence", {}) or {}).values()
        if isinstance(item, dict) and item.get("status") == "success"
    ][-8:]
    payload = {
        "problem": state.get("problem", ""),
        "parsed_problem": solve_state.get("parsed", {}),
        "verified_tool_evidence": evidence,
        "repair_hint": solve_state.get("proof_repair_hint", ""),
        "previous_proof_candidate": solve_state.get("proof_candidate", {}),
    }
    return (
        "主证明循环请求了全局工具库中不存在的工具。请放弃该工具，利用已有题目、证明草稿和工具事实独立接力完成。"
        "本轮只提供 submit_answer 控制工具；请调用它提交完整证明，不要输出 MathMCP JSON。\n"
        f"{json.dumps(payload, ensure_ascii=False, default=str)}"
    )


__all__ = ["proof_fallback_node"]

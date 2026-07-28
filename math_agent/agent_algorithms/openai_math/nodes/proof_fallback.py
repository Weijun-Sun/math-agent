# OpenAI-Math 证明接力节点：主证明循环失败后基于已有上下文进行一次无工具接力。
from __future__ import annotations

import json
from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.proof import proof_parts_from_conclusions
from math_agent.agent_algorithms.openai_math.reasoning import conversation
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
            max_tokens=max(6144, int(agent.config.fallback_max_tokens)),
            thinking_mode=True,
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
            "evidence_id": item.get("evidence_id", ""),
            "tool": (item.get("source") or {}).get("name", ""),
            "result": item.get("result"),
        }
        for item in dict(solve_state.get("tool_evidence", {}) or {}).values()
        if isinstance(item, dict) and item.get("status") == "success"
    ][-8:]
    payload = {
        "problem": state.get("raw_problem", ""),
        "problem_spec": solve_state.get("parsed", {}),
        "verified_tool_evidence": evidence,
        "repair_hint": solve_state.get("proof_repair_hint", ""),
        "previous_proof_candidate": solve_state.get("proof_candidate", {}),
    }
    return (
        "主证明循环没有形成通过核验的证明。请利用已有题目、证明草稿和工具事实独立接力完成。"
        "本轮不提供工具；不要请求工具，只提交 action=submit_answer，且每个小问包含 statement 和完整 proof。\n"
        f"{json.dumps(payload, ensure_ascii=False, default=str)}"
    )


__all__ = ["proof_fallback_node"]

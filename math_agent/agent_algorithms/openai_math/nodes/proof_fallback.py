# OpenAI-Math 证明接力节点：主证明循环失败后基于已有上下文进行一次无工具接力。
from __future__ import annotations

import json
from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.proof import proof_parts_from_conclusions
from math_agent.agent_algorithms.openai_math.reasoning import control_tools, progress_context
from math_agent.mathmcp import protocol as mathmcp_protocol

from .proof_reason import _empty_artifact, _response_artifact
from .reason import model_response_trace
from ..state import NodeResult, merge_solve_state, refresh_remaining_budget, safe_int, state_value


def proof_fallback_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    prompt = _build_prompt(state)
    response = None
    request_error = ""
    try:
        response = agent.openai_proof_reason_llm(
            prompt,
            temperature=0.1,
            max_tokens=int(agent.config.fallback_max_tokens),
            thinking_mode=bool(getattr(agent.config, "reason_thinking_mode", False)),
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
    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="proof_fallback",
        proof_fallback_used=True,
        fallback_calls_used=safe_int(state_value(state, "fallback_calls_used", 0), 0) + 1,
        proof_submissions=submissions,
        proof_candidate={"source": "proof_fallback", "parts": submissions},
        conversation_messages=[],
        model_request_error=request_error,
        proof_fallback_parse_failed=not bool(submissions),
        proof_repair_hint=(
            "Fallback did not submit a complete proof; continue the active step."
            if not submissions
            else str(state_value(state, "proof_repair_hint", "") or "").strip()
        ),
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
    progress = progress_context.build(state).to_dict()
    payload = {
        "problem": state.get("problem", ""),
        "parsed_problem": state.get("parsed", {}) or {},
        "current_status": progress.get("current_status", {}),
        "route_history": progress.get("route_history", []),
        "solve_progress": progress.get("solve_progress", []),
        "remaining_budget": progress.get("remaining_budget", {}),
        "repair_hint": solve_state.get("proof_repair_hint", ""),
    }
    return (
        "主证明循环请求了全局工具库中不存在的工具。请放弃该工具，利用已有题目、证明草稿和工具事实独立接力完成。"
        "本轮只提供 submit_answer 控制工具；请调用它提交完整证明，不要输出 MathMCP JSON。\n"
        f"{json.dumps(payload, ensure_ascii=False, default=str)}"
    )


__all__ = ["proof_fallback_node"]

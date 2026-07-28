# OpenAI-Math 终结节点：汇总验证结果、候选答案和结构化输出。
from __future__ import annotations

from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.answering import compiler as answer_compiler
from ..state import NodeResult, math_state_from_graph_state, route_from_graph_state, state_value


def _final_answer_from_compiler_artifact(compiler_artifact: Dict[str, Any]) -> str:
    return str(compiler_artifact.get("answer") or "").strip() or "UNKNOWN"


def finalize_answer_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    math_state = math_state_from_graph_state(state)
    route = route_from_graph_state(state)
    raw_verified_conclusions = state_value(state, "verified_conclusions", {}) or {}
    if isinstance(raw_verified_conclusions, dict):
        verified_conclusions = [
            item
            for item in raw_verified_conclusions.values()
            if isinstance(item, dict) and item.get("answer_formatter_used")
        ]
    else:
        verified_conclusions = [
            item
            for item in raw_verified_conclusions
            if isinstance(item, dict) and item.get("answer_formatter_used")
        ]
    if verified_conclusions:
        compiler_artifact, _ = answer_compiler.compile(
            problem=math_state.solve_state.get("problem_spec", {}) if isinstance(math_state.solve_state, dict) else {},
            conclusions=verified_conclusions,
            route=route,
            parsed=state_value(state, "parsed", {}),
        )
        final_answer = _final_answer_from_compiler_artifact(compiler_artifact)
        final_response = final_answer
        structured_result = {
            "final_answer": final_answer,
            "answer": final_response,
            "source": "verified_conclusions",
            "conclusions_count": len(verified_conclusions),
            "compiler_artifact": compiler_artifact,
            "policy_status": "verified",
            "policy_method": "verified_conclusions",
            "policy_confidence": 1.0,
            "metadata": {
                "finalization_source": "verified_conclusions",
                "conclusions_count": len(verified_conclusions),
            },
        }
        finalize_event = {
            "step": "finalize",
            "event_type": "answer_finalized",
            "content": {
                "source": "verified_conclusions",
                "conclusions_count": len(verified_conclusions),
                "verification_status": state_value(state, "verification_status", "pending"),
                "answer_valid": bool(final_response and final_response != "UNKNOWN"),
            },
        }
        return {
            "final_response": final_response,
            "structured_result": structured_result,
            "trace": [finalize_event],
        }

    policy_artifact = state_value(state, "policy_artifact", {}) or {}
    remaining = dict(state_value(state, "remaining_budget", {}) or {})
    allow_best_effort = (
        isinstance(policy_artifact, dict)
        and bool(policy_artifact.get("answer_formatter_used"))
        and bool(state_value(state, "fallback_reason_used", False))
        and int(remaining.get("reasoning_rounds", 0) or 0) <= 0
    )
    if not allow_best_effort:
        policy_artifact = {}
    compiler_artifact, _ = answer_compiler.compile(
        problem=math_state.solve_state.get("problem_spec", {}) if isinstance(math_state.solve_state, dict) else {},
        policy_artifact=policy_artifact,
        route=route,
        parsed=state_value(state, "parsed", {}),
    )
    compiled_answer = _final_answer_from_compiler_artifact(compiler_artifact)
    final_answer = compiled_answer if allow_best_effort and compiled_answer != "UNKNOWN" else "UNKNOWN"
    final_response = final_answer
    structured_result = {
        "final_answer": final_answer,
        "answer": final_response,
        "source": "budget_exhausted_fallback" if final_answer != "UNKNOWN" else "finalization_rejected",
        "conclusions_count": 0,
        "compiler_artifact": compiler_artifact,
        "policy_status": str(policy_artifact.get("status", "partial")),
        "policy_method": str(policy_artifact.get("method", "unknown")),
        "policy_confidence": min(0.35, float(policy_artifact.get("confidence", 0.0) or 0.0)),
        "metadata": {
            "finalization_source": "budget_exhausted_fallback" if final_answer != "UNKNOWN" else "finalization_rejected",
            "conclusions_count": 0,
            "answer_formatter_used": bool(policy_artifact.get("answer_formatter_used")),
        },
    }
    finalize_event = {
        "step": "finalize",
        "event_type": "answer_finalized",
        "content": {
            "source": "budget_exhausted_fallback" if final_answer != "UNKNOWN" else "finalization_rejected",
            "conclusions_count": 0,
            "verification_status": state_value(state, "verification_status", "pending"),
            "answer_valid": bool(final_response and final_response != "UNKNOWN"),
        },
    }
    return {
        "final_response": final_response,
        "structured_result": structured_result,
        "trace": [finalize_event],
    }


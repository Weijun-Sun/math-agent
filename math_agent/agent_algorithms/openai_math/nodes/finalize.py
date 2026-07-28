# OpenAI-Math 终结节点：汇总验证结果、候选答案和结构化输出。
from __future__ import annotations

from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.answering import compiler as answer_compiler
from ..state import NodeResult


def _final_answer_from_compiler_artifact(compiler_artifact: Dict[str, Any]) -> str:
    return str(compiler_artifact.get("answer") or "").strip() or "UNKNOWN"


def finalize_answer_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    math_state = agent._math_state_from_graph_state(state)
    route = agent._route_from_graph_state(state)
    raw_verified_claims = agent._state_value(state, "verified_claims", {}) or {}
    if isinstance(raw_verified_claims, dict):
        verified_claims = [
            item
            for item in raw_verified_claims.values()
            if isinstance(item, dict) and item.get("answer_formatter_used")
        ]
    else:
        verified_claims = [
            item
            for item in raw_verified_claims
            if isinstance(item, dict) and item.get("answer_formatter_used")
        ]
    if verified_claims:
        compiler_artifact, _ = answer_compiler.compile(
            problem=math_state.solve_state.get("problem_spec", {}) if isinstance(math_state.solve_state, dict) else {},
            claims=verified_claims,
            route=route,
            parsed=agent._state_value(state, "parsed", {}),
        )
        final_answer = _final_answer_from_compiler_artifact(compiler_artifact)
        final_response = final_answer
        structured_result = {
            "final_answer": final_answer,
            "answer": final_response,
            "source": "verified_claims",
            "claims_count": len(verified_claims),
            "compiler_artifact": compiler_artifact,
            "policy_status": "verified",
            "policy_method": "verified_claims",
            "policy_confidence": 1.0,
            "metadata": {
                "finalization_source": "verified_claims",
                "claims_count": len(verified_claims),
            },
        }
        finalize_event = {
            "step": "finalize",
            "event_type": "answer_finalized",
            "content": {
                "source": "verified_claims",
                "claims_count": len(verified_claims),
                "verification_status": agent._state_value(state, "verification_status", "pending"),
                "answer_valid": bool(final_response and final_response != "UNKNOWN"),
            },
        }
        return {
            "final_response": final_response,
            "structured_result": structured_result,
            "trace": [finalize_event],
        }

    policy_artifact = agent._state_value(state, "policy_artifact", {}) or {}
    if not isinstance(policy_artifact, dict) or not policy_artifact.get("answer_formatter_used"):
        policy_artifact = {}
    compiler_artifact, _ = answer_compiler.compile(
        problem=math_state.solve_state.get("problem_spec", {}) if isinstance(math_state.solve_state, dict) else {},
        policy_artifact=policy_artifact,
        route=route,
        parsed=agent._state_value(state, "parsed", {}),
    )
    final_answer = _final_answer_from_compiler_artifact(compiler_artifact)
    final_response = final_answer
    if not final_response.strip():
        final_response = "UNKNOWN"
    structured_result = {
        "final_answer": final_answer,
        "answer": final_response,
        "source": "policy_artifact",
        "claims_count": 0,
        "compiler_artifact": compiler_artifact,
        "policy_status": str(policy_artifact.get("status", "partial")),
        "policy_method": str(policy_artifact.get("method", "unknown")),
        "policy_confidence": float(policy_artifact.get("confidence", 0.0) or 0.0),
        "metadata": {
            "finalization_source": "policy_artifact",
            "claims_count": 0,
            "answer_formatter_used": bool(policy_artifact.get("answer_formatter_used")),
        },
    }
    finalize_event = {
        "step": "finalize",
        "event_type": "answer_finalized",
        "content": {
            "source": "policy_artifact",
            "claims_count": 0,
            "verification_status": agent._state_value(state, "verification_status", "pending"),
            "answer_valid": bool(final_response and final_response != "UNKNOWN"),
        },
    }
    return {
        "final_response": final_response,
        "structured_result": structured_result,
        "trace": [finalize_event],
    }


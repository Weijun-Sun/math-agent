# OpenAI-Math 终结节点：汇总验证结果、候选答案和结构化输出。
from __future__ import annotations

from typing import Any, Dict

from math_agent.answering import answer_extractor, compiler as answer_compiler
from ..state import NodeResult


def _final_answer_from_compiler_artifact(compiler_artifact: Dict[str, Any], route: Any) -> str:
    raw_protocol = str(compiler_artifact.get("raw_protocol", "") or "")
    _, final_answer = answer_extractor.extract_final_answer_details(raw_protocol, route)
    if final_answer:
        return final_answer
    fallback_answer = str(compiler_artifact.get("answer", "") or "")
    _, final_answer = answer_extractor.extract_final_answer_details(fallback_answer, route)
    if final_answer:
        return final_answer
    cleaned = answer_extractor.sanitize(fallback_answer)
    return cleaned or "UNKNOWN"


def finalize_answer_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    math_state = agent._math_state_from_graph_state(state)
    route = agent._route_from_graph_state(state)
    raw_verified_claims = agent._state_value(state, "verified_claims", {}) or {}
    if isinstance(raw_verified_claims, dict):
        verified_claims = [item for item in raw_verified_claims.values() if isinstance(item, dict)]
    else:
        verified_claims = [item for item in raw_verified_claims if isinstance(item, dict)]
    if verified_claims:
        compiler_artifact, _ = answer_compiler.compile(
            problem=math_state.solve_state.get("problem_spec", {}) if isinstance(math_state.solve_state, dict) else {},
            claims=verified_claims,
            route=route,
            parsed=agent._state_value(state, "parsed", {}),
        )
        final_answer = _final_answer_from_compiler_artifact(compiler_artifact, route)
        final_response = answer_extractor.sanitize(final_answer) or "UNKNOWN"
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

    compiler_artifact, _ = answer_compiler.compile(
        problem=math_state.solve_state.get("problem_spec", {}) if isinstance(math_state.solve_state, dict) else {},
        policy_artifact=agent._state_value(state, "policy_artifact", {}) or {},
        route=route,
        parsed=agent._state_value(state, "parsed", {}),
    )
    final_answer = _final_answer_from_compiler_artifact(compiler_artifact, route)
    final_response = answer_extractor.sanitize(final_answer) or "UNKNOWN"
    if not final_response.strip():
        final_response = "UNKNOWN"
    structured_result = {
        "final_answer": final_answer,
        "answer": final_response,
        "source": "policy_artifact",
        "claims_count": 0,
        "compiler_artifact": compiler_artifact,
        "policy_status": str((agent._state_value(state, "policy_artifact", {}) or {}).get("status", "partial")),
        "policy_method": str((agent._state_value(state, "policy_artifact", {}) or {}).get("method", "unknown")),
        "policy_confidence": float((agent._state_value(state, "policy_artifact", {}) or {}).get("confidence", 0.0) or 0.0),
        "metadata": {
            "finalization_source": "policy_artifact",
            "claims_count": 0,
        },
    }
    finalize_event = {
        "step": "finalize",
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


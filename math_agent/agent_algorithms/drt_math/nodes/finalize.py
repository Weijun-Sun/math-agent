from __future__ import annotations

from typing import Any, Dict

from math_agent.answering import compiler as answer_compiler


def finalize_answer_node(agent: Any, state: Dict[str, Any]) -> Dict[str, Any]:
    math_state = agent._math_state_from_graph_state(state)
    route = agent._route_from_graph_state(state)
    verified_claims = list(state.get("verified_claims", []) or [])
    if verified_claims:
        compiler_artifact, compiler_event = answer_compiler.compile(
            problem=math_state.solve_state.get("problem_spec", {}) if isinstance(math_state.solve_state, dict) else {},
            claims=verified_claims,
            route=route,
            parsed=state.get("parsed"),
        )
        final_answer = str(compiler_artifact.get("answer", "") or "")
        structured_result = {
            "final_answer": final_answer,
            "answer": final_answer,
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
                "final_response": final_answer,
                "structured_result": structured_result,
                "compiler_event": compiler_event,
                "state_summary": agent._state_summary(math_state),
            },
        }
        return {
            "final_response": final_answer,
            "structured_result": structured_result,
            "trace": [finalize_event],
        }

    compiler_artifact, compiler_event = answer_compiler.compile(
        problem=math_state.solve_state.get("problem_spec", {}) if isinstance(math_state.solve_state, dict) else {},
        policy_artifact=state.get("policy_artifact", {}),
        route=route,
        parsed=state.get("parsed"),
    )
    final_answer = str(compiler_artifact.get("answer", "") or "")
    if not final_answer.strip():
        final_answer = "UNKNOWN"
    structured_result = {
        "final_answer": final_answer,
        "answer": final_answer,
        "source": "policy_artifact",
        "claims_count": 0,
        "compiler_artifact": compiler_artifact,
        "policy_status": str(state.get("policy_artifact", {}).get("status", "partial")),
        "policy_method": str(state.get("policy_artifact", {}).get("method", "unknown")),
        "policy_confidence": float(state.get("policy_artifact", {}).get("confidence", 0.0) or 0.0),
        "metadata": {
            "finalization_source": "policy_artifact",
            "claims_count": 0,
        },
    }
    finalize_event = {
        "step": "finalize",
        "content": {
            "final_response": final_answer,
            "structured_result": structured_result,
            "compiler_event": compiler_event,
            "state_summary": agent._state_summary(math_state),
        },
    }
    return {
        "final_response": final_answer,
        "structured_result": structured_result,
        "trace": [finalize_event],
    }

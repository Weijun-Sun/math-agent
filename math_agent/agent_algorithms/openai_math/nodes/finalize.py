# OpenAI-Math 终结节点：汇总验证结果、候选答案和结构化输出。
from __future__ import annotations

from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.answering import compiler as answer_compiler
from ..state import NodeResult, record_unknown_cause, route_from_graph_state, state_value


def _final_answer_from_compiler_artifact(compiler_artifact: Dict[str, Any]) -> str:
    return str(compiler_artifact.get("answer") or "").strip() or "UNKNOWN"


def _usable_answer(value: Any) -> str:
    answer = str(value or "").strip()
    return answer if answer and answer.upper() != "UNKNOWN" else ""


def _best_effort_candidate_answer(candidate: Dict[str, Any]) -> str:
    compiler_artifact = candidate.get("compiled_artifact", {})
    if not isinstance(compiler_artifact, dict):
        compiler_artifact = {}
    for value in (
        candidate.get("answer"),
        compiler_artifact.get("answer"),
        candidate.get("content"),
    ):
        answer = _usable_answer(value)
        if answer:
            return answer
    return ""


def finalize_answer_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    route = route_from_graph_state(state)
    formatter_required = bool(agent.config.enable_answer_formatter)
    raw_verified_conclusions = state_value(state, "verified_conclusions", {}) or {}
    if isinstance(raw_verified_conclusions, dict):
        verified_conclusions = [
            item
            for item in raw_verified_conclusions.values()
            if isinstance(item, dict)
            and (not formatter_required or item.get("answer_formatter_used"))
        ]
    else:
        verified_conclusions = [
            item
            for item in raw_verified_conclusions
            if isinstance(item, dict)
            and (not formatter_required or item.get("answer_formatter_used"))
        ]
    if verified_conclusions:
        compiler_artifact, _ = answer_compiler.compile(
            problem=state.get("problem", ""),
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
                "final_answer": final_response,
            },
        }
        return {
            "final_response": final_response,
            "structured_result": structured_result,
            "solve_state": (
                record_unknown_cause(
                    state_value(state, "solve_state", {}) or {},
                    "verified_conclusions_not_compilable",
                    detail="The verified conclusion set did not compile to an answer.",
                )
                if final_response == "UNKNOWN"
                else state_value(state, "solve_state", {}) or {}
            ),
            "trace": [finalize_event],
        }

    if not bool(agent.config.enable_verifier):
        candidates = [
            item
            for item in list(state_value(state, "compiled_candidates", []) or [])
            if isinstance(item, dict)
        ]
        candidate = max(candidates, key=lambda item: len(_best_effort_candidate_answer(item)), default={})
        compiler_artifact = candidate.get("compiled_artifact", {}) if isinstance(candidate, dict) else {}
        if not isinstance(compiler_artifact, dict):
            compiler_artifact = {}
        final_answer = _best_effort_candidate_answer(candidate)
        if not final_answer:
            final_answer = _usable_answer(state_value(state, "policy_candidate_answer", "")) or "UNKNOWN"
        answer_available = final_answer != "UNKNOWN"
        format_valid = bool(compiler_artifact.get("answer_valid", False))
        source = "formatted_answer" if format_valid else "best_effort_answer"
        if not answer_available:
            source = "answer_unavailable"
        structured_result = {
            "final_answer": final_answer,
            "answer": final_answer,
            "source": source,
            "conclusions_count": len(
                list((candidate.get("policy_artifact", {}) or {}).get("conclusions", []) or [])
            ) if candidate else 0,
            "compiler_artifact": compiler_artifact,
            "policy_status": "formatted" if format_valid else "best_effort",
            "policy_method": "answer_formatter",
            "policy_confidence": 0.5 if format_valid else (0.25 if answer_available else 0.0),
            "metadata": {
                "finalization_source": source,
                "verification_status": "disabled",
                "format_valid": format_valid,
            },
        }
        return {
            "final_response": final_answer,
            "structured_result": structured_result,
            "solve_state": (
                record_unknown_cause(
                    state_value(state, "solve_state", {}) or {},
                    "no_verified_result",
                    detail="No verified conclusion or usable answer candidate remained.",
                )
                if final_answer == "UNKNOWN"
                else state_value(state, "solve_state", {}) or {}
            ),
            "trace": [
                {
                    "step": "finalize",
                    "event_type": "answer_finalized" if answer_available else "answer_unavailable",
                    "content": {
                        "source": structured_result["source"],
                        "verification_status": "disabled",
                        "answer_available": answer_available,
                        "format_valid": format_valid,
                        "final_answer": final_answer,
                    },
                }
            ],
        }

    policy_artifact = state_value(state, "policy_artifact", {}) or {}
    allow_best_effort = (
        isinstance(policy_artifact, dict)
        and bool(policy_artifact.get("answer_formatter_used"))
        and bool(state_value(state, "fallback_reason_used", False))
    )
    if not allow_best_effort:
        policy_artifact = {}
    compiler_artifact, _ = answer_compiler.compile(
        problem=state.get("problem", ""),
        policy_artifact=policy_artifact,
        route=route,
        parsed=state_value(state, "parsed", {}),
    )
    compiled_answer = _final_answer_from_compiler_artifact(compiler_artifact)
    final_answer = compiled_answer if allow_best_effort and compiled_answer != "UNKNOWN" else "UNKNOWN"
    final_response = final_answer
    final_solve_state = (
        record_unknown_cause(
            state_value(state, "solve_state", {}) or {},
            "recovery_budget_exhausted_or_unverified",
            detail="Finalization did not have a verified submission path.",
        )
        if final_response == "UNKNOWN"
        else state_value(state, "solve_state", {}) or {}
    )
    structured_result = {
        "final_answer": final_answer,
        "answer": final_response,
        "source": "system_fallback" if final_answer != "UNKNOWN" else "finalization_rejected",
        "conclusions_count": 0,
        "compiler_artifact": compiler_artifact,
        "policy_status": str(policy_artifact.get("status", "partial")),
        "policy_method": str(policy_artifact.get("method", "unknown")),
        "policy_confidence": min(0.35, float(policy_artifact.get("confidence", 0.0) or 0.0)),
        "metadata": {
            "finalization_source": "system_fallback" if final_answer != "UNKNOWN" else "finalization_rejected",
            "conclusions_count": 0,
            "answer_formatter_used": bool(policy_artifact.get("answer_formatter_used")),
        },
    }
    finalize_event = {
        "step": "finalize",
        "event_type": "answer_finalized",
        "content": {
            "source": "system_fallback" if final_answer != "UNKNOWN" else "finalization_rejected",
            "conclusions_count": 0,
            "verification_status": state_value(state, "verification_status", "pending"),
            "answer_valid": bool(final_response and final_response != "UNKNOWN"),
            "final_answer": final_response,
        },
    }
    return {
        "final_response": final_response,
        "structured_result": structured_result,
        "solve_state": final_solve_state,
        "trace": [finalize_event],
    }


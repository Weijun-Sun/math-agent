# OpenAI-Math 证明结束节点：按配置从已验证证明或完整证明提交生成最终输出。
from __future__ import annotations

from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.proof import compile_verified_proof

from ..state import NodeResult, merge_solve_state, record_unknown_cause, state_value


def proof_finalize_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    raw = state_value(state, "verified_conclusions", {}) or {}
    if isinstance(raw, dict):
        verified = [item for item in raw.values() if isinstance(item, dict) and item.get("status") == "verified"]
    else:
        verified = [item for item in raw if isinstance(item, dict) and item.get("status") == "verified"]
    parsed = state_value(state, "parsed", {}) or {}
    # Proof results are admitted by the same deterministic nonempty gate as
    # other step artifacts. There is no LLM proof-verification mode.
    verification_enabled = False
    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    plan = solve_state.get("plan_state", {}) if isinstance(solve_state, dict) else {}
    plan_steps = plan.get("steps", {}) if isinstance(plan, dict) else {}
    staged_complete = bool(plan_steps) and all(
        isinstance(step, dict)
        and str(step.get("status") or "").lower() == "completed"
        for step in plan_steps.values()
    )
    staged_submission_ready = bool(
        not bool(solve_state.get("planning_enabled"))
        or (staged_complete and bool(solve_state.get("final_submission_ready")))
    )
    direct_submissions = [
        item for item in list(state_value(state, "proof_submissions", []) or [])
        if isinstance(item, dict)
    ]
    formatted_candidates = [
        item
        for item in list(state_value(state, "compiled_candidates", []) or [])
        if isinstance(item, dict) and not bool(item.get("contradicted"))
    ]
    formatted_answer = max(
        (
            str(item.get("answer") or item.get("content") or "").strip()
            for item in formatted_candidates
        ),
        key=len,
        default="",
    )
    if formatted_answer.upper() in {"UNKNOWN", "NONE", "NULL", "N/A"}:
        formatted_answer = ""
    if formatted_answer and staged_submission_ready:
        candidate = max(
            formatted_candidates,
            key=lambda item: len(str(item.get("answer") or item.get("content") or "")),
        )
        compiled = dict(candidate.get("compiled_artifact", {}) or {})
        compiled.update({
            "answer": formatted_answer,
            "answer_valid": True,
            "source": "answer_formatter",
        })
        answer = formatted_answer
        source = "formatted_proof"
        confidence = 0.5
        conclusions_count = len(direct_submissions or verified)
    elif verified:
        compiled = compile_verified_proof(verified, parsed=parsed)
        answer = str(compiled.get("answer") or "").strip() or "UNKNOWN"
        source = "verified_proof" if compiled.get("answer_valid") else "proof_compilation_failed"
        confidence = 1.0 if compiled.get("answer_valid") else 0.0
        conclusions_count = len(verified)
    elif not verification_enabled and direct_submissions and staged_submission_ready:
        compilable = [{**item, "status": "verified"} for item in direct_submissions]
        compiled = compile_verified_proof(compilable, parsed=parsed)
        compiled["source"] = "formatted_proof"
        for part in compiled.get("parts", []):
            if isinstance(part, dict) and part.get("status") == "verified":
                part["status"] = "formatted"
        answer = str(compiled.get("answer") or "").strip() or "UNKNOWN"
        source = "formatted_proof" if compiled.get("answer_valid") else "proof_compilation_failed"
        confidence = 0.5 if compiled.get("answer_valid") else 0.0
        conclusions_count = len(direct_submissions)
    else:
        compiled = {
            "answer": "UNKNOWN",
            "parts": [],
            "part_count": 0,
            "missing_parts": [],
            "answer_valid": False,
            "source": "proof_verification_failed",
        }
        answer = "UNKNOWN"
        source = "proof_verification_failed"
        confidence = 0.0
        conclusions_count = 0
    answer_valid = (
        bool(compiled.get("answer_valid"))
        and answer != "UNKNOWN"
        and staged_submission_ready
    )
    proof_obligations = list(state_value(state, "proof_obligations", []) or [])
    unresolved_obligations = [
        item
        for item in proof_obligations
        if isinstance(item, dict) and str(item.get("status") or "").strip().lower() != "closed"
    ]
    effective_unresolved = (
        []
        if answer_valid
        else unresolved_obligations
        or ["All planned proof steps must pass final verification."]
    )
    if not answer_valid:
        cause = (
            "root_obligation_unclosed"
            if effective_unresolved
            else "no_verified_result"
        )
        solve_state = record_unknown_cause(
            solve_state,
            cause,
            detail="; ".join(str(item) for item in effective_unresolved[:4]),
        )
    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        proof_obligations=proof_obligations,
        unresolved_obligations=effective_unresolved,
    )
    structured_result = {
        "final_answer": answer,
        "answer": answer,
        "source": source,
        "conclusions_count": conclusions_count,
        "compiler_artifact": compiled,
        "proof_obligations": proof_obligations,
        "unresolved_obligations": effective_unresolved,
        "policy_status": ("verified" if verification_enabled else "formatted") if answer_valid else "failed",
        "policy_method": "proof_workflow",
        "policy_confidence": confidence,
        "metadata": {
            "selected_workflow": "proof",
            "finalization_source": source,
            "conclusions_count": conclusions_count,
            "verification_status": "enabled" if verification_enabled else "disabled",
        },
    }
    return {
        "final_response": answer,
        "structured_result": structured_result,
        "solve_state": solve_state,
        "trace": [
            {
                "step": "proof_finalize",
                "event_type": "proof_finalized" if answer_valid else "proof_finalization_rejected",
                "content": {
                    "source": source,
                    "conclusions_count": conclusions_count,
                    "verification_status": "enabled" if verification_enabled else "disabled",
                    "answer_valid": answer_valid,
                    "unresolved_obligation_count": len(unresolved_obligations) if not answer_valid else 0,
                    "final_answer": answer,
                },
            }
        ],
    }


__all__ = ["proof_finalize_node"]

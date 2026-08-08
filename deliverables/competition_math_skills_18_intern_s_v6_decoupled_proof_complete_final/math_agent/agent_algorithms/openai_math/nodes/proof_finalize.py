# OpenAI-Math 证明结束节点：按配置从已验证证明或完整证明提交生成最终输出。
from __future__ import annotations

from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.proof import compile_verified_proof

from ..state import NodeResult, state_value


def proof_finalize_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    raw = state_value(state, "verified_conclusions", {}) or {}
    if isinstance(raw, dict):
        verified = [item for item in raw.values() if isinstance(item, dict) and item.get("status") == "verified"]
    else:
        verified = [item for item in raw if isinstance(item, dict) and item.get("status") == "verified"]
    parsed = state_value(state, "parsed", {}) or {}
    verification_enabled = bool(agent.config.enable_verifier)
    direct_submissions = [
        item for item in list(state_value(state, "proof_submissions", []) or [])
        if isinstance(item, dict)
    ]
    if verified:
        compiled = compile_verified_proof(verified, parsed=parsed)
        answer = str(compiled.get("answer") or "").strip() or "UNKNOWN"
        source = "verified_proof" if compiled.get("answer_valid") else "proof_compilation_failed"
        confidence = 1.0 if compiled.get("answer_valid") else 0.0
        conclusions_count = len(verified)
    elif not verification_enabled and direct_submissions:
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
    answer_valid = bool(compiled.get("answer_valid")) and answer != "UNKNOWN"
    structured_result = {
        "final_answer": answer,
        "answer": answer,
        "source": source,
        "conclusions_count": conclusions_count,
        "compiler_artifact": compiled,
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
        "trace": [
            {
                "step": "proof_finalize",
                "event_type": "proof_finalized" if answer_valid else "proof_finalization_rejected",
                "content": {
                    "source": source,
                    "conclusions_count": conclusions_count,
                    "verification_status": "enabled" if verification_enabled else "disabled",
                    "answer_valid": answer_valid,
                    "final_answer": answer,
                },
            }
        ],
    }


__all__ = ["proof_finalize_node"]

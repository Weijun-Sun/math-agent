"""Integrate verified plan artifacts into a final candidate."""

from __future__ import annotations

from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.answering import compiler as answer_compiler
from math_agent.agent_algorithms.openai_math.planning.models import plan_state_from_dict

from ..state import (
    NodeResult,
    merge_solve_state,
    parsed_problem_from_graph_state,
    route_from_graph_state,
    safe_int,
    state_value,
)


def integrate_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Convert verified artifacts into verified conclusions and one compiled candidate."""

    del agent
    solve_state = _solve_state(state)
    plan = plan_state_from_dict(solve_state.get("plan_state"))
    parsed = parsed_problem_from_graph_state(state)
    route = route_from_graph_state(state)
    admitted_artifacts = [
        artifact
        for artifact in plan.artifacts.values()
        if str(artifact.status).strip().lower() in {"verified", "usable"}
    ]
    if not admitted_artifacts:
        failure = {
            "type": "integration_failed",
            "message": "No verified plan artifacts were available for integration.",
        }
        updated = merge_solve_state(
            solve_state,
            current_phase="integration_failed",
            planning_decision="replan",
            errors=[failure],
        )
        return {
            "solve_state": updated,
            "trace": [{"step": "integrate", "event_type": "integration_failed", "content": failure}],
        }

    conclusions = [
        _artifact_to_conclusion(artifact, index)
        for index, artifact in enumerate(admitted_artifacts, start=1)
    ]
    compiled_artifact, compiler_event = answer_compiler.compile_from_verified_conclusions(
        problem=state.get("problem", ""),
        conclusions=conclusions,
        route=route,
        parsed=parsed,
    )
    answer = str(compiled_artifact.get("answer") or "").strip()
    candidate = {
        "round": safe_int(state_value(state, "round_id", 0), 0),
        "candidate_id": 0,
        "source": "integrator",
        "raw_response": "",
        "policy_artifact": {
            "action": "submit_answer",
            "conclusions": conclusions,
            "answer_formatter_used": False,
            "status": "verified",
            "method": "plan_integrator",
            "confidence": 1.0,
        },
        "compiled_artifact": compiled_artifact,
        "tool_feedback": list(state_value(state, "tool_feedback", []) or []),
        "content": answer,
        "answer": answer,
        "answer_valid": bool(compiled_artifact.get("answer_valid", False)),
        "precheck_valid": bool(compiled_artifact.get("answer_valid", False)),
        "failure_type": "" if compiled_artifact.get("answer_valid", False) else "integration_failed",
        "route_subject": route.subject,
        "route_subfield": route.subfield,
        "answer_formatter_used": False,
    }
    verified_conclusion_map = {
        str(item["conclusion_id"]): item
        for item in conclusions
        if item.get("conclusion_id") and item.get("status") == "verified"
    }
    working_conclusion_map = {
        str(item["conclusion_id"]): item
        for item in conclusions
        if item.get("conclusion_id") and item.get("status") == "working"
    }
    proof_submissions = [
        {
            "part_id": item["part_id"],
            "statement": item.get("statement", ""),
            "proof": item.get("proof", item.get("content", "")),
            "content": item.get("content", ""),
            "tool_ids": list(item.get("tool_ids", []) or []),
            "depends_on": list(item.get("depends_on", []) or []),
        }
        for item in conclusions
    ]
    updated = merge_solve_state(
        solve_state,
        current_phase="integration",
        planning_decision="integrated",
        replan_requested=False,
        verified_conclusions=verified_conclusion_map,
        working_conclusions=working_conclusion_map,
        conclusions=verified_conclusion_map,
        compiled_candidates=[candidate],
        policy_candidates=[candidate],
        attempts=[candidate],
        selected_candidate=candidate,
        best_observed_candidate=candidate,
        policy_artifact=candidate["policy_artifact"],
        policy_action="submit_answer",
        policy_candidate_answer=answer,
        proof_submissions=proof_submissions,
        proof_candidate={"source": "integrator", "parts": proof_submissions},
    )
    return {
        "solve_state": updated,
        "trace": [
            {
                "step": "integrate",
                "event_type": "integration_completed",
                "content": {
                    "verified_artifact_count": sum(
                        1 for item in admitted_artifacts if item.status == "verified"
                    ),
                    "working_artifact_count": sum(
                        1 for item in admitted_artifacts if item.status == "usable"
                    ),
                    "conclusion_count": len(conclusions),
                    "answer_valid": bool(compiled_artifact.get("answer_valid", False)),
                    "compiler": compiler_event,
                },
            }
        ],
    }


def _artifact_to_conclusion(artifact: Any, index: int) -> Dict[str, Any]:
    verification = artifact.verification if isinstance(getattr(artifact, "verification", None), dict) else {}
    content = str(getattr(artifact, "content", "") or "").strip()
    evidence_ids = list(getattr(artifact, "evidence_ids", []) or [])
    deps = list(getattr(artifact, "depends_on_steps", []) or [])
    artifact_type = str(getattr(artifact, "artifact_type", "") or "logical").strip() or "logical"
    role = "computed" if evidence_ids else "inferred"
    if artifact_type == "fact" and not evidence_ids:
        role = "logical"
    trust_status = (
        "verified" if str(getattr(artifact, "status", "")).lower() == "verified"
        else "working"
    )
    return {
        "conclusion_id": str(getattr(artifact, "artifact_id", "") or f"conclusion_{index}"),
        # Step verifiers commonly use part_id=1 for each independently
        # reviewed local artifact. At final integration those local IDs share
        # one namespace, so use the verified topological order to avoid
        # silently dropping later steps as duplicate answer parts.
        "part_id": index,
        "role": role,
        "conclusion_type": artifact_type,
        "content": content,
        "statement": str(verification.get("statement") or ""),
        "proof": content,
        "tool_ids": evidence_ids,
        "depends_on": deps,
        "status": trust_status,
        "trust_status": trust_status,
        "verification_strength": (
            "verified" if trust_status == "verified" else "unverified_working"
        ),
        "source_step": str(getattr(artifact, "source_step", "") or ""),
        "plan_version": int(getattr(artifact, "plan_version", 0) or 0),
        "answer_formatter_used": False,
    }


def _solve_state(state: Dict[str, Any]) -> Dict[str, Any]:
    value = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


__all__ = ["integrate_node"]

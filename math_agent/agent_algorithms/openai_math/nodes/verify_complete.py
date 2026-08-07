"""Verify that the complete staged plan is ready for final submission."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.planning.models import plan_state_from_dict
from math_agent.agent_algorithms.openai_math.knowledge_state import add_edge
from math_agent.agent_algorithms.openai_math.solve_graph import SolveGraphManager

from ..state import NodeResult, merge_solve_state, refresh_remaining_budget


def verify_complete_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Apply the deterministic nonempty gate before answer integration."""

    del agent
    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    if not isinstance(solve_state, dict):
        solve_state = {}
    plan = plan_state_from_dict(solve_state.get("plan_state"))
    deterministic = _deterministic_complete(plan, solve_state, allow_working=True)
    deterministic_signature = _verification_signature(plan, deterministic)
    previous_signature = str(solve_state.get("final_verification_signature") or "")
    stall_count = int(solve_state.get("final_verification_stall_count", 0) or 0)
    stall_count = stall_count + 1 if deterministic_signature == previous_signature else 0
    gate_result = {
        "valid": bool(deterministic["valid"]),
        "status": "passed" if deterministic["valid"] else "blocked",
        "issues": list(deterministic.get("issues", []) or []),
        "repair_hint": "",
        "verification_type": "deterministic_nonempty",
    }
    accepted = bool(deterministic["valid"])
    failures = 0 if accepted else 1
    if accepted:
        status = "passed"
        decision = "integrate"
    else:
        status = "blocked"
        decision = "finalize_unverified"

    graph_manager = SolveGraphManager(solve_state.get("solution_graph"))
    solution_graph = graph_manager.snapshot()
    active_plan_id = str(solution_graph.get("active_plan_id") or "")
    if accepted and active_plan_id in solution_graph.get("nodes", {}):
        solution_graph = graph_manager.set_plan_status(
            plan_id=active_plan_id,
            status="completed",
        )
    elif not accepted:
        solution_graph, failure_id = graph_manager.add_failure(
            step_id="",
            plan_version=plan.version,
            reason="deterministic final gate failed",
            issues=list(deterministic.get("issues", []) or []),
            attempt=failures,
        )
        if active_plan_id:
            add_edge(solution_graph, active_plan_id, f"failure:{failure_id}", "failed_with")

    updated = merge_solve_state(
        solve_state,
        current_phase="final_verification_passed" if accepted else "final_verification_failed",
        final_verification_status=status,
        final_verifier_transport_status="none",
        final_submission_ready=accepted,
        final_verification_failures=failures,
        final_verification_signature=deterministic_signature,
        final_verification_stall_count=stall_count,
        final_verifier_protocol_failures={},
        final_verification_arbitrations=0,
        final_verification_panel_state={},
        planning_decision=decision,
        verification_report={
            "scope": "complete_plan",
            "passed": accepted,
            "deterministic": deterministic,
            "gate": gate_result,
            "current_artifact_ids": deterministic.get("current_artifact_ids", []),
            "historical_artifact_count": deterministic.get("historical_artifact_count", 0),
            "blockers": list(deterministic.get("issues", []) or []),
            "state_signature": deterministic_signature,
        },
        repair_hint="",
        solution_graph=solution_graph,
        graph_version=int(solution_graph.get("version", 0) or 0),
    )
    updated = refresh_remaining_budget(updated)
    return {
        "solve_state": updated,
        "trace": [{
            "step": "verify_complete",
            "event_type": "final_verification_passed" if accepted else "final_verification_failed",
            "content": {
                "passed": accepted,
                "failure_count": failures,
                "deterministic": deterministic,
                "issues": list(deterministic.get("issues", []) or []),
                "verification_type": "deterministic_nonempty",
            },
        }],
    }


def after_verify_complete(agent: Any, state: Dict[str, Any]) -> str:
    del agent
    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    status = str((solve_state or {}).get("final_verification_status") or "").lower()
    if status == "passed" and bool((solve_state or {}).get("final_submission_ready")):
        # Final verification already approved the current verified Artifact
        # frontier. Compile it deterministically instead of asking the main
        # LLM to submit the same answer again without provenance.
        return "integrate"
    if str((solve_state or {}).get("final_verifier_transport_status") or "none") == "blocked":
        return "finalize"
    if str((solve_state or {}).get("planning_decision") or "").lower() == "finalize_unverified":
        return "finalize"
    if str((solve_state or {}).get("planning_decision") or "").lower() == "retry_final_verification":
        return "verify_complete"
    plan_state = dict((solve_state or {}).get("plan_state", {}) or {})
    used_replans = max(
        int((solve_state or {}).get("used_replans", 0) or 0),
        int(plan_state.get("replan_count", 0) or 0),
    )
    max_replans = max(0, int((solve_state or {}).get("max_replans", 0) or 0))
    if max_replans <= 0 or used_replans >= max_replans:
        return "finalize"
    return "plan"


def _verification_signature(plan: Any, deterministic: Dict[str, Any]) -> str:
    payload = {
        "plan_id": str(plan.plan_id or ""),
        "plan_version": int(plan.version or 0),
        "current_artifact_ids": list(deterministic.get("current_artifact_ids", []) or []),
        "issues": [
            {
                "type": item.get("type", ""),
                "step_id": item.get("step_id", ""),
                "artifact_id": item.get("artifact_id", ""),
            }
            for item in deterministic.get("issues", [])
            if isinstance(item, dict)
        ],
    }
    return hashlib.sha256(
        json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()


def _deterministic_complete(
    plan: Any,
    solve_state: Dict[str, Any],
    *,
    allow_working: bool = False,
) -> Dict[str, Any]:
    """Check only lifecycle integrity and the presence of usable content."""

    del solve_state, allow_working
    issues: list[Dict[str, str]] = []
    current_artifacts: list[Any] = []
    current_artifact_ids: list[str] = []
    if not plan.steps:
        issues.append({"type": "missing_plan", "message": "No staged plan is available."})
    if any(step.status not in {"completed", "abandoned"} for step in plan.steps.values()):
        issues.append({"type": "incomplete_plan", "message": "Not all plan steps are completed."})
    for step_id, step in plan.steps.items():
        if step.status == "abandoned":
            continue
        selected_id = str(
            step.current_artifact_id or step.current_verified_artifact_id or ""
        ).strip()
        selected = plan.artifacts.get(selected_id) if selected_id else None
        admitted_statuses = {"verified", "usable"}
        if not (
            selected is not None
            and selected.source_step == step_id
            and selected.status in admitted_statuses
            and selected.lifecycle_status not in {"archived", "superseded", "revoked"}
        ):
            candidates = [
                artifact
                for artifact in plan.artifacts.values()
                if artifact.source_step == step_id
                and artifact.status in admitted_statuses
                and artifact.lifecycle_status not in {"archived", "superseded", "revoked"}
            ]
            selected = candidates[-1] if candidates else None
        if selected is None:
            issues.append({
                "type": "missing_usable_artifact",
                "message": f"Step {step_id} has no current usable artifact.",
                "step_id": step_id,
            })
            continue
        content = str(selected.content or "").strip()
        if not content or content.upper() in {"UNKNOWN", "NONE", "NULL", "N/A"}:
            issues.append({
                "type": "empty_artifact",
                "message": f"Step {step_id} has no nonempty result.",
                "step_id": step_id,
                "artifact_id": selected.artifact_id,
            })
            continue
        current_artifacts.append(selected)
        current_artifact_ids.append(selected.artifact_id)
    if plan.steps and not current_artifacts:
        issues.append({"type": "empty_result_set", "message": "No usable step result is available."})
    return {
        "valid": not issues,
        "issues": issues,
        "current_artifact_ids": current_artifact_ids,
        "historical_artifact_count": max(0, len(plan.artifacts) - len(current_artifacts)),
    }


__all__ = ["after_verify_complete", "verify_complete_node"]

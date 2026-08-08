"""Verify that the complete staged plan is ready for final submission."""

from __future__ import annotations

from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.reasoning import progress_context
from math_agent.agent_algorithms.openai_math.planning.models import plan_state_from_dict
from math_agent.agent_algorithms.openai_math.knowledge_state import (
    add_edge,
    normalize_solution_graph,
    record_failure,
)
from ..discovery_mode import DISCOVERY_MODE, discovery_completion_issues
from ..verification_panel import run_verification_panel

from ..state import NodeResult, merge_solve_state, refresh_remaining_budget


def verify_complete_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Ask the verifier whether all completed steps collectively answer the problem."""

    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    if not isinstance(solve_state, dict):
        solve_state = {}
    plan = plan_state_from_dict(solve_state.get("plan_state"))
    deterministic = _deterministic_complete(plan, solve_state)
    verifier_result = {
        "valid": True,
        "protocol_ok": True,
        "issues": [],
        "repair_hint": "",
    }
    verifier_enabled = bool(getattr(agent.config, "enable_final_verifier", True))
    if deterministic["valid"] and verifier_enabled:
        context = progress_context.build_final_verifier_context(
            {**state, "solve_state": solve_state}
        )
        verifier_result = run_verification_panel(agent, context)
        verifier_result = {
            **verifier_result,
            "valid": bool(verifier_result.get("valid")),
            "status": str(verifier_result.get("status") or "uncertain"),
        }

    transport_failed = bool(
        deterministic["valid"]
        and verifier_enabled
        and not verifier_result.get("protocol_ok", False)
    )
    protocol_failures = dict(
        solve_state.get("final_verifier_protocol_failures", {}) or {}
    )
    protocol_failure_count = int(protocol_failures.get("complete", 0) or 0)
    deterministic_discovery_failure = bool(
        solve_state.get("problem_mode") == DISCOVERY_MODE
        and not deterministic["valid"]
    )
    if deterministic_discovery_failure:
        status = "incomplete"
        decision = "replan"
        failures += 1
        transport_status = "none"
        verifier_result = {
            **verifier_result,
            "valid": False,
            "status": "incomplete",
            "issues": list(deterministic.get("issues", []) or []),
            "repair_hint": "Close every discovery proof obligation and retain a proved candidate before final submission.",
        }
    elif transport_failed:
        protocol_failure_count += 1
        protocol_failures["complete"] = protocol_failure_count
    else:
        protocol_failures.pop("complete", None)

    accepted = bool(
        deterministic["valid"]
        and verifier_result.get("valid")
        and not transport_failed
    )
    failures = int(solve_state.get("final_verification_failures", 0) or 0)
    if transport_failed:
        status = "uncertain" if protocol_failure_count < 2 else "blocked"
        decision = (
            "retry_final_verification"
            if protocol_failure_count < 2
            else "finalize_unverified"
        )
        transport_status = "retry" if protocol_failure_count < 2 else "blocked"
    elif accepted:
        status = "passed"
        decision = "integrate"
        failures = 0
        transport_status = "none"
    else:
        failures += 1
        review_status = str(verifier_result.get("status") or "uncertain").strip().lower()
        if review_status not in {"rejected", "incomplete", "uncertain"}:
            review_status = "uncertain"
        status = "blocked" if failures >= 2 else review_status
        decision = "retry_final_verification" if failures < 2 else "replan"
        transport_status = "none"

    solution_graph = normalize_solution_graph(solve_state.get("solution_graph"))
    active_plan_id = str(solution_graph.get("active_plan_id") or "")
    if accepted and active_plan_id in solution_graph.get("nodes", {}):
        solution_graph["nodes"][active_plan_id]["status"] = "completed"
    elif not accepted:
        solution_graph, failure_id = record_failure(
            solution_graph,
            step_id="",
            plan_version=plan.version,
            reason=str(verifier_result.get("repair_hint") or "final verification failed"),
            issues=list(verifier_result.get("issues", []) or []),
            attempt=failures,
        )
        if active_plan_id:
            add_edge(solution_graph, active_plan_id, f"failure:{failure_id}", "failed_with")

    updated = merge_solve_state(
        solve_state,
        current_phase="final_verification_passed" if accepted else "final_verification_failed",
        final_verification_status=status,
        final_verifier_transport_status=transport_status,
        final_submission_ready=accepted,
        final_verification_failures=failures,
        final_verifier_protocol_failures=protocol_failures,
        planning_decision=decision,
        verification_report={
            "scope": "complete_plan",
            "passed": accepted,
            "deterministic": deterministic,
            "llm": verifier_result,
        },
        repair_hint=str(verifier_result.get("repair_hint") or "").strip(),
        solution_graph=solution_graph,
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
                "issues": list(verifier_result.get("issues", []) or []),
                "transport_failed": transport_failed,
                "review_panel": verifier_result,
            },
        }],
    }


def after_verify_complete(agent: Any, state: Dict[str, Any]) -> str:
    del agent
    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    status = str((solve_state or {}).get("final_verification_status") or "").lower()
    if status == "passed" and bool((solve_state or {}).get("final_submission_ready")):
        return "reason"
    if str((solve_state or {}).get("final_verifier_transport_status") or "none") == "blocked":
        return "finalize"
    if str((solve_state or {}).get("planning_decision") or "").lower() == "retry_final_verification":
        return "verify_complete"
    return "plan"


def _deterministic_complete(plan: Any, solve_state: Dict[str, Any]) -> Dict[str, Any]:
    issues: list[Dict[str, str]] = []
    if not plan.steps:
        issues.append({"type": "missing_plan", "message": "No staged plan is available."})
    if plan.steps and any(step.status != "completed" for step in plan.steps.values()):
        issues.append({"type": "incomplete_plan", "message": "Not all plan steps are completed."})
    if not solve_state.get("P_solving_steps"):
        issues.append({"type": "missing_solving_steps", "message": "No verified solving steps are recorded."})
    if plan.steps and not solve_state.get("fact_ledger"):
        issues.append({"type": "missing_fact_ledger", "message": "No verified facts are recorded."})
    if any(artifact.status != "verified" for artifact in plan.artifacts.values()):
        issues.append({"type": "unverified_artifact", "message": "A plan artifact is not verified."})
    issues.extend(discovery_completion_issues(solve_state))
    return {"valid": not issues, "issues": issues}


__all__ = ["after_verify_complete", "verify_complete_node"]

"""Verify that the complete staged plan is ready for final submission."""

from __future__ import annotations

import json
from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.reasoning import progress_context
from math_agent.agent_algorithms.openai_math.planning.models import plan_state_from_dict

from .reason import model_response_trace
from .verify_step import _parse_verifier_response
from ..state import NodeResult, merge_solve_state, refresh_remaining_budget


def verify_complete_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Ask the verifier whether all completed steps collectively answer the problem."""

    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    if not isinstance(solve_state, dict):
        solve_state = {}
    plan = plan_state_from_dict(solve_state.get("plan_state"))
    deterministic = _deterministic_complete(plan, solve_state)
    verifier_response = None
    verifier_result = {
        "valid": True,
        "protocol_ok": True,
        "issues": [],
        "repair_hint": "",
    }
    verifier = getattr(agent, "openai_step_verifier_agent", None)
    verifier_enabled = bool(getattr(agent.config, "enable_final_verifier", True))
    if deterministic["valid"] and verifier_enabled and not verifier:
        verifier_result = {
            "valid": False,
            "protocol_ok": False,
            "issues": [{"type": "final_verifier_unavailable", "message": "Final verifier is not configured."}],
            "repair_hint": "Configure the final verifier before submitting an answer.",
        }
    elif deterministic["valid"] and verifier_enabled and verifier:
        try:
            context = progress_context.build_final_verifier_context(
                {**state, "solve_state": solve_state}
            )
            verifier_response = verifier(
                _build_prompt(context),
                temperature=float(getattr(agent.config, "step_verifier_temperature", 0.0)),
                max_tokens=int(getattr(agent.config, "final_verifier_max_tokens", 2048)),
                thinking_mode=bool(
                    getattr(agent.config, "final_verifier_thinking_mode", False)
                ),
            )
            verifier_result = _parse_verifier_response(verifier_response.content or "")
        except Exception as exc:
            verifier_result = {
                "valid": False,
                "protocol_ok": False,
                "issues": [{"type": "final_verifier_request_failed", "message": f"{type(exc).__name__}: {exc}"}],
                "repair_hint": "Final verification request failed.",
            }

    accepted = bool(deterministic["valid"] and verifier_result.get("valid"))
    failures = int(solve_state.get("final_verification_failures", 0) or 0)
    if accepted:
        status = "passed"
        decision = "integrate"
        failures = 0
    else:
        failures += 1
        status = "failed"
        decision = "retry_final_verification" if failures < 2 else "replan"

    updated = merge_solve_state(
        solve_state,
        current_phase="final_verification_passed" if accepted else "final_verification_failed",
        final_verification_status=status,
        final_submission_ready=accepted,
        final_verification_failures=failures,
        planning_decision=decision,
        verification_report={
            "scope": "complete_plan",
            "passed": accepted,
            "deterministic": deterministic,
            "llm": verifier_result,
        },
        repair_hint=str(verifier_result.get("repair_hint") or "").strip(),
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
                "model": model_response_trace(verifier_response),
            },
        }],
    }


def after_verify_complete(agent: Any, state: Dict[str, Any]) -> str:
    del agent
    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    status = str((solve_state or {}).get("final_verification_status") or "").lower()
    if status == "passed" and bool((solve_state or {}).get("final_submission_ready")):
        return "reason"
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
    if any(artifact.status != "verified" for artifact in plan.artifacts.values()):
        issues.append({"type": "unverified_artifact", "message": "A plan artifact is not verified."})
    return {"valid": not issues, "issues": issues}


def _build_prompt(context: Dict[str, Any]) -> str:
    return (
        "You are the final completeness verifier. Judge only whether the supplied verified "
        "plan steps collectively solve every requirement of the original problem. "
        "Do not solve the problem or write a final answer. Return one JSON object with "
        "valid (boolean), issues (array), and repair_hint (string). Set valid=true only "
        "when every requirement is covered by the recorded verified steps.\n"
        f"{json.dumps(context, ensure_ascii=False, default=str)}"
    )


__all__ = ["after_verify_complete", "verify_complete_node"]

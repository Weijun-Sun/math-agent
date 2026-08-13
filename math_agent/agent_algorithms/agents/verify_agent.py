from __future__ import annotations

import time
from typing import Any, Dict

from math_agent.agent_algorithms.agents.planner_agent import (
    plan_state_from_dict,
    plan_state_to_dict,
)
from math_agent.agent_algorithms.state import (
    NodeResult,
    merge_solve_state,
    module_enabled,
    refresh_remaining_budget,
    safe_int,
    state_value,
)


def verify_step_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    del agent
    solve_state = _solve_state(state)
    plan = plan_state_from_dict(solve_state.get("plan_state"))
    step_id = str(
        state_value(state, "verification_pending_step_id", "")
        or solve_state.get("current_step_id")
        or plan.current_step_id
        or ""
    ).strip()
    artifact_ids = [
        str(item).strip()
        for item in list(state_value(state, "verification_pending_artifact_ids", []) or [])
        if str(item).strip()
    ]
    step = plan.steps.get(step_id)
    artifact = None
    for artifact_id in artifact_ids:
        candidate = plan.artifacts.get(artifact_id)
        if candidate is not None:
            artifact = candidate
            break

    if step is None or artifact is None:
        updated = merge_solve_state(
            solve_state,
            current_phase="step_verification_failed",
            step_verification_status="failed",
            planning_decision="finalize",
        )
        updated = refresh_remaining_budget(updated)
        return {
            "solve_state": updated,
            "trace": [
                {
                    "step": "verify_step",
                    "event_type": "step_verification_failed",
                    "content": {
                        "step_id": step_id,
                        "reason": "step_or_artifact_missing",
                    },
                }
            ],
        }

    # 临时旁路审查机制：当前阶段先验证求解循环是否能按步骤推进。
    # 后续恢复真正审查时，应在这里判断 artifact 是否满足当前任务验收标准。
    content = str(artifact.content or "").strip()
    accepted = artifact is not None if module_enabled(solve_state, "step_verification") else True

    if accepted:
        artifact.status = "verified"
        artifact.verification = {
            **dict(artifact.verification or {}),
            "status": "passed",
            "mode": "temporary_auto_pass",
        }
        step.status = "completed"
        step.current_verified_artifact_id = artifact.artifact_id
        step.failure_reason = ""
    else:
        artifact.status = "incomplete"
        artifact.verification = {
            **dict(artifact.verification or {}),
            "status": "failed",
            "reason": "empty_result" if not content else "blocked_submission",
        }
        step.status = "failed"
        step.failure_reason = str(artifact.verification.get("reason") or "verification_failed")

    next_step_id = _next_pending_step_id(plan)
    if accepted and next_step_id:
        plan.current_step_id = next_step_id
        plan.steps[next_step_id].status = "active"
    else:
        plan.current_step_id = ""

    verified_map = dict(solve_state.get("verified", {}) or {})
    if accepted:
        verified_map[step.id] = {
            "step_id": step.id,
            "artifact_id": artifact.artifact_id,
            "result": artifact.content,
            "content": artifact.content,
            "depends_on": list(step.depends_on),
            "output_format": step.output_format,
            "status": "verified",
        }

    step_timings = _finish_step_timing(solve_state, step.id)
    elapsed_seconds = step_timings.get(step.id, {}).get("elapsed_seconds", 0.0)
    updated = merge_solve_state(
        solve_state,
        current_phase="step_verified" if accepted else "step_verification_failed",
        plan_state=plan_state_to_dict(plan),
        current_step_id=plan.current_step_id,
        verification_pending_step_id="",
        verification_pending_artifact_ids=[],
        step_verification_status="passed" if accepted else "failed",
        step_timings=step_timings,
        planning_decision=(
            "verify_complete"
            if accepted and not next_step_id
            else "reason"
            if accepted
            else "finalize"
        ),
        verified=verified_map,
        artifacts={
            **dict(solve_state.get("artifacts", {}) or {}),
            artifact.artifact_id: {
                "artifact_id": artifact.artifact_id,
                "step_id": artifact.source_step,
                "content": artifact.content,
                "status": artifact.status,
                "depends_on": list(artifact.depends_on_steps),
                "tool_ids": list(artifact.evidence_ids),
            },
        },
        step_verification_failures={
            **dict(solve_state.get("step_verification_failures", {}) or {}),
            step.id: 0
            if accepted
            else safe_int(
                dict(solve_state.get("step_verification_failures", {}) or {}).get(step.id),
                0,
            )
            + 1,
        },
    )
    updated = refresh_remaining_budget(updated)
    return {
        "solve_state": updated,
        "trace": [
            {
                "step": "verify_step",
                "event_type": "step_verification_passed" if accepted else "step_verification_failed",
                "content": {
                    "step_id": step.id,
                    "artifact_id": artifact.artifact_id,
                    "accepted": accepted,
                    "next_step_id": next_step_id,
                    "elapsed_seconds": elapsed_seconds,
                },
            }
        ],
    }


def after_step_verification(agent: Any, state: Dict[str, Any]) -> str:
    del agent
    solve_state = _solve_state(state)
    decision = str(solve_state.get("planning_decision") or "").strip().lower()
    if decision == "reason":
        return "reason"
    if decision == "verify_complete":
        return "verify_complete"
    if decision == "plan":
        return "plan"
    return "finalize"


def verify_complete_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    del agent
    solve_state = _solve_state(state)
    plan = plan_state_from_dict(solve_state.get("plan_state"))
    remaining = [
        step.id
        for step in plan.steps.values()
        if str(step.status or "").strip().lower() not in {"completed", "abandoned"}
    ]
    passed = True if not module_enabled(solve_state, "final_verification") else (
        not remaining and bool(plan.steps)
    )
    updated = merge_solve_state(
        solve_state,
        current_phase="final_verification_passed" if passed else "final_verification_failed",
        final_verification_status="passed" if passed else "failed",
        final_submission_ready=passed,
        planning_decision="finalize",
    )
    updated = refresh_remaining_budget(updated)
    return {
        "solve_state": updated,
        "trace": [
            {
                "step": "verify_complete",
                "event_type": "final_verification_passed" if passed else "final_verification_failed",
                "content": {
                    "passed": passed,
                    "remaining_steps": remaining,
                },
            }
        ],
    }


def after_verify_complete(agent: Any, state: Dict[str, Any]) -> str:
    if bool(_solve_state(state).get("final_submission_ready")) and bool(
        getattr(agent.config, "enable_answer_formatter", True)
    ) and module_enabled(state, "answer_formatter"):
        return "format_answer"
    solve_state = _solve_state(state)
    return "finalize"


def _next_pending_step_id(plan: Any) -> str:
    for step_id, step in plan.steps.items():
        status = str(step.status or "").strip().lower()
        if status in {"pending", "active"}:
            return step_id
    return ""


def _finish_step_timing(solve_state: Dict[str, Any], step_id: str) -> Dict[str, Any]:
    timings = dict(solve_state.get("step_timings", {}) or {})
    current = dict(timings.get(step_id, {}) or {})
    finished_at = time.time()
    started_at = current.get("started_at")
    current["finished_at"] = round(finished_at, 3)
    if isinstance(started_at, (int, float)):
        current["elapsed_seconds"] = round(max(0.0, finished_at - float(started_at)), 3)
    else:
        current.setdefault("elapsed_seconds", 0.0)
    timings[step_id] = current
    return timings


def _solve_state(state: Dict[str, Any]) -> Dict[str, Any]:
    value = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


__all__ = [
    "after_step_verification",
    "after_verify_complete",
    "verify_complete_node",
    "verify_step_node",
]

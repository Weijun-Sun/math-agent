"""Commit one staged reasoning result back into the current plan."""

from __future__ import annotations

from typing import Any

from math_agent.agent_algorithms.openai_math.planning.models import (
    Artifact,
    plan_state_from_dict,
    plan_state_to_dict,
)
from math_agent.agent_algorithms.openai_math.knowledge_state import record_artifact

from ..state import NodeResult, merge_solve_state, state_value


def commit_step_node(agent: Any, state: dict[str, Any]) -> NodeResult:
    """Store the current step's candidate conclusions without ending the problem."""

    solve_state = _solve_state(state)
    plan = plan_state_from_dict(solve_state.get("plan_state"))
    step_id = str(
        state_value(state, "current_step_id", "")
        or plan.current_step_id
        or ""
    ).strip()
    step = plan.steps.get(step_id)
    policy_artifact = state_value(state, "policy_artifact", {}) or {}
    if not isinstance(policy_artifact, dict):
        policy_artifact = {}
    action_request = state_value(state, "action_request", {}) or {}
    if not isinstance(action_request, dict):
        action_request = {}

    if step is None:
        return {
            "solve_state": merge_solve_state(
                solve_state,
                current_phase="step_commit_failed",
                planning_decision="replan",
            ),
            "trace": [
                {
                    "step": "commit_step",
                    "event_type": "step_commit_failed",
                    "content": {"step_id": step_id, "reason": "current step not found"},
                }
            ],
        }

    conclusions = [
        item
        for item in list(policy_artifact.get("conclusions", []) or [])
        if isinstance(item, dict) and str(item.get("content") or "").strip()
    ]
    # The native submit_step_result contract is the preferred interface in
    # the merged controller. Convert its single local result into the same
    # candidate-artifact shape used by the staged workflow.
    step_result = action_request.get("step_result", {})
    blocked_submission = False
    if not conclusions and isinstance(step_result, dict):
        result_text = str(step_result.get("result") or "").strip()
        submitted_id = str(step_result.get("step_id") or "").strip()
        status = str(step_result.get("status") or "").strip().lower()
        if submitted_id and submitted_id != step_id:
            return {
                "solve_state": merge_solve_state(
                    solve_state,
                    current_phase="step_commit_failed",
                    planning_decision="replan",
                    repair_hint=(
                        f"submitted step_id {submitted_id!r} does not match "
                        f"the active step {step_id!r}"
                    ),
                ),
                "trace": [
                    {
                        "step": "commit_step",
                        "event_type": "step_commit_failed",
                        "content": {
                            "step_id": step_id,
                            "submitted_step_id": submitted_id,
                            "reason": "step_id_mismatch",
                        },
                    }
                ],
            }
        if status == "blocked":
            # A blocked submission is one failed attempt at the current step.
            # Let verify_step apply the same two-failure policy as any other
            # candidate instead of jumping directly to replanning.
            blocked_submission = True
        if result_text:
            conclusions = [
                {
                    "part_id": 1,
                    "role": "logical",
                    "conclusion_type": "logical",
                    "content": result_text,
                    "proof": result_text,
                    "tool_ids": [],
                }
            ]
    if not conclusions:
        fallback_content = str(
            state_value(state, "policy_candidate_answer", "")
            or ""
        ).strip()
        if fallback_content:
            conclusions = [{"part_id": 1, "content": fallback_content}]

    artifact_ids: list[str] = []
    solution_graph = solve_state.get("solution_graph", {})
    for index, conclusion in enumerate(conclusions, start=1):
        artifact_id = _new_artifact_id(plan, step_id, index)
        evidence_ids = _string_list(conclusion.get("tool_ids"))
        artifact = Artifact(
            artifact_id=artifact_id,
            artifact_type=str(
                conclusion.get("conclusion_type")
                or conclusion.get("role")
                or "step_conclusion"
            ).strip(),
            content=str(
                conclusion.get("content")
                or conclusion.get("proof")
                or ""
            ).strip(),
            source_step=step_id,
            status="candidate",
            evidence_ids=evidence_ids,
            depends_on_steps=list(step.dependencies),
            plan_version=plan.version,
            verification={
                "status": "pending",
                "submission_status": "blocked" if blocked_submission else "success",
                "conclusion_id": str(conclusion.get("conclusion_id") or ""),
                "part_id": conclusion.get("part_id", index),
                "role": str(conclusion.get("role") or ""),
            },
        )
        plan.artifacts[artifact_id] = artifact
        artifact_ids.append(artifact_id)
        solution_graph = record_artifact(
            solution_graph,
            artifact_id=artifact_id,
            step_id=step_id,
            plan_version=plan.version,
            content=artifact.content,
            evidence_ids=artifact.evidence_ids,
            status="candidate",
        )

    step.artifact_ids = list(dict.fromkeys([*step.artifact_ids, *artifact_ids]))
    step.status = "verifying"
    step.failure_reason = ""
    plan.current_step_id = ""

    # submit_step_result closes the current local problem.  Tool subagents
    # must not carry its private dialogue into verification or the next step.
    _reset_step_tool_contexts(agent)
    working_memory = {}
    working_memory.update(
        {
            "last_completed_step_id": step_id,
            "last_completed_artifact_ids": artifact_ids,
            "current_step_id": "",
            "verification_pending_step_id": step_id,
        }
    )
    updated = merge_solve_state(
        solve_state,
        current_phase="step_pending_verification",
        plan_state=plan_state_to_dict(plan),
        current_step_id="",
        verification_pending_step_id=step_id,
        verification_pending_artifact_ids=artifact_ids,
        step_verification_status="pending",
        replan_requested=False,
        working_memory=working_memory,
        planning_decision="verify_step",
        pending_tool_requests=[],
        policy_action="step_committed",
        policy_candidate_answer="",
        compiled_candidates=[],
        policy_candidates=[],
        conversation_messages=[],
        solution_graph=solution_graph,
    )
    return {
        "solve_state": updated,
        "trace": [
            {
                "step": "commit_step",
                "event_type": "plan_step_committed",
                "content": {
                    "step_id": step_id,
                    "artifact_ids": artifact_ids,
                    "artifact_count": len(artifact_ids),
                    "next": "verify_step",
                    "blocked_submission": blocked_submission,
                },
            }
        ],
    }


def _reset_step_tool_contexts(agent: Any) -> None:
    """Reset helper/code-agent memory while supporting lightweight test agents."""

    reset_all = getattr(agent, "reset_step_tool_contexts", None)
    if callable(reset_all):
        reset_all()
        return

    seen: set[int] = set()
    candidates = [
        getattr(agent, "helper_llm", None),
        getattr(agent, "code_agent_llm", None),
        getattr(agent, "helper_code_agent_llm", None),
    ]
    for helper in candidates:
        if helper is None or id(helper) in seen:
            continue
        seen.add(id(helper))
        reset = getattr(helper, "reset_context", None)
        if callable(reset):
            reset()


def _solve_state(state: dict[str, Any]) -> dict[str, Any]:
    value = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return list(dict.fromkeys(str(item).strip() for item in value if str(item).strip()))


def _new_artifact_id(plan: Any, step_id: str, index: int) -> str:
    base = f"{step_id}_artifact_{index}"
    if base not in plan.artifacts:
        return base
    suffix = 2
    while f"{base}_{suffix}" in plan.artifacts:
        suffix += 1
    return f"{base}_{suffix}"


__all__ = ["commit_step_node"]

"""Commit one staged reasoning result back into the current plan."""

from __future__ import annotations

from typing import Any

from math_agent.agent_algorithms.openai_math.planning.models import (
    Attempt,
    Artifact,
    plan_state_from_dict,
    plan_state_to_dict,
)
from math_agent.agent_algorithms.openai_math.solve_graph import SolveGraphManager

from ..state import NodeResult, merge_solve_state, plan_bank_updates, state_value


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
    submitted_proof_artifact = action_request.get("proof_artifact", {})
    if not isinstance(submitted_proof_artifact, dict):
        submitted_proof_artifact = {}
    if not submitted_proof_artifact:
        submitted_proof_artifact = state_value(solve_state, "proof_artifact", {}) or {}
        if not isinstance(submitted_proof_artifact, dict):
            submitted_proof_artifact = {}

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

    plan_id = step.plan_id or plan.plan_id or f"plan_v{plan.version}"
    step.plan_id = plan_id
    attempt_id = step.current_attempt_id
    if not attempt_id or attempt_id not in plan.attempts:
        step.attempts = max(1, int(step.attempts or 0))
        attempt_id = _new_attempt_id(plan, step)
        step.current_attempt_id = attempt_id
        step.attempt_ids = list(dict.fromkeys([*step.attempt_ids, attempt_id]))
        plan.attempts[attempt_id] = Attempt(
            attempt_id=attempt_id,
            plan_id=plan_id,
            step_id=step_id,
            method=step.method_hints[0] if step.method_hints else "",
            status="active",
        )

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

    # A new submission supersedes only the prior current attempt for this
    # step. Historical attempts stay queryable but cannot block final review.
    for old_id in list(step.artifact_ids):
        old = plan.artifacts.get(old_id)
        if old is None:
            continue
        if old.lifecycle_status == "current":
            old.lifecycle_status = "archived"
            old.superseded_by = "pending"
            if old.status in {"candidate", "incomplete", "uncertain"}:
                old.status = "superseded"

    artifact_ids: list[str] = []
    graph_manager = SolveGraphManager(solve_state.get("solution_graph", {}))
    solution_graph = graph_manager.add_attempt(
        attempt_id=attempt_id,
        step_id=step_id,
        plan_version=plan.version,
        plan_id=plan_id,
        method=plan.attempts[attempt_id].method,
        status="active",
    )
    for index, conclusion in enumerate(conclusions, start=1):
        artifact_id = _new_artifact_id(plan, step_id, index)
        conclusion_proof_artifact = conclusion.get("proof_artifact")
        if not isinstance(conclusion_proof_artifact, dict):
            conclusion_proof_artifact = submitted_proof_artifact
        evidence_ids = list(dict.fromkeys([
            *_string_list(conclusion.get("tool_ids")),
            *_string_list(conclusion_proof_artifact.get("evidence_ids")),
        ]))
        if not evidence_ids:
            evidence_ids = _recent_usable_evidence_ids(solve_state)
        artifact_uid = f"{plan_id}:{step_id}:attempt_{step.attempts}:{artifact_id}"
        artifact = Artifact(
            artifact_id=artifact_id,
            artifact_uid=artifact_uid,
            attempt_id=attempt_id,
            plan_id=plan_id,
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
            claims=_build_claims(
                artifact_id=artifact_id,
                content=str(
                    conclusion.get("content")
                    or conclusion.get("proof")
                    or ""
                ).strip(),
                conclusion=conclusion,
                proof_artifact=conclusion_proof_artifact,
            ),
            verification={
                "status": "pending",
                "submission_status": "blocked" if blocked_submission else "success",
                "conclusion_id": str(conclusion.get("conclusion_id") or ""),
                "part_id": conclusion.get("part_id", index),
                "role": str(conclusion.get("role") or ""),
            },
            proof_artifact=dict(
                conclusion_proof_artifact or {}
            ),
            lifecycle_status="current",
        )
        plan.artifacts[artifact_id] = artifact
        artifact_ids.append(artifact_id)
        solution_graph = graph_manager.add_artifact(
            artifact_id=artifact_id,
            artifact_uid=artifact_uid,
            step_id=step_id,
            plan_version=plan.version,
            content=artifact.content,
            evidence_ids=artifact.evidence_ids,
            status="candidate",
            attempt_id=attempt_id,
            plan_id=plan_id,
            claims=artifact.claims,
        )

    step.artifact_ids = list(dict.fromkeys([*step.artifact_ids, *artifact_ids]))
    step.current_artifact_id = artifact_ids[-1] if artifact_ids else ""
    step.current_verified_artifact_id = ""
    if artifact_ids:
        for old_id in step.artifact_ids:
            if old_id in artifact_ids:
                continue
            old = plan.artifacts.get(old_id)
            if old is not None and old.lifecycle_status == "archived":
                old.superseded_by = artifact_ids[-1]
    attempt = plan.attempts[attempt_id]
    attempt.candidate_artifact_ids = list(
        dict.fromkeys([*attempt.candidate_artifact_ids, *artifact_ids])
    )
    attempt.status = "submitted"
    attempt.verification_status = "pending"
    step.status = "verifying"
    step.failure_reason = ""
    plan.current_step_id = ""
    solution_graph = graph_manager.set_step_status(
        step_id=step_id,
        plan_version=plan.version,
        status="verifying",
    )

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
    plan_dict = plan_state_to_dict(plan)
    updated = merge_solve_state(
        solve_state,
        current_phase="step_pending_verification",
        plan_state=plan_dict,
        current_step_id="",
        verification_pending_step_id=step_id,
        verification_pending_artifact_ids=artifact_ids,
        step_verification_status="pending",
        verification_failure_category="",
        verification_panel_state={},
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
        graph_version=int(solution_graph.get("version", 0) or 0),
        **plan_bank_updates(solve_state, plan_dict),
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


def _recent_usable_evidence_ids(solve_state: dict[str, Any], limit: int = 8) -> list[str]:
    """Bind successful tool provenance to the artifact automatically."""

    records = solve_state.get("tool_evidence", {}) or {}
    if not isinstance(records, dict):
        return []
    result: list[str] = []
    for evidence_id, record in reversed(list(records.items())):
        if not isinstance(record, dict):
            continue
        status = str(record.get("status") or "").lower()
        if status == "success" or bool(record.get("usable")):
            result.append(str(record.get("request_id") or evidence_id))
        if len(result) >= limit:
            break
    return list(dict.fromkeys(result))


def _new_artifact_id(plan: Any, step_id: str, index: int) -> str:
    base = f"{step_id}_artifact_{index}"
    if base not in plan.artifacts:
        return base
    suffix = 2
    while f"{base}_{suffix}" in plan.artifacts:
        suffix += 1
    return f"{base}_{suffix}"


def _new_attempt_id(plan: Any, step: Any) -> str:
    plan_id = step.plan_id or plan.plan_id or f"plan_v{plan.version}"
    base = f"{plan_id}:{step.step_id}:attempt_{step.attempts}"
    if base not in plan.attempts:
        return base
    suffix = 2
    while f"{base}_{suffix}" in plan.attempts:
        suffix += 1
    return f"{base}_{suffix}"


def _build_claims(
    *,
    artifact_id: str,
    content: str,
    conclusion: dict[str, Any],
    proof_artifact: dict[str, Any],
) -> list[dict[str, Any]]:
    """Normalize optional atomic claims without trusting their claimed status.

    A solver may submit several claims, but all arrive as candidates. Review
    output, not solver metadata, is what can promote a claim later.
    """

    raw_claims = conclusion.get("claims") or proof_artifact.get("claims") or []
    if isinstance(raw_claims, dict):
        raw_claims = [raw_claims]
    claims: list[dict[str, Any]] = []
    for index, raw in enumerate(raw_claims, start=1):
        if isinstance(raw, str):
            raw = {"statement": raw}
        if not isinstance(raw, dict):
            continue
        statement = str(
            raw.get("statement") or raw.get("content") or raw.get("claim") or ""
        ).strip()
        if not statement:
            continue
        claim_id = str(raw.get("claim_id") or f"{artifact_id}:claim_{index}").strip()
        claims.append({
            "claim_id": claim_id,
            "statement": statement,
            "assumptions": _string_list(raw.get("assumptions")),
            "scope": dict(raw.get("scope") or {}) if isinstance(raw.get("scope"), dict) else {},
            "depends_on": _string_list(raw.get("depends_on") or raw.get("used_fact_ids")),
            "status": "candidate",
            "trust_status": "pending_review",
            "usable_as_premise": False,
        })
    if claims:
        return claims
    return [{
        "claim_id": artifact_id,
        "statement": content,
        "assumptions": [],
        "scope": {},
        "depends_on": [],
        "status": "candidate",
        "trust_status": "pending_review",
        "usable_as_premise": False,
    }]


__all__ = ["commit_step_node"]

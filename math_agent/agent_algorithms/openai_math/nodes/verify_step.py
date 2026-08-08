"""Verify one staged step result and decide whether to replan."""

from __future__ import annotations

from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.planning.models import (
    Artifact,
    PlanState,
    plan_state_from_dict,
    plan_state_to_dict,
)
from math_agent.agent_algorithms.openai_math.reasoning import progress_context
from math_agent.agent_algorithms.openai_math.knowledge_state import (
    mark_step_status,
    record_artifact,
    record_fact,
    record_failure,
)
from ..discovery_mode import record_verified_discovery_step
from ..verification_panel import run_verification_panel

from ..state import (
    NodeResult,
    commit_verified_fact,
    merge_solve_state,
    refresh_remaining_budget,
    safe_int,
    state_value,
)


def verify_step_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Verify the pending step artifacts before allowing dependency progress."""

    solve_state = _solve_state(state)
    plan = plan_state_from_dict(solve_state.get("plan_state"))
    step_id = str(
        state_value(state, "verification_pending_step_id", "")
        or solve_state.get("current_step_id")
        or plan.current_step_id
        or ""
    ).strip()
    step = plan.steps.get(step_id)
    artifact_ids = _string_list(
        state_value(state, "verification_pending_artifact_ids", [])
        or (step.artifact_ids if step else [])
    )
    artifacts = [
        plan.artifacts[artifact_id]
        for artifact_id in artifact_ids
        if artifact_id in plan.artifacts
    ]

    candidate = {
        "step_id": step_id,
        "artifact_ids": artifact_ids,
        "artifacts": [_artifact_payload(item) for item in artifacts],
        "dependencies": list(step.dependencies) if step else [],
    }
    verifier_context = progress_context.build_verifier_context(
        {**state, "solve_state": solve_state},
        candidate=candidate,
        step_id=step_id,
    )
    deterministic = _deterministic_check(
        plan=plan,
        step_id=step_id,
        step=step,
        artifacts=artifacts,
        solve_state=solve_state,
    )

    verifier_transport_failed = False
    llm_result = {"valid": True, "status": "passed", "issues": [], "repair_hint": ""}
    if deterministic["valid"] and bool(getattr(agent.config, "enable_step_verifier", True)):
        panel = run_verification_panel(agent, verifier_context)
        llm_result = {
            **panel,
            "valid": bool(panel.get("valid")),
            "status": str(panel.get("status") or "uncertain"),
        }
        verifier_transport_failed = not bool(panel.get("protocol_ok", False))
    protocol_failures = dict(solve_state.get("step_verifier_protocol_failures", {}) or {})
    protocol_failure_count = safe_int(protocol_failures.get(step_id), 0)
    if verifier_transport_failed:
        protocol_failure_count += 1
        protocol_failures[step_id] = protocol_failure_count
        if protocol_failure_count < 2:
            updated = merge_solve_state(
                solve_state,
                current_phase="step_verifier_transport_failed",
                verification_pending_step_id=step_id,
                verification_pending_artifact_ids=artifact_ids,
                step_verification_status="uncertain",
                verification_transport_status="retry",
                planning_decision="retry_verifier",
                step_verifier_protocol_failures=protocol_failures,
                verification_report={
                    "step_id": step_id,
                    "passed": False,
                    "transport_failed": True,
                    "deterministic": deterministic,
                    "llm": llm_result,
                },
            )
            updated = refresh_remaining_budget(updated)
            return {
                "solve_state": updated,
                "trace": [{
                    "step": "verify_step",
                    "event_type": "step_verifier_transport_failed",
                    "content": {
                        "step_id": step_id,
                        "artifact_ids": artifact_ids,
                        "protocol_failure_count": protocol_failure_count,
                        "issues": llm_result.get("issues", []),
                        "review_panel": llm_result,
                    },
                }],
            }
        # Review unavailability is not mathematical failure and is never
        # evidence of correctness. Keep the candidate outside the fact layer
        # and leave the mathematical retry/replan counters untouched.
        updated = merge_solve_state(
            solve_state,
            current_phase="step_review_transport_blocked",
            verification_pending_step_id=step_id,
            verification_pending_artifact_ids=artifact_ids,
            step_verification_status="uncertain",
            verification_transport_status="unavailable",
            planning_decision="retry_step",
            step_verifier_protocol_failures=protocol_failures,
            verification_report={
                "step_id": step_id,
                "passed": False,
                "transport_failed": True,
                "transport_blocked": True,
                "deterministic": deterministic,
                "llm": llm_result,
            },
        )
        updated = refresh_remaining_budget(updated)
        return {
            "solve_state": updated,
            "trace": [{
                "step": "verify_step",
                "event_type": "step_review_transport_blocked",
                "content": {
                    "step_id": step_id,
                    "artifact_ids": artifact_ids,
                    "protocol_failure_count": protocol_failure_count,
                    "issues": llm_result.get("issues", []),
                    "review_panel": llm_result,
                },
            }],
        }
    else:
        protocol_failures.pop(step_id, None)
        review_status = (
            str(llm_result.get("status") or "uncertain").strip().lower()
            if deterministic["valid"]
            else "rejected"
        )
        accepted = review_status == "passed"
    issues = list(deterministic["issues"]) + list(llm_result["issues"])
    repair_hint = str(
        llm_result.get("repair_hint")
        or deterministic.get("repair_hint")
        or ""
    ).strip()

    for artifact in artifacts:
        artifact.verification = {
            **dict(artifact.verification or {}),
            "status": "verified" if accepted else review_status,
            "review_status": review_status,
            "deterministic": deterministic,
            "llm": llm_result,
            "repair_hint": repair_hint,
        }
        artifact.status = "verified" if accepted else review_status

    failure_event = {
        "type": f"step_verification_{review_status}",
        "step_id": step_id,
        "artifact_ids": artifact_ids,
        "plan_version": plan.version,
        "issues": issues,
        "repair_hint": repair_hint,
    }
    failure_ledger = list(solve_state.get("failure_ledger", []) or [])
    step_failure_counts = dict(solve_state.get("step_verification_failures", {}) or {})
    used_replans = safe_int(solve_state.get("used_replans"), 0)
    solution_graph = solve_state.get("solution_graph", {})
    committed_fact_ids: list[str] = []
    if accepted:
        if step is not None:
            step.status = "completed"
            step.failure_reason = ""
        # Keep the durable four-field step snapshot separately from the
        # append-only event log. Only verified artifacts enter this list.
        solving_steps = [
            item
            for item in list(solve_state.get("P_solving_steps", []) or [])
            if isinstance(item, dict) and str(item.get("step_id") or "") != step_id
        ]
        if step is not None and artifacts:
            trusted_input = _trusted_fact_input(step.dependencies)
            solving_steps.append(
                {
                    "step_id": step_id,
                    "goal": step.goal,
                    "input": trusted_input,
                    "result": "\n".join(
                        str(artifact.content or "").strip()
                        for artifact in artifacts
                        if str(artifact.content or "").strip()
                    ),
                }
            )
            for artifact in artifacts:
                solve_state, fact = commit_verified_fact(
                    solve_state,
                    fact_id=artifact.artifact_id,
                    step_id=step_id,
                    goal=step.goal,
                    input_text=trusted_input,
                    result=artifact.content,
                    depends_on_steps=artifact.depends_on_steps,
                    evidence_ids=artifact.evidence_ids,
                    source_artifact_id=artifact.artifact_id,
                    plan_version=artifact.plan_version,
                    verification=artifact.verification,
                )
                committed_fact_ids.append(str(fact.get("fact_id") or ""))
                solution_graph = record_fact(solution_graph, fact)
        solution_graph = mark_step_status(
            solution_graph,
            step_id=step_id,
            plan_version=plan.version,
            status="completed",
        )
        step_failure_counts.pop(step_id, None)
        all_steps_completed = bool(plan.steps) and all(
            item.status == "completed" for item in plan.steps.values()
        )
        next_decision = "integrate" if all_steps_completed else "select_next_step"
        updated_failure_ledger = failure_ledger
        replan_triggered = False
        failure_count = 0
        plan_status = (
            "completed"
            if all_steps_completed
            else "success"
        )
        # A verified step becomes a durable fact boundary. The next step is a
        # fresh local problem and must not inherit the previous step's dialog,
        # tool progress, or transient working memory.
        next_step_context_reset = {
            "conversation_messages": [],
            "solve_progress": [],
            "working_memory": {},
            "llm_context": {},
            "action_request": {},
            "action_request_error": {},
            "pending_tool_requests": [],
            "tool_feedback": [],
            "policy_artifact": {},
            "policy_candidate_answer": "",
            "compiled_candidates": [],
            "policy_candidates": [],
            "step_formatted_result": "",
        }
    else:
        if step is not None:
            step.status = "pending"
            step.failure_reason = repair_hint or f"step review returned {review_status}"
        failure_ledger.append(failure_event)
        plan.failure_events.append(failure_event)
        failure_count = safe_int(step_failure_counts.get(step_id), 0) + 1
        step_failure_counts[step_id] = failure_count
        replan_triggered = failure_count >= 2
        step_status = "blocked" if replan_triggered else "pending"
        verification_status = "blocked" if replan_triggered else review_status
        if step is not None:
            step.status = step_status
        if replan_triggered:
            used_replans += 1
        next_decision = "replan" if replan_triggered else "retry_step"
        updated_failure_ledger = failure_ledger
        plan_status = "replan_required" if replan_triggered else "retry_step"
        for artifact in artifacts:
            solution_graph = record_artifact(
                solution_graph,
                artifact_id=artifact.artifact_id,
                step_id=step_id,
                plan_version=artifact.plan_version,
                content=artifact.content,
                evidence_ids=artifact.evidence_ids,
                status=review_status,
            )
        solution_graph, _ = record_failure(
            solution_graph,
            step_id=step_id,
            plan_version=plan.version,
            reason=repair_hint or f"step review returned {review_status}",
            issues=issues,
            attempt=failure_count,
        )
        solution_graph = mark_step_status(
            solution_graph,
            step_id=step_id,
            plan_version=plan.version,
            status=step_status,
        )
        next_step_context_reset = {}

    if accepted:
        # Discovery lifecycle promotion happens only after this step's
        # deterministic and independent reviews pass.  Experiment and
        # conjecture steps remain explicitly finite-scope candidates; only
        # the proof synthesis step can create a proved main claim.
        solve_state = record_verified_discovery_step(
            solve_state,
            step_id=step_id,
            artifacts=artifacts,
        )

    updated = merge_solve_state(
        solve_state,
        current_phase="step_verified" if accepted else (
            "step_blocked" if replan_triggered else f"step_{review_status}"
        ),
        plan_state=plan_state_to_dict(plan),
        current_step_id="",
        verification_pending_step_id="",
        verification_pending_artifact_ids=[],
        step_verification_status="passed" if accepted else verification_status,
        verification_transport_status="none",
        final_verification_status="pending",
        final_submission_ready=False,
        planning_decision=next_decision,
        plan_status=plan_status,
        P_solving_steps=solving_steps if accepted else list(
            solve_state.get("P_solving_steps", []) or []
        ),
        replan_requested=replan_triggered,
        used_replans=used_replans,
        failure_ledger=updated_failure_ledger,
        step_verification_failures=step_failure_counts,
        step_verifier_protocol_failures=protocol_failures,
        repair_hint=repair_hint,
        verification_report={
            "step_id": step_id,
            "status": "passed" if accepted else verification_status,
            "artifact_review_status": review_status,
            "passed": accepted,
            "deterministic": deterministic,
            "llm": llm_result,
            "issues": issues,
        },
        errors=[] if accepted else [failure_event],
        solution_graph=solution_graph,
        **next_step_context_reset,
    )
    updated = refresh_remaining_budget(updated)
    return {
        "solve_state": updated,
        "trace": [
            {
                "step": "verify_step",
                "event_type": (
                    "step_verification_passed"
                    if accepted
                    else "step_blocked"
                    if replan_triggered
                    else f"step_verification_{review_status}"
                ),
                "content": {
                    "step_id": step_id,
                    "artifact_ids": artifact_ids,
                    "passed": accepted,
                    "review_status": review_status,
                    "step_status": "completed" if accepted else step_status,
                    "failure_count": failure_count,
                    "replan_triggered": replan_triggered,
                    "issues": issues,
                    "repair_hint": repair_hint,
                    "fact_ids": committed_fact_ids,
                    "review_panel": llm_result,
                    "context_type": verifier_context.get("context_type", ""),
                },
            }
        ],
    }


def after_step_verification(agent: Any, state: Dict[str, Any]) -> str:
    """Choose the next graph node after step verification."""

    transport_status = str(
        state_value(state, "verification_transport_status", "none") or "none"
    ).strip().lower()
    if transport_status == "retry":
        return "verify_step"
    if transport_status == "unavailable":
        # Transport failure is not a mathematical rejection and must not
        # consume the step's two-attempt replan budget.
        return "finalize"
    status = str(state_value(state, "step_verification_status", "") or "").strip().lower()
    if status == "passed":
        solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
        plan = plan_state_from_dict(
            solve_state.get("plan_state") if isinstance(solve_state, dict) else None
        )
        all_steps_completed = bool(plan.steps) and all(
            item.status == "completed" for item in plan.steps.values()
        )
        if all_steps_completed:
            return "verify_complete"
        return "select_step"
    failure_counts = dict(state_value(state, "step_verification_failures", {}) or {})
    verification_report = state_value(state, "verification_report", {}) or {}
    if not isinstance(verification_report, dict):
        verification_report = {}
    step_id = str(
        verification_report.get("step_id")
        or state_value(state, "verification_pending_step_id", "")
        or state_value(state, "current_step_id", "")
        or ""
    ).strip()
    if safe_int(failure_counts.get(step_id), 0) < 2:
        return "select_step"
    remaining = dict(state_value(state, "remaining_budget", {}) or {})
    if safe_int(remaining.get("replans"), 0) > 0:
        return "plan"
    if (
        bool(getattr(agent.config, "enable_fallback_reason", False))
        and safe_int(state_value(state, "fallback_calls_used", 0), 0)
        < safe_int(getattr(agent.config, "max_fallback_calls", 1), 1)
    ):
        return "fallback_reason"
    return "finalize"


def _deterministic_check(
    *,
    plan: PlanState,
    step_id: str,
    step: Any,
    artifacts: list[Artifact],
    solve_state: Dict[str, Any],
) -> Dict[str, Any]:
    issues: list[Dict[str, str]] = []
    if not step_id or step is None:
        issues.append({"type": "missing_step", "message": "待核验步骤不存在。"})
    if not artifacts:
        issues.append({"type": "empty_artifact", "message": "当前步骤没有可核验产物。"})

    evidence_map = _usable_evidence(solve_state)
    if step is not None:
        for dependency in step.dependencies:
            dependency_step = plan.steps.get(dependency)
            if dependency_step is None or dependency_step.status != "completed":
                issues.append(
                    {
                        "type": "dependency_error",
                        "message": f"依赖步骤 {dependency} 尚未完成。",
                    }
                )

    for artifact in artifacts:
        if artifact.plan_version != plan.version:
            issues.append(
                {
                    "type": "stale_artifact",
                    "message": f"产物 {artifact.artifact_id} 不属于当前计划版本。",
                }
            )
        if artifact.source_step != step_id:
            issues.append(
                {
                    "type": "source_step_error",
                    "message": f"产物 {artifact.artifact_id} 未绑定当前步骤。",
                }
            )
        if not artifact.content.strip():
            issues.append(
                {
                    "type": "empty_artifact",
                    "message": f"产物 {artifact.artifact_id} 内容为空。",
                }
            )
        if str(artifact.verification.get("submission_status") or "").strip().lower() == "blocked":
            issues.append(
                {
                    "type": "blocked_submission",
                    "message": "当前步骤提交为 blocked，尚未产出可核验结论。",
                }
            )
        for evidence_id in artifact.evidence_ids:
            if evidence_id not in evidence_map:
                issues.append(
                    {
                        "type": "evidence_error",
                        "message": f"产物 {artifact.artifact_id} 引用了不可用证据 {evidence_id}。",
                    }
                )

    return {
        "valid": not issues,
        "issues": issues,
        "repair_hint": _repair_hint(issues),
    }


def _usable_evidence(solve_state: Dict[str, Any]) -> dict[str, str]:
    mapping: dict[str, str] = {}
    records = solve_state.get("tool_evidence", {}) or {}
    if not isinstance(records, dict):
        return mapping
    for tool_id, record in records.items():
        if not isinstance(record, dict):
            continue
        status = str(record.get("status") or "").strip().lower()
        result_status = str(record.get("result_status") or "").strip().lower()
        usable = bool(record.get("usable"))
        verified = bool(record.get("verified"))
        if not ((status == "success" and (verified or usable)) or (usable and result_status == "success")):
            continue
        canonical_id = str(tool_id)
        mapping[canonical_id] = canonical_id
        request_id = str(record.get("request_id") or "").strip()
        if request_id:
            mapping[request_id] = canonical_id
    return mapping


def _artifact_payload(artifact: Artifact) -> dict[str, Any]:
    return {
        "id": artifact.artifact_id,
        "content": artifact.content,
        "status": artifact.status,
        "source_step": artifact.source_step,
        "evidence_ids": list(artifact.evidence_ids),
        "depends_on_steps": list(artifact.depends_on_steps),
        "plan_version": artifact.plan_version,
    }


def _trusted_fact_input(dependencies: list[str]) -> str:
    dependency_text = ", ".join(
        str(item) for item in dependencies if str(item).strip()
    )
    if dependency_text:
        return f"Original problem conditions and verified dependency steps: {dependency_text}"
    return "Original problem conditions"


def _repair_hint(issues: list[Dict[str, str]]) -> str:
    if not issues:
        return ""
    return str(issues[0].get("message") or "重新检查当前步骤的目标和依赖。")


def _solve_state(state: Dict[str, Any]) -> Dict[str, Any]:
    value = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return list(dict.fromkeys(str(item).strip() for item in value if str(item).strip()))


__all__ = ["after_step_verification", "verify_step_node"]

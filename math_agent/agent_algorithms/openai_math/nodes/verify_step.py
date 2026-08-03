"""Verify one staged step result and decide whether to replan."""

from __future__ import annotations

import json
from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.planning.models import (
    Artifact,
    PlanState,
    plan_state_from_dict,
    plan_state_to_dict,
)
from math_agent.agent_algorithms.openai_math.reasoning import progress_context
from math_agent.mathmcp import protocol as mathmcp_protocol

from .reason import model_response_trace
from ..state import (
    NodeResult,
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
        "success_criteria": list(step.success_criteria) if step else [],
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

    model_response = None
    verifier_transport_failed = False
    llm_result = {"valid": True, "issues": [], "repair_hint": ""}
    verifier = getattr(agent, "openai_step_verifier_agent", None)
    if deterministic["valid"] and bool(getattr(agent.config, "enable_step_verifier", True)) and verifier:
        try:
            model_response = verifier(
                _build_verifier_prompt(verifier_context),
                temperature=float(getattr(agent.config, "step_verifier_temperature", 0.0)),
                max_tokens=int(getattr(agent.config, "step_verifier_max_tokens", 2048)),
                thinking_mode=bool(
                    getattr(agent.config, "step_verifier_thinking_mode", False)
                ),
            )
            llm_result = _parse_verifier_response(model_response.content or "")
            verifier_transport_failed = not bool(llm_result.get("protocol_ok", False))
        except Exception as exc:
            verifier_transport_failed = True
            llm_result = {
                "valid": False,
                "protocol_ok": False,
                "issues": [{"type": "verifier_request_failed", "message": f"{type(exc).__name__}: {exc}"}],
                "repair_hint": "步骤核验调用失败，重新规划当前步骤。",
            }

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
                step_verification_status="verifier_retry",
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
                        "model": model_response_trace(model_response),
                    },
                }],
            }
        # Do not burn mathematical retry/replan budget because the verifier
        # is unavailable. After one retry, deterministic checks are the
        # explicit degraded-mode acceptance policy.
        accepted = bool(deterministic["valid"])
        llm_result = {
            **llm_result,
            "valid": accepted,
            "degraded": True,
        }
    else:
        protocol_failures.pop(step_id, None)
        accepted = bool(deterministic["valid"] and llm_result["valid"])
    issues = list(deterministic["issues"]) + list(llm_result["issues"])
    repair_hint = str(
        llm_result.get("repair_hint")
        or deterministic.get("repair_hint")
        or ""
    ).strip()

    for artifact in artifacts:
        artifact.verification = {
            **dict(artifact.verification or {}),
            "status": "verified" if accepted else "rejected",
            "deterministic": deterministic,
            "llm": llm_result,
            "repair_hint": repair_hint,
        }
        artifact.status = "verified" if accepted else "rejected"

    failure_event = {
        "type": "step_verification_failed",
        "step_id": step_id,
        "artifact_ids": artifact_ids,
        "plan_version": plan.version,
        "issues": issues,
        "repair_hint": repair_hint,
    }
    failure_ledger = list(solve_state.get("failure_ledger", []) or [])
    step_failure_counts = dict(solve_state.get("step_verification_failures", {}) or {})
    used_replans = safe_int(solve_state.get("used_replans"), 0)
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
            solving_steps.append(
                {
                    "step_id": step_id,
                    "goal": step.goal,
                    "input": "",
                    "result": "\n".join(
                        str(artifact.content or "").strip()
                        for artifact in artifacts
                        if str(artifact.content or "").strip()
                    ),
                }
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
    else:
        if step is not None:
            step.status = "pending"
            step.failure_reason = repair_hint or "step verification failed"
        failure_ledger.append(failure_event)
        plan.failure_events.append(failure_event)
        failure_count = safe_int(step_failure_counts.get(step_id), 0) + 1
        step_failure_counts[step_id] = failure_count
        replan_triggered = failure_count >= 2
        if replan_triggered:
            used_replans += 1
        next_decision = "replan" if replan_triggered else "retry_step"
        updated_failure_ledger = failure_ledger
        plan_status = "replan_required" if replan_triggered else "retry_step"

    updated = merge_solve_state(
        solve_state,
        current_phase="step_verified" if accepted else "step_verification_failed",
        plan_state=plan_state_to_dict(plan),
        current_step_id="",
        verification_pending_step_id="",
        verification_pending_artifact_ids=[],
        step_verification_status="passed" if accepted else "failed",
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
            "passed": accepted,
            "deterministic": deterministic,
            "llm": llm_result,
            "issues": issues,
        },
        errors=[] if accepted else [failure_event],
    )
    updated = refresh_remaining_budget(updated)
    return {
        "solve_state": updated,
        "trace": [
            {
                "step": "verify_step",
                "event_type": "step_verification_passed" if accepted else "step_verification_failed",
                "content": {
                    "step_id": step_id,
                    "artifact_ids": artifact_ids,
                    "passed": accepted,
                    "failure_count": failure_count,
                    "replan_triggered": replan_triggered,
                    "issues": issues,
                    "repair_hint": repair_hint,
                    "model": model_response_trace(model_response),
                    "context_type": verifier_context.get("context_type", ""),
                },
            }
        ],
    }


def after_step_verification(agent: Any, state: Dict[str, Any]) -> str:
    """Choose the next graph node after step verification."""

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
    if status == "verifier_retry":
        return "verify_step"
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


def _build_verifier_prompt(context: dict[str, Any]) -> str:
    scope = (
        "Verification scope (strict): judge only whether the candidate result "
        "answers the current step goal and satisfies its success criteria. "
        "Do not solve the original problem, evaluate later steps, or require "
        "the final answer. Check dependencies, conditions, non-empty output, "
        "and supporting tool evidence only as they affect this current step.\n"
    )
    return (
        scope +
        "核验当前步骤候选产物，只判断是否满足该步骤，不要解决整道题。\n"
        f"{json.dumps(context, ensure_ascii=False, default=str)}"
    )


def _parse_verifier_response(raw: str) -> Dict[str, Any]:
    payload = mathmcp_protocol.extract_json_object(raw)
    if not isinstance(payload, dict):
        return {
            "valid": False,
            "protocol_ok": False,
            "issues": [{"type": "protocol_error", "message": "步骤核验器没有返回有效 JSON。"}],
            "repair_hint": "重新规划并重新提交当前步骤。",
        }
    valid = bool(payload.get("valid"))
    verdict = str(payload.get("verdict") or "").strip().lower()
    if verdict in {"wrong", "invalid", "b"}:
        valid = False
    issues = [item for item in list(payload.get("issues", []) or []) if isinstance(item, dict)]
    return {
        "valid": valid,
        "protocol_ok": True,
        "issues": issues,
        "repair_hint": str(payload.get("repair_hint") or "").strip(),
    }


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

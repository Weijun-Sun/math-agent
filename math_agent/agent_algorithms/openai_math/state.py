# OpenAI-Math 状态契约：定义图状态以及节点共享的状态读写操作。
from __future__ import annotations

import operator
from typing import Annotated, Any, Dict, Iterable, TypedDict

from math_agent.agent_algorithms.openai_math.constants import CONCLUSION_TYPES_REQUIRING_EVIDENCE
from math_agent.mathmcp import protocol as mathmcp_protocol
<<<<<<< HEAD
from math_agent.schemas import MathState, ParsedProblem, RootGoalSpec, RouteDecision, SkillContext
from math_agent.agent_algorithms.openai_math.planning.models import empty_plan_state
from math_agent.agent_algorithms.openai_math.runtime.reducers import reduce_solve_state
=======
from math_agent.schemas import MathState, ParsedProblem, RouteDecision, RuleContext
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)


class OpenAIMathGraphState(TypedDict, total=False):
    """LangGraph 外层状态；阶段数据统一存放在 ``solve_state``。"""

    problem: str
    metadata: Dict[str, Any]
    session_id: str
    protocol_version: str
    solve_state: Dict[str, Any]
    event_log: Annotated[list[Dict[str, Any]], operator.add]
    llm_context: Dict[str, Any]
    final_response: str
    structured_result: Dict[str, Any]
    # Local checkpoint recovery hint. It is consumed by the workflow entry
    # policy and is never sent to the model.
    resume_node: str
    resume_from_node: str


NodeResult = Dict[str, Any]


def safe_int(value: Any, default: int = 1) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()]


def initial_solve_state(metadata: Dict[str, Any], session_id: str = "") -> Dict[str, Any]:
    max_reroutes = safe_int(metadata.get("max_reroutes"), 0)
    return {
        "protocol_version": mathmcp_protocol.PROTOCOL_VERSION,
        "session_id": session_id or str(metadata.get("session_id") or ""),
        "current_phase": "initialize",
        "problem": "",
        "route": {},
        "route_history": [],
        "active_capabilities": [],
        "active_tools": [],
        "loaded_tools": [],
        "loaded_skills": [],
<<<<<<< HEAD
        "planning_requested": bool(metadata.get("planning_requested", False)),
        "planning_enabled": False,
        "plan_state": empty_plan_state(),
        # Small plan bank: planning failures may update latest_plan, but only
        # an accepted candidate may replace accepted_plan and active_plan.
        "latest_plan": empty_plan_state(),
        "accepted_plan": empty_plan_state(),
        "active_plan": empty_plan_state(),
        "latest_plan_id": "",
        "accepted_plan_id": "",
        "active_plan_id": "",
        "plan_version": 0,
        "plan_status": "pending",
        "P_solving_steps": [],
        "current_step_id": "",
        "verification_pending_step_id": "",
        "verification_pending_artifact_ids": [],
        "step_verification_status": "pending",
        "verification_transport_status": "none",
        "verification_failure_category": "",
        "verification_panel_state": {},
        "final_verification_status": "pending",
        "final_verifier_transport_status": "none",
        "final_submission_ready": False,
        "final_verification_failures": 0,
        "final_verification_signature": "",
        "final_verification_stall_count": 0,
        "replan_requested": False,
        "working_memory": {},
        "failure_ledger": [],
        "step_verification_failures": {},
        "step_failure_reason_types": {},
        # Failure counters are intentionally separated by layer. Only the
        # route/math counters can block a step; protocol and transport issues
        # must remain recoverable without consuming mathematical budget.
        "step_failure_counters": {},
        "reliability_metrics": {
            "claims_observed": 0,
            "claims_verified": 0,
            "claims_rejected": 0,
            "claims_incomplete": 0,
            "claims_uncertain": 0,
            "claims_recovered_after_rejection": 0,
            "wrong_fact_admissions": 0,
            "unknown_causes": {},
            "recovery_attempts": 0,
            "recovery_successes": 0,
            "wrong_fact_admission_rate": 0.0,
            "correct_claim_retention_rate": 0.0,
            "false_rejection_rate": 0.0,
            "recovery_success_rate": 0.0,
            "unknown_rate_by_cause": {},
        },
        "claim_review_history": {},
        "planning_metrics": {
            "plans_generated": 0,
            "plan_revisions": 0,
            "steps_observed": 0,
            "executable_steps": 0,
            "oversized_steps": 0,
            "unverified_assumption_steps": 0,
            "dependency_checks": 0,
            "accurate_dependency_checks": 0,
            "step_refinement_attempts": 0,
            "step_refinement_successes": 0,
            "unknown_due_to_plan_error": 0,
            "step_executability_rate": 0.0,
            "oversized_step_rate": 0.0,
            "unverified_assumption_in_plan_rate": 0.0,
            "dependency_accuracy": 0.0,
            "plan_revision_rate": 0.0,
            "step_refinement_success_rate": 0.0,
        },
        "unknown_cause": "",
        "unknown_causes": [],
        "context_version": 0,
=======
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
        "tool_evidence": {},
        "conclusions": {},
        "verified_conclusions": {},
        "failed_conclusions": {},
        "unresolved_conclusions": {},
<<<<<<< HEAD
        "hard_constraints": [],
        "current_strategy": "",
        "active_hypothesis": "",
        "failed_strategies": [],
        "failed_strategy_ledger": [],
        "counterexamples": [],
        "proof_obligations": [],
        "unresolved_obligations": [],
        "root_obligations": [],
        "root_obligation_closed": False,
        "root_goal_spec": {},
        "root_goal_status": "NO_CANDIDATE",
        "root_goal_closure": {},
        "root_closure_fact_ids": [],
        "stagnant_rounds": {},
        "step_tool_call_counts": {},
        "step_conflict_arbitrations": {},
        "final_verification_arbitrations": 0,
        "final_verification_panel_state": {},
=======
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
        "used_tool_calls": 0,
        "used_reasoning_rounds": 0,
        "max_reroutes": max_reroutes,
        "used_reroutes": 0,
        "verification_status": "pending",
        "solve_progress": [],
        "_tool_seq": 0,
        "_conclusion_seq": 0,
        "remaining_budget": {
            "reroutes": max_reroutes,
        },
        "conversation_messages": [],
    }


def normalize_node_result(
    result: Dict[str, Any] | None,
    state: OpenAIMathGraphState | Dict[str, Any],
    *,
    node: str,
) -> Dict[str, Any]:
    """Convert a node's legacy trace payload into append-only event_log data."""

    normalized = dict(result or {})
    raw_events = normalized.pop("event_log", None)
    if raw_events is None:
        raw_events = normalized.pop("trace", [])
    if isinstance(raw_events, dict):
        raw_events = [raw_events]
    if not isinstance(raw_events, list):
        raw_events = []

    previous = state.get("event_log", []) if isinstance(state, dict) else []
    previous_count = len(previous) if isinstance(previous, list) else 0
    events: list[Dict[str, Any]] = []
    for offset, item in enumerate(raw_events, start=1):
        if not isinstance(item, dict):
            continue
        event = dict(item)
        event.setdefault("event_id", f"event_{previous_count + offset:05d}")
        event.setdefault("node", node)
        events.append(event)
    normalized["event_log"] = events
    return normalized


def render_trace(event_log: Any) -> list[Dict[str, Any]]:
    """Render a compact, human-readable trace from the full event stream."""

    if not isinstance(event_log, list):
        return []
    rendered: list[Dict[str, Any]] = []
    for item in event_log:
        if not isinstance(item, dict):
            continue
        content = item.get("content", {})
        rendered.append(
            {
                "event_id": item.get("event_id", ""),
                "step": item.get("step", ""),
                "event_type": item.get("event_type", ""),
                "content": _compact_trace_content(
                    str(item.get("event_type") or ""),
                    content if isinstance(content, dict) else {"value": content},
                ),
            }
        )
    return rendered


def _compact_trace_content(event_type: str, content: Dict[str, Any]) -> Dict[str, Any]:
    keys_by_event = {
        "algorithm_selected": ("algorithm", "version"),
        "problem_received": ("idx", "problem"),
        "problem_understood": (
            "problem_type",
            "subfield_candidates",
            "target",
            "domain",
            "answer_type",
            "parse_ok",
            "fallback_used",
            "parse_error",
        ),
        "workflow_selected": ("workflow",),
<<<<<<< HEAD
        "route_selected": (
            "subject",
            "subfield",
            "methods",
            "fallback_methods",
            "tools",
            "task_type",
            "skill_name",
            "reference_files",
            "verifier_profile",
            "skill_confidence",
            "secondary_domains",
            "skill_review_required",
            "skill_candidates",
            "skill_routing_method",
            "skill_routing_reason",
            "skill_topic",
            "skill_topic_candidates",
            "skill_retrieval_candidates",
            "skill_routing_trace",
            "derived_skill",
            "derived_skill_candidates",
            "derived_routing_method",
            "derived_routing_reason",
        ),
        "context_assembled": ("safety_constraint_count", "reference_files"),
=======
        "route_selected": ("subject", "subfield", "methods", "fallback_methods", "rules", "tools"),
        "context_assembled": ("applicable_rules", "forbidden_step_count"),
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
        "action_proposed": ("round", "action", "tool_call_count", "conclusion_count", "error_code"),
        "action_rejected": ("round", "action", "tool_call_count", "error_code"),
        "answer_formatted": ("round", "success", "part_count", "answer", "parse_error"),
        "answer_finalized": (
            "source",
            "verification_status",
            "answer_available",
            "answer_valid",
            "format_valid",
            "final_answer",
        ),
        "answer_unavailable": ("source", "verification_status", "final_answer"),
        "proof_finalized": (
            "source",
            "conclusions_count",
            "verification_status",
            "answer_valid",
            "final_answer",
        ),
        "proof_finalization_rejected": (
            "source",
            "conclusions_count",
            "verification_status",
            "answer_valid",
            "final_answer",
        ),
    }
    if event_type == "tools_executed":
        requests = [
            {
                "request_id": request.get("id") or request.get("request_id", ""),
                "tool_name": request.get("tool_name", ""),
                "arguments": request.get("arguments", {}),
            }
            for request in content.get("requests", [])
            if isinstance(request, dict)
        ]
        results = [
            {
                "request_id": result.get("request_id", ""),
                "tool_name": result.get("tool_name", ""),
                "status": result.get("status", ""),
                "result": result.get("result", ""),
                "error": result.get("error", ""),
                "error_type": result.get("error_type", ""),
                "retryable": bool(result.get("retryable", False)),
            }
            for result in content.get("results", [])
            if isinstance(result, dict)
        ]
        return {"round": content.get("round", 0), "requests": requests, "results": results}

    keys = keys_by_event.get(event_type)
    if keys is None:
        return {
            key: value
            for key, value in content.items()
            if key not in {"model", "context", "cache_key", "raw_response", "normalized_response"}
        }
    return {key: content[key] for key in keys if key in content and content[key] not in (None, "", [], {})}


def append_route_history(
    solve_state: Dict[str, Any] | None,
    route: Dict[str, Any],
    *,
    event: str,
    reason: str = "",
    requested_tool: str = "",
) -> Dict[str, Any]:
    """Append a compact route snapshot while keeping the current route separate."""

    updated = merge_solve_state(solve_state)
    history = list(updated.get("route_history", []) or [])
    record: Dict[str, Any] = {
        "step": len(history) + 1,
        "event": str(event or "route_selected"),
        "route": dict(route or {}),
    }
    if reason:
        record["reason"] = str(reason)
    if requested_tool:
        record["requested_tool"] = str(requested_tool)
    updated["route_history"] = [*history, record]
    return updated


def state_scope(state: OpenAIMathGraphState) -> Dict[str, Any]:
    solve_state = state.get("solve_state", {})
    return solve_state if isinstance(solve_state, dict) else {}


def state_value(state: OpenAIMathGraphState, key: str, default: Any = None) -> Any:
    if isinstance(state, dict) and key in state:
        value = state.get(key)
        if value not in (None, "", [], {}):
            return value
    value = state_scope(state).get(key, default)
    return default if value in (None, "", [], {}) else value


def merge_solve_state(solve_state: Dict[str, Any] | None, **updates: Any) -> Dict[str, Any]:
<<<<<<< HEAD
    merged = reduce_solve_state(solve_state, updates)
    mapping_fields = {
        "tool_evidence",
        "tool_transactions",
        "tool_transaction_index",
        "tool_artifacts",
        "fact_ledger",
        "working_fact_ledger",
        "conclusions",
        "verified_conclusions",
        "working_conclusions",
        "failed_conclusions",
        "unresolved_conclusions",
    }
=======
    merged = dict(solve_state or {})
    mapping_fields = {"tool_evidence", "conclusions", "verified_conclusions", "failed_conclusions", "unresolved_conclusions"}
    for key, value in updates.items():
        if value is None:
            continue
        if key in mapping_fields:
            current = dict(merged.get(key, {}) or {})
            if isinstance(value, dict):
                current.update(value)
            merged[key] = current
        else:
            merged[key] = value
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
    for key in mapping_fields:
        merged.setdefault(key, {})
    merged.setdefault("route_history", [])
    merged.setdefault("problem", "")
    merged.setdefault("remaining_budget", {})
    merged.setdefault("_tool_seq", 0)
    merged.setdefault("_conclusion_seq", 0)
    return merged


def refresh_remaining_budget(solve_state: Dict[str, Any]) -> Dict[str, Any]:
    refreshed = dict(solve_state or {})
    remaining = dict(refreshed.get("remaining_budget", {}) or {})
    for key, max_key, used_key in (("reroutes", "max_reroutes", "used_reroutes"),):
        if max_key in refreshed:
            remaining[key] = max(0, safe_int(refreshed.get(max_key), 0) - safe_int(refreshed.get(used_key), 0))
    refreshed["remaining_budget"] = remaining
    return refreshed


def commit_tool_evidence(
    solve_state: Dict[str, Any] | None,
    *,
    request_id: str,
    source: Dict[str, Any],
    status: str,
    result: Any,
    result_type: str = "",
    verified: bool = False,
    error: str = "",
    error_type: str = "",
    retryable: bool = False,
    phase: str = "",
    count_tool_call: bool = False,
) -> tuple[Dict[str, Any], Dict[str, Any]]:
    updated = merge_solve_state(solve_state)
    sequence = safe_int(updated.get("_tool_seq"), 0) + 1
    updated["_tool_seq"] = sequence
    tool_record = mathmcp_protocol.build_tool_evidence(
        tool_id=f"tool_{sequence:03d}",
        request_id=request_id,
        source=source,
        status=status,
        result=result,
        result_type=result_type,
        verified=verified,
        error=error or None,
        error_type=error_type,
        retryable=retryable,
    ).to_dict()
    tool_record["phase"] = phase
    tool_evidence = dict(updated.get("tool_evidence", {}) or {})
    tool_evidence[tool_record["tool_id"]] = tool_record
    updated["tool_evidence"] = tool_evidence
    if count_tool_call:
        updated["used_tool_calls"] = safe_int(updated.get("used_tool_calls"), 0) + 1
        updated = refresh_remaining_budget(updated)
    return updated, tool_record


def normalize_conclusion_type(value: Any) -> str:
    return mathmcp_protocol.normalize_conclusion_type(value) or "logical"


def commit_conclusion(
    solve_state: Dict[str, Any] | None,
    *,
    part_id: int,
    content: str,
    role: str,
    conclusion_type: str,
    tool_ids: Iterable[str] | None = None,
    depends_on: Iterable[str] | None = None,
    status: str = "unresolved",
    verification_kind: str = "",
    conclusion_id: str = "",
) -> tuple[Dict[str, Any], Dict[str, Any]]:
    updated = merge_solve_state(solve_state)
    if not conclusion_id:
        sequence = safe_int(updated.get("_conclusion_seq"), 0) + 1
        updated["_conclusion_seq"] = sequence
        conclusion_id = f"conclusion_{sequence:03d}"
    normalized_type = normalize_conclusion_type(conclusion_type)
    normalized_role = str(role or "").strip().lower() or (
        "computed" if normalized_type in CONCLUSION_TYPES_REQUIRING_EVIDENCE else "inferred"
    )
    conclusion = mathmcp_protocol.build_conclusion(
        conclusion_id=conclusion_id,
        part_id=part_id,
        content=content,
        role=normalized_role,
        conclusion_type=normalized_type,
        tool_ids=tool_ids,
        depends_on=depends_on,
        status=status,
        verification_kind=verification_kind or normalized_type,
    ).to_dict()
    state_for_validation = dict(updated)
    tool_refs_valid = mathmcp_protocol.validate_conclusion(conclusion, state_for_validation)
    if status == "verified" and not tool_refs_valid:
        conclusion["status"] = "unresolved"
    conclusions = dict(updated.get("conclusions", {}) or {})
    conclusions[conclusion_id] = conclusion
    updated["conclusions"] = conclusions
    bucket_name = {
        "verified": "verified_conclusions",
        "failed": "failed_conclusions",
    }.get(conclusion["status"], "unresolved_conclusions")
    bucket = dict(updated.get(bucket_name, {}) or {})
    bucket[conclusion_id] = conclusion
    updated[bucket_name] = bucket
    return updated, conclusion


def route_from_dict(data: Dict[str, Any]) -> RouteDecision:
    return RouteDecision(
        subject=str(data.get("subject", "general")),
        subfield=str(data.get("subfield", "general")),
        methods=string_list(data.get("methods")),
        fallback_methods=string_list(data.get("fallback_methods")),
        tools=string_list(data.get("tools")),
<<<<<<< HEAD
        task_type=str(data.get("task_type", "compute")),
        skill_name=str(data.get("skill_name", "")),
        reference_files=string_list(data.get("reference_files")),
        verifier_profile=str(data.get("verifier_profile", "llm_judge")),
        skill_confidence=float(data.get("skill_confidence", 0.0) or 0.0),
        secondary_domains=string_list(data.get("secondary_domains")),
        skill_review_required=bool(data.get("skill_review_required", False)),
        skill_candidates=string_list(data.get("skill_candidates")),
        skill_routing_method=str(data.get("skill_routing_method", "")),
        skill_routing_reason=str(data.get("skill_routing_reason", "")),
        skill_topic=str(data.get("skill_topic", "")),
        skill_topic_candidates=string_list(data.get("skill_topic_candidates")),
        skill_retrieval_candidates=string_list(data.get("skill_retrieval_candidates")),
        derived_skill=str(data.get("derived_skill", "")),
        derived_skill_candidates=string_list(data.get("derived_skill_candidates")),
        derived_routing_method=str(data.get("derived_routing_method", "")),
        derived_routing_reason=str(data.get("derived_routing_reason", "")),
        skill_routing_trace=[
            item for item in (data.get("skill_routing_trace") or []) if isinstance(item, dict)
        ],
=======
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
    )


def route_from_graph_state(state: OpenAIMathGraphState) -> RouteDecision:
    data = state_value(state, "route", {}) or {}
    return route_from_dict(data if isinstance(data, dict) else {})


def parsed_problem_from_graph_state(state: OpenAIMathGraphState) -> ParsedProblem:
    data = state_value(state, "parsed", {}) or {}
    if not isinstance(data, dict):
        data = {}
    problem_type = data.get("problem_type", "general")
    if isinstance(problem_type, list):
        problem_type = next((item for item in problem_type if str(item).strip()), "general")
    return ParsedProblem(
        problem_type=str(problem_type or "general"),
        subfield_candidates=string_list(data.get("subfield_candidates"))[:5],
        variables=string_list(data.get("variables")),
        conditions=string_list(data.get("conditions")),
        target=str(data.get("target", "unknown")),
        domain=str(data.get("domain", "unknown")),
        answer_type=str(data.get("answer_type", "expression")),
    )


def skill_context_from_graph_state(state: OpenAIMathGraphState) -> SkillContext:
    data = state_value(state, "skill_context", {}) or {}
    if not isinstance(data, dict):
        data = {}
<<<<<<< HEAD
    return SkillContext(
        safety_constraints=string_list(data.get("safety_constraints")),
        reference_files=string_list(data.get("reference_files")),
        reference_text=str(data.get("reference_text", "")),
=======
    return RuleContext(
        applicable_rules=list(data.get("applicable_rules", [])),
        forbidden_steps=list(data.get("forbidden_steps", [])),
        skills=list(data.get("skills", [])),
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
    )


def facts_from_parsed(parsed: ParsedProblem) -> list[str]:
    facts: list[str] = []
    if parsed.problem_type:
        facts.append(f"problem_type={parsed.problem_type}")
    if parsed.variables:
        facts.append(f"variables={','.join(parsed.variables[:8])}")
    facts.extend(f"condition={condition}" for condition in parsed.conditions[:6])
    if parsed.target:
        facts.append(f"target={parsed.target}")
    if parsed.answer_type:
        facts.append(f"answer_type={parsed.answer_type}")
    return facts


def math_state_from_graph_state(state: OpenAIMathGraphState) -> MathState:
    return MathState(
        parsed=dict(state_value(state, "parsed", {}) or {}),
        routes=list(state_value(state, "routes", []) or []),
<<<<<<< HEAD
        hard_constraints=list(state_value(state, "hard_constraints", []) or []),
=======
        rules=list(state_value(state, "rules", []) or []),
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
        active_tools=list(state_value(state, "active_tools", []) or []),
        capabilities=list(state_value(state, "capabilities", []) or []),
        loaded_tools=list(state_value(state, "loaded_tools", []) or []),
        verified_facts=list(state_value(state, "verified_facts", []) or []),
        conclusions=list(state_value(state, "conclusions", []) or []),
        verified_conclusions=list(state_value(state, "verified_conclusions", []) or []),
        failed_conclusions=list(state_value(state, "failed_conclusions", []) or []),
        latest_tool_evidence=list(state_value(state, "latest_tool_evidence", []) or []),
        attempts=list(state_value(state, "attempts", []) or []),
        candidate_pool=list(state_value(state, "candidate_pool", []) or []),
        best_observed_candidate=state_value(state, "best_observed_candidate") or None,
        verified_solution=state_value(state, "verified_solution") or None,
        verification_report=dict(state_value(state, "verification_report", {}) or {}),
        budgets=dict(state_value(state, "budgets", {}) or {}),
        solve_state=dict(state_value(state, "solve_state", {}) or {}),
        policy_action=str(state_value(state, "policy_action", "") or ""),
        policy_plan=list(state_value(state, "policy_plan", []) or []),
        policy_current_step=safe_int(state_value(state, "policy_current_step"), 0),
        policy_decision_summary=str(state_value(state, "policy_decision_summary", "") or ""),
        tool_feedback=list(state_value(state, "tool_feedback", []) or []),
        errors=list(state_value(state, "errors", []) or []),
    )


def state_summary(state: MathState | None) -> Dict[str, Any]:
    """Build compact diagnostics without exposing environment internals."""

    if state is None:
        return {}
    return {
        "parsed_problem_type": state.parsed.get("problem_type", []),
        "latest_subject": state.routes[-1].get("subject", "general") if state.routes else "general",
        "latest_subfield": state.routes[-1].get("subfield", "general") if state.routes else "general",
        "route_count": len(state.routes),
        "skill_context_loaded": bool(state.solve_state.get("skill_context")),
        "attempt_count": len(state.attempts),
        "candidate_pool_count": len(state.candidate_pool),
        "error_count": len(state.errors),
        "has_verified_solution": state.verified_solution is not None,
        "best_observed_candidate_id": (
            state.best_observed_candidate.get("candidate_id") if state.best_observed_candidate else None
        ),
        "active_tools_count": len(state.active_tools),
        "verified_conclusions_count": len(state.verified_conclusions),
        "failed_conclusions_count": len(state.failed_conclusions),
        "verification_report": state.verification_report,
        "budgets": state.budgets,
        "policy_action": state.policy_action,
        "tool_feedback_count": len(state.tool_feedback),
    }


__all__ = [
    "OpenAIMathGraphState",
    "NodeResult",
    "append_route_history",
    "commit_conclusion",
    "commit_tool_evidence",
    "facts_from_parsed",
    "initial_solve_state",
    "math_state_from_graph_state",
    "merge_solve_state",
    "normalize_conclusion_type",
    "normalize_node_result",
    "parsed_problem_from_graph_state",
    "refresh_remaining_budget",
    "route_from_dict",
    "route_from_graph_state",
    "render_trace",
    "skill_context_from_graph_state",
    "safe_int",
    "state_summary",
    "state_scope",
    "state_value",
    "string_list",
]

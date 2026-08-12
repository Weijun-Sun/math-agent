# Intern 状态契约：定义图状态以及节点共享的状态读写操作。
from __future__ import annotations

import operator
from contextvars import ContextVar, Token
from typing import Annotated, Any, Dict, Iterable, TypedDict

from math_agent.agent_algorithms.nodes.reason_actions import CONCLUSION_TYPES_REQUIRING_EVIDENCE
from math_agent.agent_algorithms.knowledge_state import empty_solution_graph
from math_agent.agent_algorithms.nodes import reason_actions as actions
from math_agent.agent_algorithms.schemas import MathState, ParsedProblem, RootGoalSpec, RouteDecision, SkillContext
from math_agent.agent_algorithms.nodes.plan_models import empty_plan_state
from math_agent.agent_algorithms.presentation import (
    localize_trace_event,
    restore_protocol_field_names,
)
from math_agent.agent_algorithms.runtime.reducers import reduce_solve_state


class InternGraphState(TypedDict, total=False):
    """LangGraph 外层状态；阶段数据统一存放在 ``solve_state``。"""

    problem: str
    metadata: Dict[str, Any]
    session_id: str
    solve_state: Dict[str, Any]
    event_log: Annotated[list[Dict[str, Any]], operator.add]
    llm_context: Dict[str, Any]
    final_response: str
    structured_result: Dict[str, Any]
    # 本地检查点恢复提示，由工作流入口策略消费，绝不会发送给模型。
    resume_node: str
    resume_from_node: str


NodeResult = Dict[str, Any]


_RUNTIME_EVENT_SINK: ContextVar[Any] = ContextVar(
    "math_agent_runtime_event_sink",
    default=None,
)


def set_runtime_event_sink(sink: Any) -> Token[Any]:
    """安装单次求解的实时事件接收端，不把回调放入图状态。"""

    return _RUNTIME_EVENT_SINK.set(sink)


def reset_runtime_event_sink(token: Token[Any]) -> None:
    """单次求解结束后恢复此前的实时事件接收端。"""

    _RUNTIME_EVENT_SINK.reset(token)


def emit_runtime_event(event_type: str, content: Dict[str, Any] | None = None) -> None:
    """转发紧凑运行时事件；日志记录绝不能破坏求解。"""

    sink = _RUNTIME_EVENT_SINK.get()
    if not callable(sink):
        return
    try:
        sink(str(event_type or "runtime_event"), **dict(content or {}))
    except Exception:
        return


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
    max_reasoning_rounds = safe_int(metadata.get("max_reasoning_rounds"), 15)
    max_total_reasoning_rounds = safe_int(
        metadata.get("max_total_reasoning_rounds"),
        200,
    )
    max_replans = max(0, min(8, safe_int(metadata.get("max_replans"), 8)))
    return {
        "session_id": session_id or str(metadata.get("session_id") or ""),
        "current_phase": "initialize",
        "problem": "",
        "route": {},
        "route_history": [],
        "active_capabilities": [],
        "active_tools": [],
        "loaded_tools": [],
        "loaded_skills": [],
        "planning_requested": bool(metadata.get("planning_requested", False)),
        "planning_enabled": False,
        "plan_state": empty_plan_state(),
    # 小型计划库：规划失败可以更新 latest_plan，但只有获准候选项可以替换
    # accepted_plan 和 active_plan。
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
    # 失败计数器刻意按层分离。只有路由/数学计数器可以阻塞步骤；协议和传输问题必须保持
    # 可恢复，且不能消耗数学预算。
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
        "tool_evidence": {},
        "tool_transactions": {},
        "tool_transaction_index": {},
        "tool_transaction_errors": [],
        "tool_transaction_metrics": {
            "transaction_count": 0,
            "successful_count": 0,
            "failed_count": 0,
            "materialized_count": 0,
            "consumed_count": 0,
            "reuse_count": 0,
            "real_execution_count": 0,
            "successful_tool_result_loss": 0,
            "successful_tool_without_artifact": 0,
            "unavailable_tool_execution": 0,
        },
        "tool_artifacts": {},
        "fact_ledger": {},
        "working_fact_ledger": {},
        "revoked_fact_ids": [],
        "solution_graph": empty_solution_graph(),
        "graph_version": 1,
        "graph_signature": "",
        "graph_stall_counts": {},
        "graph_invariant_issues": [],
        "conclusions": {},
        "verified_conclusions": {},
        "working_conclusions": {},
        "best_available_candidates": [],
        "failed_conclusions": {},
        "unresolved_conclusions": {},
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
        "used_tool_calls": 0,
        "used_reasoning_rounds": 0,
        "model_request_failures": 0,
        "max_reasoning_rounds": max_reasoning_rounds,
        "max_model_request_failures": safe_int(
            metadata.get("max_model_request_failures"), 2
        ),
        "step_reasoning_rounds": {},
        "step_verifier_protocol_failures": {},
        "max_total_reasoning_rounds": max_total_reasoning_rounds,
        "max_replans": max_replans,
        "max_reroutes": max_reroutes,
        "used_reroutes": 0,
        "used_replans": 0,
        "verification_status": "pending",
        "solve_progress": [],
        "_tool_seq": 0,
        "_conclusion_seq": 0,
        "remaining_budget": {
            "reroutes": max_reroutes,
            "reasoning_rounds": max_reasoning_rounds,
            "total_reasoning_rounds": max_total_reasoning_rounds,
            "replans": max_replans,
        },
        "conversation_messages": [],
    }


def normalize_node_result(
    result: Dict[str, Any] | None,
    state: InternGraphState | Dict[str, Any],
    *,
    node: str,
) -> Dict[str, Any]:
    """将节点结果规范化为只追加事件日志数据。"""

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
        emit_runtime_event(
            str(event.get("event_type") or "node_event"),
            {
                "node": event.get("node", node),
                "step": event.get("step", ""),
                "content": event.get("content", {}),
            },
        )
    normalized["event_log"] = events
    return normalized


def render_trace(event_log: Any) -> list[Dict[str, Any]]:
    """根据内部事件流呈现紧凑中文轨迹。"""

    if not isinstance(event_log, list):
        return []
    rendered: list[Dict[str, Any]] = []
    for item in event_log:
        if not isinstance(item, dict):
            continue
        if str(item.get("event_type") or "") == "state_committed":
            continue
        content = item.get("content", {})
        rendered.append(
            restore_protocol_field_names(
                localize_trace_event(
                    item,
                    _compact_trace_content(
                        str(item.get("event_type") or ""),
                        content if isinstance(content, dict) else {"value": content},
                    ),
                )
            )
        )
    return rendered


def _compact_trace_content(event_type: str, content: Dict[str, Any]) -> Dict[str, Any]:
    keys_by_event = {
        "problem_received": ("idx", "problem"),
        "problem_understood": (
            "subject",
            "subfield_candidates",
            "problem",
            "target",
            "answer_type",
            "parse_ok",
            "heuristic_used",
            "parse_error",
        ),
        "workflow_selected": ("workflow",),
        "route_selected": (
            "subject",
            "subfield",
            "methods",
            "tools",
            "task_type",
            "skill_name",
            "reference_files",
            "verifier_profile",
            "skill_confidence",
            "secondary_domains",
            "skill_review_required",
            "skill_routing_method",
            "skill_routing_reason",
            "skill_topic",
            "derived_skill",
            "derived_routing_method",
            "derived_routing_reason",
        ),
        "context_assembled": ("safety_constraint_count", "reference_files"),
        "plan_created": (
            "critic_llm_enabled",
            "parse_error",
            "plan_version",
            "planner_attempt_count",
            "step_count",
            "strategy",
            "review_mode",
        ),
        "plan_step_selected": (
            "step_id",
            "goal",
            "dependencies",
            "attempt_id",
        ),
        "plan_step_committed": (
            "step_id",
            "status",
            "artifact_id",
            "result",
        ),
        "step_verification_passed": (
            "step_id",
            "status",
            "verification_type",
            "committed_fact_ids",
        ),
        "step_verification_failed": (
            "step_id",
            "status",
            "reason_type",
            "issues",
            "repair_hint",
        ),
        "final_verification_passed": (
            "passed",
            "failure_count",
            "verification_type",
            "issues",
        ),
        "final_verification_failed": (
            "passed",
            "failure_count",
            "verification_type",
            "issues",
        ),
        "integration_completed": (
            "candidate_count",
            "selected_candidate_id",
        ),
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
                "result": _compact_tool_result(result.get("result", "")),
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


def _compact_tool_result(value: Any) -> Any:
    """只保留模型辅助工具结果中与审查相关的字段。"""

    if not isinstance(value, dict):
        return value
    keys = (
        "status",
        "result",
        "method",
        "code_summary",
        "stdout",
    )
    return {
        key: value[key]
        for key in keys
        if key in value and value[key] not in (None, "", [], {})
    }


def append_route_history(
    solve_state: Dict[str, Any] | None,
    route: Dict[str, Any],
    *,
    event: str,
    reason: str = "",
) -> Dict[str, Any]:
    """追加紧凑路由快照，同时单独保留当前路由。"""

    updated = merge_solve_state(solve_state)
    history = list(updated.get("route_history", []) or [])
    record: Dict[str, Any] = {
        "step": len(history) + 1,
        "event": str(event or "route_selected"),
        "route": dict(route or {}),
    }
    if reason:
        record["reason"] = str(reason)
    updated["route_history"] = [*history, record]
    return updated


def state_scope(state: InternGraphState) -> Dict[str, Any]:
    solve_state = state.get("solve_state", {})
    return solve_state if isinstance(solve_state, dict) else {}


def state_value(state: InternGraphState, key: str, default: Any = None) -> Any:
    if isinstance(state, dict) and key in state:
        value = state.get(key)
        if value not in (None, "", [], {}):
            return value
    value = state_scope(state).get(key, default)
    return default if value in (None, "", [], {}) else value


def merge_solve_state(solve_state: Dict[str, Any] | None, **updates: Any) -> Dict[str, Any]:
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
    for key in mapping_fields:
        merged.setdefault(key, {})
    merged.setdefault("route_history", [])
    merged.setdefault("problem", "")
    merged.setdefault("remaining_budget", {})
    merged.setdefault("_tool_seq", 0)
    merged.setdefault("_conclusion_seq", 0)
    return merged


def plan_bank_updates(
    solve_state: Dict[str, Any] | None,
    plan_state: Dict[str, Any],
) -> Dict[str, Any]:
    """使执行进度与冻结计划契约保持同步。"""

    current = dict(solve_state or {})
    plan = dict(plan_state or {})
    plan_id = str(plan.get("plan_id") or "").strip()
    if not plan_id:
        return {}
    updates: Dict[str, Any] = {}
    if str(current.get("active_plan_id") or "") == plan_id:
        updates["active_plan"] = plan
    if str(current.get("accepted_plan_id") or "") == plan_id:
        updates["accepted_plan"] = plan
    return updates


def refresh_remaining_budget(solve_state: Dict[str, Any]) -> Dict[str, Any]:
    refreshed = dict(solve_state or {})
    remaining = dict(refreshed.get("remaining_budget", {}) or {})
    for key, max_key, used_key in (
        ("reroutes", "max_reroutes", "used_reroutes"),
        ("replans", "max_replans", "used_replans"),
    ):
        if max_key in refreshed:
            remaining[key] = max(0, safe_int(refreshed.get(max_key), 0) - safe_int(refreshed.get(used_key), 0))
    current_step_id = str(refreshed.get("current_step_id") or "").strip()
    step_rounds = refreshed.get("step_reasoning_rounds", {}) or {}
    step_used = safe_int(step_rounds.get(current_step_id), 0) if isinstance(step_rounds, dict) and current_step_id else 0
    remaining["reasoning_rounds"] = max(
        0,
        safe_int(refreshed.get("max_reasoning_rounds"), 0) - step_used,
    )
    remaining["total_reasoning_rounds"] = max(
        0,
        safe_int(refreshed.get("max_total_reasoning_rounds"), 0)
        - safe_int(refreshed.get("used_reasoning_rounds"), 0),
    )
    refreshed["remaining_budget"] = remaining
    return refreshed


def record_unknown_cause(
    solve_state: Dict[str, Any] | None,
    cause: str,
    *,
    detail: str = "",
) -> Dict[str, Any]:
    """记录输出 UNKNOWN 的原因，使故障保持可诊断。"""

    updated = merge_solve_state(solve_state)
    normalized = str(cause or "state_incomplete").strip().lower() or "state_incomplete"
    record = {
        "cause": normalized,
        "detail": str(detail or "").strip(),
    }
    causes = list(updated.get("unknown_causes", []) or [])
    causes.append(record)
    metrics = dict(updated.get("reliability_metrics", {}) or {})
    by_cause = dict(metrics.get("unknown_causes", {}) or {})
    by_cause[normalized] = safe_int(by_cause.get(normalized), 0) + 1
    metrics["unknown_causes"] = by_cause
    metrics["unknown_rate_by_cause"] = dict(by_cause)
    planning_metrics = dict(updated.get("planning_metrics", {}) or {})
    if normalized in {"plan_invalid", "root_obligation_unclosed", "planner_exhausted"}:
        try:
            planning_metrics["unknown_due_to_plan_error"] = int(
                planning_metrics.get("unknown_due_to_plan_error", 0) or 0
            ) + 1
        except (TypeError, ValueError):
            planning_metrics["unknown_due_to_plan_error"] = 1
    updated["planning_metrics"] = planning_metrics
    updated["unknown_causes"] = causes
    updated["unknown_cause"] = normalized
    updated["reliability_metrics"] = metrics
    return updated


def commit_tool_evidence(
    solve_state: Dict[str, Any] | None,
    *,
    request_id: str,
    step_id: str = "",
    request_key: str = "",
    source: Dict[str, Any],
    status: str,
    result: Any,
    subproblem: str = "",
    result_type: str = "",
    verified: bool = False,
    usable: bool = False,
    result_status: str = "",
    error: str = "",
    error_type: str = "",
    retryable: bool = False,
    phase: str = "",
    count_tool_call: bool = False,
    artifact_id: str = "",
    transaction_id: str = "",
    idempotency_key: str = "",
    tool_call_id: str = "",
    error_code: str = "",
) -> tuple[Dict[str, Any], Dict[str, Any]]:
    updated = merge_solve_state(solve_state)
    sequence = safe_int(updated.get("_tool_seq"), 0) + 1
    updated["_tool_seq"] = sequence
    tool_record = actions.build_tool_evidence(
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
    tool_record["step_id"] = str(step_id or "").strip()
    tool_record["request_key"] = str(request_key or "").strip()
    tool_record["subproblem"] = str(subproblem or "").strip()
    tool_record["usable"] = bool(usable)
    tool_record["result_status"] = str(result_status or "").strip().lower()
    tool_record["artifact_id"] = str(artifact_id or "").strip()
    tool_record["transaction_id"] = str(transaction_id or "").strip()
    tool_record["idempotency_key"] = str(idempotency_key or "").strip()
    tool_record["tool_call_id"] = str(tool_call_id or request_id or "").strip()
    tool_record["error_code"] = str(error_code or "").strip().upper()
    tool_evidence = dict(updated.get("tool_evidence", {}) or {})
    tool_evidence[tool_record["tool_id"]] = tool_record
    updated["tool_evidence"] = tool_evidence
    if count_tool_call:
        updated["used_tool_calls"] = safe_int(updated.get("used_tool_calls"), 0) + 1
        updated = refresh_remaining_budget(updated)
    return updated, tool_record


def commit_verified_fact(
    solve_state: Dict[str, Any] | None,
    *,
    fact_id: str,
    step_id: str,
    goal: str,
    input_text: str,
    result: str,
    depends_on_steps: Iterable[str] | None = None,
    evidence_ids: Iterable[str] | None = None,
    depends_on_fact_ids: Iterable[str] | None = None,
    source_artifact_id: str = "",
    plan_version: int = 0,
    verification: Dict[str, Any] | None = None,
    statement: str = "",
    fact_type: str = "",
    assumptions: Iterable[str] | None = None,
    scope: Dict[str, Any] | None = None,
    quantifier: str = "",
    proof_artifact: Dict[str, Any] | None = None,
) -> tuple[Dict[str, Any], Dict[str, Any]]:
    """提交一个已验证事实，并保留完整依赖和证据范围。"""

    updated = merge_solve_state(solve_state)
    normalized_id = str(fact_id or "").strip()
    normalized_result = str(result or "").strip()
    if not normalized_id:
        raise ValueError("fact_id is required")
    if not normalized_result:
        raise ValueError("verified fact result is required")

    verification_record = dict(verification or {})
    verification_status = str(
        verification_record.get("review_status")
        or verification_record.get("status")
        or "passed"
    ).strip().lower()
    if verification_status not in {"passed", "verified"}:
        raise ValueError("only passed verification may enter the fact ledger")

    dependency_steps = list(dict.fromkeys(
        str(item).strip() for item in (depends_on_steps or []) if str(item).strip()
    ))
    evidence = list(dict.fromkeys(
        str(item).strip() for item in (evidence_ids or []) if str(item).strip()
    ))
    facts = dict(updated.get("fact_ledger", {}) or {})
    explicit_dependencies = list(dict.fromkeys(
        str(item).strip()
        for item in (depends_on_fact_ids or [])
        if str(item).strip()
    ))
    invalid_fact_dependencies = [
        fact_id
        for fact_id in explicit_dependencies
        if not isinstance(facts.get(fact_id), dict)
        or str(facts[fact_id].get("status") or "").lower() != "verified"
        or not bool(facts[fact_id].get("active", True))
    ]
    if invalid_fact_dependencies:
        raise ValueError(
            "verified fact cites unavailable facts: "
            + ", ".join(invalid_fact_dependencies)
        )
    dependency_fact_ids = []
    missing_dependencies = []
    for dependency_step in dependency_steps:
        matching = [
            existing_id
            for existing_id, existing in facts.items()
            if isinstance(existing, dict)
            and str(existing.get("status") or "").lower() == "verified"
            and bool(existing.get("active", True))
            and str(existing.get("step_id") or "") == dependency_step
        ]
        if not matching:
            missing_dependencies.append(dependency_step)
        dependency_fact_ids.extend(matching)
    if missing_dependencies:
        raise ValueError(
            "verified fact depends on unavailable steps: "
            + ", ".join(missing_dependencies)
        )
    fact = {
        "fact_id": normalized_id,
        "step_id": str(step_id or "").strip(),
        "goal": str(goal or "").strip(),
        "input": str(input_text or "").strip(),
        "result": normalized_result,
        "statement": str(statement or normalized_result).strip(),
        "fact_type": str(fact_type or "").strip(),
        "assumptions": list(dict.fromkeys(
            str(item).strip() for item in (assumptions or []) if str(item).strip()
        )),
        "scope": dict(scope or {}),
        "quantifier": str(quantifier or "").strip(),
        "proof_artifact": dict(proof_artifact or {}),
        "status": "verified",
        "trust_status": "verified",
        "verification_strength": str(
            verification_record.get("verification_type")
            or verification_record.get("verification_strength")
            or "deterministic_nonempty"
        ).strip(),
        "active": True,
        "usable_as_premise": True,
        "depends_on": list(dict.fromkeys([*dependency_fact_ids, *explicit_dependencies])),
        "depends_on_steps": dependency_steps,
        "evidence_ids": evidence,
        "source_artifact_id": str(source_artifact_id or normalized_id).strip(),
        "plan_version": int(plan_version or 0),
        "verification": verification_record,
    }

    fingerprint = _fact_fingerprint(fact)
    duplicate_id = next(
        (
            existing_id
            for existing_id, existing in facts.items()
            if isinstance(existing, dict)
            and str(existing.get("status") or "").lower() == "verified"
            and _fact_fingerprint(existing) == fingerprint
        ),
        "",
    )
    if duplicate_id and duplicate_id != normalized_id:
        existing = dict(facts[duplicate_id])
        existing["evidence_ids"] = list(dict.fromkeys([
            *list(existing.get("evidence_ids", []) or []),
            *evidence,
        ]))
        existing["source_artifact_ids"] = list(dict.fromkeys([
            *list(existing.get("source_artifact_ids", []) or []),
            str(existing.get("source_artifact_id") or duplicate_id),
            str(source_artifact_id or normalized_id),
        ]))
        facts[duplicate_id] = existing
        updated["fact_ledger"] = facts
        return updated, existing

    fact["source_artifact_ids"] = [fact["source_artifact_id"]]
    facts[normalized_id] = fact
    updated["fact_ledger"] = facts
    return updated, fact


def _fact_fingerprint(fact: Dict[str, Any]) -> tuple[str, str, tuple[str, ...]]:
    return (
        " ".join(str(fact.get("result") or "").casefold().split()),
        " ".join(str(fact.get("input") or "").casefold().split()),
        tuple(sorted(str(item).strip() for item in fact.get("depends_on_steps", []) or [])),
    )


def normalize_conclusion_type(value: Any) -> str:
    return actions.normalize_conclusion_type(value) or "logical"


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
    conclusion = actions.build_conclusion(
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
    tool_refs_valid = actions.validate_conclusion(conclusion, state_for_validation)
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
        tools=string_list(data.get("tools")),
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
    )


def route_from_graph_state(state: InternGraphState) -> RouteDecision:
    data = state_value(state, "route", {}) or {}
    return route_from_dict(data if isinstance(data, dict) else {})


def parsed_problem_from_graph_state(state: InternGraphState) -> ParsedProblem:
    data = state_value(state, "parsed", {}) or {}
    if not isinstance(data, dict):
        data = {}
    subject = data.get("subject", "")
    if isinstance(subject, list):
        subject = next((item for item in subject if str(item).strip()), "")
    return ParsedProblem(
        subject=str(subject or ""),
        subfield_candidates=string_list(data.get("subfield_candidates"))[:5],
        variables=string_list(data.get("variables")),
        conditions=string_list(data.get("conditions")),
        hard_constraints=string_list(data.get("hard_constraints")),
        problem=str(data.get("problem", "")),
        target=str(data.get("target", "unknown")),
        answer_type=str(data.get("answer_type", "表达式")),
        root_goal_spec=RootGoalSpec(
            **{
                key: value
                for key, value in dict(data.get("root_goal_spec", {}) or {}).items()
                if key in RootGoalSpec.__dataclass_fields__
            }
        ),
    )


def skill_context_from_graph_state(state: InternGraphState) -> SkillContext:
    data = state_value(state, "skill_context", {}) or {}
    if not isinstance(data, dict):
        data = {}
    return SkillContext(
        safety_constraints=string_list(data.get("safety_constraints")),
        reference_files=string_list(data.get("reference_files")),
        reference_text=str(data.get("reference_text", "")),
    )


def facts_from_parsed(parsed: ParsedProblem) -> list[str]:
    facts: list[str] = []
    if parsed.subject:
        facts.append(f"subject={parsed.subject}")
    if parsed.variables:
        facts.append(f"variables={','.join(parsed.variables[:8])}")
    facts.extend(f"condition={condition}" for condition in parsed.conditions[:6])
    facts.extend(f"hard_constraint={constraint}" for constraint in parsed.hard_constraints[:6])
    if parsed.problem:
        facts.append(f"problem={parsed.problem}")
    if parsed.target:
        facts.append(f"target={parsed.target}")
    if parsed.answer_type:
        facts.append(f"answer_type={parsed.answer_type}")
    return facts


def math_state_from_graph_state(state: InternGraphState) -> MathState:
    return MathState(
        parsed=dict(state_value(state, "parsed", {}) or {}),
        routes=list(state_value(state, "routes", []) or []),
        hard_constraints=list(state_value(state, "hard_constraints", []) or []),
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
        current_strategy=str(state_value(state, "current_strategy", "") or ""),
        active_hypothesis=str(state_value(state, "active_hypothesis", "") or ""),
        failed_strategies=list(state_value(state, "failed_strategies", []) or []),
        counterexamples=list(state_value(state, "counterexamples", []) or []),
        proof_obligations=list(state_value(state, "proof_obligations", []) or []),
        unresolved_obligations=list(state_value(state, "unresolved_obligations", []) or []),
        tool_feedback=list(state_value(state, "tool_feedback", []) or []),
        errors=list(state_value(state, "errors", []) or []),
    )


def state_summary(state: MathState | None) -> Dict[str, Any]:
    """构建紧凑诊断信息，不暴露环境内部细节。"""

    if state is None:
        return {}
    return {
        "parsed_subject": state.parsed.get("subject", ""),
        "latest_subject": state.routes[-1].get("subject", "general") if state.routes else "general",
        "latest_subfield": state.routes[-1].get("subfield", "general") if state.routes else "general",
        "route_count": len(state.routes),
        "skill_context_loaded": bool(state.solve_state.get("skill_context")),
        "attempt_count": len(state.attempts),
        "candidate_pool_count": len(state.candidate_pool),
        "error_count": len(state.errors),
        "hard_constraints_count": len(state.hard_constraints),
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
        "current_strategy": state.current_strategy,
        "failed_strategies_count": len(state.failed_strategies),
        "proof_obligations_count": len(state.proof_obligations),
        "tool_feedback_count": len(state.tool_feedback),
    }


__all__ = [
    "InternGraphState",
    "NodeResult",
    "append_route_history",
    "commit_conclusion",
    "commit_verified_fact",
    "commit_tool_evidence",
    "facts_from_parsed",
    "initial_solve_state",
    "math_state_from_graph_state",
    "merge_solve_state",
    "plan_bank_updates",
    "emit_runtime_event",
    "set_runtime_event_sink",
    "reset_runtime_event_sink",
    "normalize_conclusion_type",
    "normalize_node_result",
    "parsed_problem_from_graph_state",
    "refresh_remaining_budget",
    "record_unknown_cause",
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

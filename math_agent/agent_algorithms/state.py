# Intern 状态契约：定义图状态以及节点共享的状态读写操作。
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
import json
import operator
from contextvars import ContextVar, Token
from typing import Annotated, Any, Dict, Mapping, TypedDict

from math_agent.agent_algorithms.agents.planner_agent import empty_plan_state
from math_agent.agent_algorithms.presentation import (
    localize_trace_event,
    restore_protocol_field_names,
)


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


NodeResult = Dict[str, Any]


@dataclass
class ParsedProblem:
    subject: str = ""
    subfield_candidates: list[str] = field(default_factory=list)
    variables: list[str] = field(default_factory=list)
    conditions: list[str] = field(default_factory=list)
    hard_constraints: list[str] = field(default_factory=list)
    target: str = "unknown"
    answer_type: str = "表达式"


@dataclass
class SkillContext:
    reference_text: str = ""
    selected_skills: list[str] = field(default_factory=list)


@dataclass
class RouteDecision:
    subject: str
    subfield: str
    methods: list[str] = field(default_factory=list)
    tools: list[str] = field(default_factory=list)
    task_type: str = "compute"
    skill_topic: str = ""
    derived_skill: str = ""


CONCLUSION_TYPES_REQUIRING_EVIDENCE = {
    "numeric",
    "symbolic",
    "equation_solution",
    "matrix_computation",
    "calculus_computation",
}

IMMUTABLE_IDENTITY_FIELDS = frozenset({"original_problem", "problem_id", "run_id"})

APPEND_ONLY_CHANNELS = frozenset(
    {
        "facts",
        "failed_methods",
        "failed_strategies",
        "failed_strategy_ledger",
        "failure_ledger",
        "runtime_errors",
        "unknown_causes",
        "counterexamples",
        "route_history",
    }
)

MERGE_CHANNELS = frozenset(
    {
        "verified",
        "artifacts",
        "tool_transactions",
        "tool_transaction_index",
        "step_reasoning_rounds",
        "step_tool_call_counts",
        "step_timings",
        "step_verification_failures",
        "step_failure_reason_types",
    }
)

RUNTIME_ERROR_CODES = frozenset(
    {
        "TIMEOUT",
        "REQUEST_TIMEOUT",
        "RATE_LIMIT",
        "RATE_LIMITED",
        "PROTOCOL_PARSE_ERROR",
        "INVALID_ACTION",
        "INVALID_ARGUMENT",
        "INVALID_ARGUMENTS",
        "INVALID_REQUEST",
        "ACTION_NOT_ALLOWED",
        "TOOL_NOT_ALLOWED",
        "TOOL_NOT_ACTIVE",
        "TOOL_NOT_FOUND",
        "UNKNOWN_TOOL",
        "DUPLICATE_CALL",
        "TOOL_DUPLICATE_FAILED_REQUEST",
        "TOOL_EXECUTION_ERROR",
        "TOOL_EXECUTION_FAILED",
        "TOOL_RESULT_MISSING",
        "OUTPUT_SCHEMA_VIOLATION",
        "BUDGET_EXHAUSTED",
        "STALE_GRAPH_VERSION",
        "API_ERROR",
        "TRANSPORT_ERROR",
        "WORKFLOW_ERROR",
        "STALE_RESULT",
        "MATERIALIZATION_ERROR",
        "HARNESS_INVARIANT_VIOLATION",
        "RUNTIME_ERROR",
    }
)

MATH_MUTATION_CHANNELS = frozenset(
    {
        "verified",
        "artifacts",
        "failed_strategies",
        "failed_strategy_ledger",
        "plan_state",
        "active_plan",
    }
)


class StateReducerError(ValueError):
    """Raised when a node update violates solve-state ownership rules."""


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


def module_enabled(
    state_or_solve_state: Mapping[str, Any] | None,
    name: str,
    default: bool = True,
) -> bool:
    value: Any = state_or_solve_state or {}
    if isinstance(value, Mapping) and isinstance(value.get("solve_state"), Mapping):
        value = value.get("solve_state", {})
    switches = value.get("module_switches", {}) if isinstance(value, Mapping) else {}
    if not isinstance(switches, Mapping) or name not in switches:
        return default
    item = switches.get(name)
    if isinstance(item, bool):
        return item
    text = str(item).strip().lower()
    if text in {"1", "true", "yes", "on"}:
        return True
    if text in {"0", "false", "no", "off"}:
        return False
    return default


def initial_solve_state(metadata: Dict[str, Any], session_id: str = "") -> Dict[str, Any]:
    max_reroutes = safe_int(metadata.get("max_reroutes"), 0)
    max_reasoning_rounds = max(1, min(2, safe_int(metadata.get("max_reasoning_rounds"), 2)))
    max_total_reasoning_rounds = safe_int(
        metadata.get("max_total_reasoning_rounds"),
        200,
    )
    max_replans = max(0, min(8, safe_int(metadata.get("max_replans"), 8)))
    return {
        "session_id": session_id or str(metadata.get("session_id") or ""),
        "problem": "",
        "route": {},
        "route_history": [],
        "active_capabilities": [],
        "loaded_skills": [],
        "module_switches": dict(metadata.get("module_switches", {}) or {}),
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
        "working_memory": {},
        "failure_ledger": [],
        "step_verification_failures": {},
        "step_failure_reason_types": {},
        "step_failure_counters": {},
        "unknown_cause": "",
        "unknown_causes": [],
        "context_version": 0,
        "tool_transactions": {},
        "tool_transaction_index": {},
        "tool_transaction_errors": [],
        "verified": {},
        "artifacts": {},
        "best_available_candidates": [],
        "current_strategy": "",
        "active_hypothesis": "",
        "failed_strategies": [],
        "failed_strategy_ledger": [],
        "counterexamples": [],
        "step_tool_call_counts": {},
        "step_timings": {},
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
        "problem_extracted": (
            "subject",
            "subfield_candidates",
            "target",
            "answer_type",
            "parse_ok",
            "repair_attempts",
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
            "skill_topic",
            "derived_skill",
        ),
        "context_assembled": (
            "skill",
            "skill_topic",
            "derived_skill",
            "selected_skills",
            "confidence",
        ),
        "plan_created": (
            "critic_llm_enabled",
            "parse_error",
            "plan_version",
            "planner_attempt_count",
            "step_count",
            "strategy",
            "review_mode",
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


def state_value(state: InternGraphState, key: str, default: Any = None) -> Any:
    if isinstance(state, dict) and key in state:
        value = state.get(key)
        if value not in (None, "", [], {}):
            return value
    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    if not isinstance(solve_state, dict):
        solve_state = {}
    value = solve_state.get(key, default)
    return default if value in (None, "", [], {}) else value


def merge_solve_state(solve_state: Dict[str, Any] | None, **updates: Any) -> Dict[str, Any]:
    merged = reduce_solve_state(solve_state, updates)
    mapping_fields = {
        "verified",
        "artifacts",
        "tool_transactions",
        "tool_transaction_index",
        "step_timings",
    }
    for key in mapping_fields:
        merged.setdefault(key, {})
    merged.setdefault("route_history", [])
    merged.setdefault("problem", "")
    merged.setdefault("remaining_budget", {})
    merged.setdefault("_tool_seq", 0)
    return merged


def reduce_solve_state(
    current: Mapping[str, Any] | None,
    updates: Mapping[str, Any] | None,
) -> dict[str, Any]:
    result = _canonicalize_solve_state(current)
    patch = dict(updates or {})
    _validate_runtime_isolation(patch)
    for key, raw_value in patch.items():
        if raw_value is None:
            continue
        if key in IMMUTABLE_IDENTITY_FIELDS and result.get(key) not in (None, "", raw_value):
            raise StateReducerError(f"immutable state field cannot be overwritten: {key}")
        if key == "graph_version":
            requested = safe_int(raw_value, safe_int(result.get("graph_version"), 1))
            if requested < safe_int(result.get("graph_version"), 1):
                raise StateReducerError("graph_version must increase monotonically.")
            result[key] = requested
        elif key in APPEND_ONLY_CHANNELS:
            result[key] = _append_unique(result.get(key), raw_value)
        elif key in MERGE_CHANNELS:
            result[key] = _merge_mapping(result.get(key), raw_value, key)
        else:
            result[key] = deepcopy(raw_value)
    return _canonicalize_solve_state(result)


def _canonicalize_solve_state(state: Mapping[str, Any] | None) -> dict[str, Any]:
    value = deepcopy(dict(state or {}))
    metadata = value.get("metadata", {})
    metadata = metadata if isinstance(metadata, Mapping) else {}
    identity = {
        "problem_id": str(
            value.get("problem_id")
            or metadata.get("problem_id")
            or metadata.get("idx")
            or "problem_unknown"
        ),
        "run_id": str(
            value.get("run_id")
            or metadata.get("run_id")
            or metadata.get("session_id")
            or value.get("session_id")
            or "run_unknown"
        ),
        "session_id": str(value.get("session_id") or metadata.get("session_id") or ""),
    }
    value["problem_id"] = identity["problem_id"]
    value["run_id"] = identity["run_id"]
    value.setdefault("original_problem", str(value.get("problem") or ""))
    value["identity"] = identity
    value["graph_version"] = max(1, safe_int(value.get("graph_version"), 1))
    return value


def _validate_runtime_isolation(patch: Mapping[str, Any]) -> None:
    error = patch.get("runtime_error") or patch.get("runtime_failure")
    if not isinstance(error, Mapping):
        return
    code = str(error.get("error_code") or error.get("code") or "").upper()
    if code not in RUNTIME_ERROR_CODES:
        return
    illegal = sorted(MATH_MUTATION_CHANNELS.intersection(patch))
    if illegal:
        raise StateReducerError(
            f"runtime errors cannot mutate math state channels: {', '.join(illegal)}"
        )


def _append_unique(current: Any, value: Any) -> list[Any]:
    existing = list(current) if isinstance(current, list) else []
    incoming = value if isinstance(value, list) else [value]
    for item in incoming:
        marker = _marker(item)
        if not any(_marker(previous) == marker for previous in existing):
            existing.append(deepcopy(item))
    return existing


def _merge_mapping(current: Any, value: Any, key: str) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise StateReducerError(f"state channel {key} must be updated with a mapping.")
    result = deepcopy(dict(current or {})) if isinstance(current, Mapping) else {}
    result.update(deepcopy(dict(value)))
    return result


def _marker(value: Any) -> str:
    try:
        return json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        )
    except (TypeError, ValueError):
        return repr(value)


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
    updated["unknown_causes"] = causes
    updated["unknown_cause"] = normalized
    return updated


def normalize_conclusion_type(value: Any) -> str:
    return _normalize_conclusion_type(value) or "logical"


def _normalize_conclusion_type(value: Any) -> str:
    text = str(value or "").strip().lower()
    aliases = {
        "number": "numeric",
        "numbers": "numeric",
        "numeric_sequence": "numeric",
        "symbolic_expression": "symbolic",
        "expression": "symbolic",
        "equation": "equation_solution",
        "equation_system": "equation_solution",
        "matrix": "matrix_computation",
        "linear_algebra": "matrix_computation",
        "calculus": "calculus_computation",
        "proof": "logical",
        "reasoning": "logical",
    }
    text = aliases.get(text, text)
    if text in CONCLUSION_TYPES_REQUIRING_EVIDENCE or text == "logical":
        return text
    return ""


def route_from_graph_state(state: InternGraphState) -> RouteDecision:
    data = state_value(state, "route", {}) or {}
    if not isinstance(data, dict):
        data = {}
    return RouteDecision(
        subject=str(data.get("subject", "general")),
        subfield=str(data.get("subfield", "general")),
        methods=string_list(data.get("methods")),
        tools=string_list(data.get("tools")),
        task_type=str(data.get("task_type", "compute")),
        skill_topic=str(data.get("skill_topic", "")),
        derived_skill=str(data.get("derived_skill", "")),
    )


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
        target=str(data.get("target", "unknown")),
        answer_type=str(data.get("answer_type", "表达式")),
    )


def skill_context_from_graph_state(state: InternGraphState) -> SkillContext:
    data = state_value(state, "skill_context", {}) or {}
    if not isinstance(data, dict):
        data = {}
    return SkillContext(
        reference_text=str(data.get("reference_text", "")),
        selected_skills=string_list(data.get("selected_skills")),
    )


__all__ = [
    "InternGraphState",
    "NodeResult",
    "ParsedProblem",
    "RouteDecision",
    "StateReducerError",
    "SkillContext",
    "append_route_history",
    "initial_solve_state",
    "merge_solve_state",
    "module_enabled",
    "plan_bank_updates",
    "emit_runtime_event",
    "set_runtime_event_sink",
    "reset_runtime_event_sink",
    "normalize_conclusion_type",
    "normalize_node_result",
    "parsed_problem_from_graph_state",
    "refresh_remaining_budget",
    "record_unknown_cause",
    "route_from_graph_state",
    "render_trace",
    "skill_context_from_graph_state",
    "safe_int",
    "state_value",
    "string_list",
]

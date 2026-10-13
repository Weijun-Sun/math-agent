"""LangGraph 状态、事件和推理预算。"""

from __future__ import annotations

from contextvars import ContextVar, Token
from copy import deepcopy
import operator
import time
from typing import Annotated, Any, Dict, Mapping, TypedDict

class InternGraphState(TypedDict, total=False):
    """Thinking 工作流在 LangGraph 节点间传递的状态。"""

    problem: str
    metadata: Dict[str, Any]
    session_id: str
    solve_state: Dict[str, Any]
    event_log: Annotated[list[Dict[str, Any]], operator.add]
    final_response: str
    structured_result: Dict[str, Any]


NodeResult = Dict[str, Any]

_RUNTIME_EVENT_SINK: ContextVar[Any] = ContextVar(
    "math_agent_runtime_event_sink",
    default=None,
)

DEFAULT_REASONING_DEADLINE_SECONDS = 16 * 60.0

_STAGE_LABELS = {
    "input": "题目输入",
    "reason": "推理者",
    "compute": "代码工具",
    "history_compression": "历史压缩器",
    "macro_control": "宏观控制器",
    "length_review": "截断轮并发检查",
    "format_answer": "答案整理者",
    "coverage_check": "覆盖检查器",
    "finalize": "答案输出",
    "runner": "本地运行",
}


def set_runtime_event_sink(sink: Any) -> Token[Any]:
    """为当前题目安装实时事件接收函数。"""

    return _RUNTIME_EVENT_SINK.set(sink)


def reset_runtime_event_sink(token: Token[Any]) -> None:
    """恢复调用前的实时事件接收函数。"""

    _RUNTIME_EVENT_SINK.reset(token)


def emit_runtime_event(event_type: str, content: Dict[str, Any] | None = None) -> None:
    """发送实时事件，事件输出失败不得中断解题。"""

    sink = _RUNTIME_EVENT_SINK.get()
    if not callable(sink):
        return
    try:
        sink(str(event_type or "runtime_event"), **dict(content or {}))
    except Exception:
        return


def safe_int(value: Any, default: int = 0) -> int:
    """将配置值转换为整数。"""

    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def string_list(value: Any) -> list[str]:
    """返回去除空项后的字符串列表。"""

    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()]


def module_enabled(state_or_solve_state: Mapping[str, Any] | None, name: str, default: bool = True) -> bool:
    """读取 thinking 核心模块的固定开关。"""

    value: Any = state_or_solve_state or {}
    if isinstance(value, Mapping) and isinstance(value.get("solve_state"), Mapping):
        value = value.get("solve_state", {})
    switches = value.get("module_switches", {}) if isinstance(value, Mapping) else {}
    if not isinstance(switches, Mapping) or name not in switches:
        return default
    item = switches.get(name)
    if isinstance(item, bool):
        return item
    return str(item).strip().lower() in {"1", "true", "yes", "on"}


def initial_solve_state(metadata: Dict[str, Any], session_id: str = "") -> Dict[str, Any]:
    """创建一道题的运行态；数学内容只保存在 reasoning_messages。"""

    return {
        "session_id": session_id,
        "problem": "",
        "module_switches": dict(metadata.get("module_switches", {}) or {}),
        "current_phase": "initialized",
        "solving_stage": "route_discovery",
        "reasoning_messages": [],
        # Full native Reasoner -> Tool observations.  This is cumulative
        # evidence, separate from the message sequence used for the next call.
        "tool_trace": [],
        # A Reasoner turn may publish a tool call, but the call is executed
        # only by the external compute graph node.
        "pending_tool_calls": [],
        "reasoner_tool_route_recovery_pending": False,
        "reasoner_tool_route_recovery_attempts": 0,
        "problem_modeling": "",
        # Request-scoped mathematical hint telemetry. The hint text itself is
        # never stored in reasoning_messages; only routing evidence is kept.
        "math_heuristic_state": {"turns": [], "routes": [], "injected_names": []},
        "math_heuristic_last_route": {},
        "math_heuristic_last_injected": False,
        "used_reasoning_rounds": 0,
        "reasoning_context_tokens": 0,
        "history_compression_count": 0,
        "history_compression_failures": 0,
        "history_compression_last_input_tokens": 0,
        "history_compression_last_output_tokens": 0,
        "history_compression_last_reason": "",
        "history_compression_retry_after_round": 0,
        "finish_reason": "",
        "last_clean_prefix": "",
        "last_original_chars": 0,
        "last_generation_status": "not_started",
        "last_generation_degenerated": False,
        "last_usable_as_history": False,
        # Cross-round repetition is a workflow signal, not a reason to reset
        # the conversation. The next turn can use it to request one new
        # action, then the loop is bounded if no evidence appears.
        "last_reasoning_evidence_signature": "",
        "reasoning_repeat_count": 0,
        "reasoning_stagnation_count": 0,
        "stagnation_recovery_requested": False,
        "stagnation_recovery_exhausted": False,
        "reasoner_max_rounds_exhausted": False,
        "reasoning_elapsed_seconds": 0.0,
        "reasoning_started_at": 0.0,
        # Provider failures and empty stops are handled across external rounds.
        # Two request failures or three consecutive empty stops enter the
        # best-effort answer path.
        "reasoner_request_failure_streak": 0,
        "reasoner_request_failure_exhausted": False,
        "reasoner_last_response_empty": False,
        "reasoner_empty_response_finish_reason": "",
        "reasoner_empty_response_wait_count": 0,
        "reasoning_deadline_seconds": DEFAULT_REASONING_DEADLINE_SECONDS,
        "reasoning_deadline_at": 0.0,
        "deadline_reached": False,
        "deadline_reached_at": 0.0,
        "deadline_forced": False,
        "answer_mode": "",
        "answer_confidence": "",
        "best_effort_reason": "",
        "force_answer_output": False,
        "stale_after_deadline": False,
        "action_started_at": 0.0,
        "action_finished_at": 0.0,
        "request_completed": False,
        "request_started_before_deadline": False,
        "request_completed_after_deadline": False,
        "provider_request_pending": False,
        "atomic_task_started": False,
        "atomic_task_started_before_deadline": False,
        "atomic_task_completed": False,
        "atomic_task_completed_after_deadline": False,
        "completed_request_after_deadline": False,
        "latest_coverage_check": {},
        "coverage_status": "",
        "coverage_check_count": 0,
        "coverage_insufficient_streak": 0,
        "coverage_answer_signature": "",
        "coverage_missing_signature": "",
        # A coverage result is tied to the mathematical evidence that was
        # checked. These fields prevent duplicate provider requests when the
        # conversation has not produced new evidence.
        "coverage_input_signature": "",
        "coverage_duplicate_skips": 0,
        "coverage_reused_count": 0,
        "coverage_last_checked_round": 0,
        "coverage_repeated_gap_count": 0,
        "coverage_retry_exhausted": False,
        "coverage_resolution": "",
        "coverage_unavailable_streak": 0,
        "compute_attempt_count": 0,
        "compute_failure_count": 0,
        "compute_validated_count": 0,
        "compute_call_requested_count": 0,
        "compute_call_success_count": 0,
        "compute_call_error_count": 0,
        "compute_call_reused_count": 0,
        "compute_call_duplicate_count": 0,
        "compute_call_protocol_error_count": 0,
        "compute_request_repair_attempts": 0,
        "compute_request_repair_exhausted": False,
        "compute_call_stability": None,
        "compute_last_status": "",
        "compute_last_error": "",
        "compute_unresolved_obligations": [],
        "macro_state": {},
        "macro_checkpoint_count": 0,
        "macro_controller_failures": 0,
        "macro_last_input_signature": "",
        "finalization_blockers": [],
        "answer_entry_reason": "",
        "next_decision": "reason",
        "remaining_budget": {"mode": "time"},
        "final_submission_ready": False,
    }


def normalize_node_result(result: Dict[str, Any] | None, state: InternGraphState | Dict[str, Any], *, node: str) -> Dict[str, Any]:
    """把节点返回的 trace 转换为 LangGraph 的追加事件。"""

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
        runtime_emitted = bool(event.pop("runtime_emitted", False))
        event.setdefault("event_id", f"event_{previous_count + offset:05d}")
        event.setdefault("node", node)
        event.setdefault("stage", node)
        events.append(event)
        if not runtime_emitted:
            emit_runtime_event(
                str(event.get("event_type") or "node_event"),
                {
                    "node": event.get("node", node),
                    "stage": event.get("stage", node),
                    "content": event.get("content", {}),
                },
            )
    normalized["event_log"] = events
    return normalized


def render_trace(event_log: Any) -> list[Dict[str, Any]]:
    """把内部事件转换为官方返回使用的 JSON 安全 trace。"""

    if not isinstance(event_log, list):
        return []
    trace: list[Dict[str, Any]] = []
    for item in event_log:
        if not isinstance(item, dict):
            continue
        stage = str(item.get("stage") or item.get("node") or "workflow")
        event_type = str(item.get("event_type") or "event")
        content = _json_safe(item.get("content", {}))
        if isinstance(content, dict) and event_type in {
            "initial_reason_finished", "reason_finished"
        }:
            output = str(content.pop("output", "") or "")
            if output:
                content["assistant_message_ref"] = (
                    f"reasoning_round_{int(content.get('round', 0) or 0):04d}"
                )
                content["output_chars"] = len(output)
        if isinstance(content, dict) and event_type == "initial_modeling_extracted":
            modeling = str(content.pop("content", "") or "")
            if modeling:
                content["problem_modeling_ref"] = "problem_modeling"
        trace.append(
            {
                "step": _STAGE_LABELS.get(stage, stage),
                "event_type": event_type,
                "content": content,
            }
        )
    return trace


def state_value(state: InternGraphState, key: str, default: Any = None) -> Any:
    """优先读取图状态，其次读取内部求解状态。"""

    if isinstance(state, dict) and key in state:
        value = state.get(key)
        if value not in (None, "", [], {}):
            return value
    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    if not isinstance(solve_state, dict):
        return default
    value = solve_state.get(key, default)
    return default if value in (None, "", [], {}) else value


def merge_solve_state(solve_state: Dict[str, Any] | None, **updates: Any) -> Dict[str, Any]:
    """复制并更新求解状态，避免节点原地覆盖图状态。"""

    merged = deepcopy(dict(solve_state or {}))
    for key, value in updates.items():
        if value is not None:
            merged[key] = deepcopy(value)
    merged.setdefault("remaining_budget", {})
    return merged


def refresh_remaining_budget(solve_state: Dict[str, Any]) -> Dict[str, Any]:
    """刷新剩余推理轮数。"""

    refreshed = dict(solve_state or {})
    refreshed["remaining_budget"] = {"mode": "time"}
    return refreshed


def answer_finalization_deadline_seconds(solve_state: Mapping[str, Any]) -> float:
    """读取当前题目的答案整理强制截止时间。"""

    value = solve_state.get("answer_finalization_deadline_seconds")
    if value in (None, "", 0, 0.0):
        value = solve_state.get("reasoning_deadline_seconds")
    try:
        return float(value)
    except (TypeError, ValueError):
        return DEFAULT_REASONING_DEADLINE_SECONDS


def answer_finalization_deadline_reached(
    solve_state: Mapping[str, Any],
    *,
    finished_at: float | None = None,
) -> bool:
    """判断当前题目是否已到达答案整理强制截止时间。"""

    deadline_at = reasoning_deadline_at(solve_state)
    if not deadline_at:
        return False
    # A missing explicit timestamp means "check now". Never reuse the
    # previous action's finish time for a new action-start guard.
    check_at = (
        finished_at
        if isinstance(finished_at, (int, float))
        else time.monotonic()
    )
    return float(check_at) >= float(deadline_at)


def reasoning_deadline_at(solve_state: Mapping[str, Any]) -> float:
    explicit_deadline = solve_state.get("reasoning_deadline_at")
    if isinstance(explicit_deadline, (int, float)) and float(explicit_deadline) > 0:
        return float(explicit_deadline)
    started_at = solve_state.get("reasoning_started_at")
    if not isinstance(started_at, (int, float)) or float(started_at) <= 0:
        return 0.0
    return float(started_at) + answer_finalization_deadline_seconds(solve_state)


def mark_action_window(
    solve_state: Dict[str, Any] | None,
    *,
    started_at: float | None = None,
    finished_at: float | None = None,
) -> Dict[str, Any]:
    updated = merge_solve_state(solve_state)
    if isinstance(started_at, (int, float)):
        updated["action_started_at"] = float(started_at)
    if isinstance(finished_at, (int, float)):
        updated["action_finished_at"] = float(finished_at)
    return updated


def mark_deadline_reached(
    solve_state: Dict[str, Any] | None,
    *,
    finished_at: float | None = None,
) -> Dict[str, Any]:
    updated = merge_solve_state(
        solve_state,
        deadline_reached=True,
        deadline_forced=True,
        answer_mode="deadline_best_effort",
        force_answer_output=True,
        stale_after_deadline=True,
        next_decision="deadline_format_answer",
        current_phase="deadline_reached",
    )
    updated["deadline_reached_at"] = float(
        finished_at
        if isinstance(finished_at, (int, float))
        else time.monotonic()
    )
    return updated


def _json_safe(value: Any) -> Any:
    """递归转换为 JSON 可序列化的基础类型。"""

    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Mapping):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_json_safe(item) for item in value]
    return str(value)


__all__ = [
    "answer_finalization_deadline_reached",
    "answer_finalization_deadline_seconds",
    "DEFAULT_REASONING_DEADLINE_SECONDS",
    "InternGraphState",
    "NodeResult",
    "emit_runtime_event",
    "initial_solve_state",
    "merge_solve_state",
    "mark_action_window",
    "mark_deadline_reached",
    "module_enabled",
    "normalize_node_result",
    "refresh_remaining_budget",
    "reasoning_deadline_at",
    "render_trace",
    "reset_runtime_event_sink",
    "safe_int",
    "set_runtime_event_sink",
    "state_value",
    "string_list",
]

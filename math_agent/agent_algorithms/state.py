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

_STAGE_LABELS = {
    "input": "题目输入",
    "reason": "循环推理",
    "summarize": "引理总结",
    "verify_reasoning": "引理验证",
    "coverage_check": "覆盖检查",
    "check_coverage": "覆盖检查",
    "format_answer": "答案整理",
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


def module_enabled(
    state_or_solve_state: Mapping[str, Any] | None,
    name: str,
    default: bool = True,
) -> bool:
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
    """创建一道题独立使用的 thinking 状态。"""

    max_rounds = max(1, min(10, safe_int(metadata.get("max_reasoning_rounds"), 10)))
    return {
        "session_id": session_id,
        "problem": "",
        "module_switches": dict(metadata.get("module_switches", {}) or {}),
        "current_phase": "initialized",
        "reasoning_artifacts": {},
        "verified_reasoning_artifacts": {},
        "pending_reasoning_artifact_ids": [],
        "pending_lemma_candidates": {},
        "verified_lemmas": [],
        "lemma_verification_records": {},
        "counterexamples": [],
        "thought_history": [],
        "lemma_summary_requested": False,
        "lemma_next_decision": "",
        "reasoning_verification_status": "pending",
        "coverage_status": "pending",
        "coverage_source": "",
        "coverage_error": "",
        "next_decision": "reason",
        "used_reasoning_rounds": 0,
        "max_reasoning_rounds": max_rounds,
        "remaining_budget": {"reasoning_rounds": max_rounds},
        "compiled_candidates": [],
        "final_submission_ready": False,
        "unknown_cause": "",
        "unknown_causes": [],
    }


def normalize_node_result(
    result: Dict[str, Any] | None,
    state: InternGraphState | Dict[str, Any],
    *,
    node: str,
) -> Dict[str, Any]:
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
        event.setdefault("event_id", f"event_{previous_count + offset:05d}")
        event.setdefault("node", node)
        event.setdefault("stage", node)
        events.append(event)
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
        trace.append(
            {
                "step": _STAGE_LABELS.get(stage, stage),
                "event_type": str(item.get("event_type") or "event"),
                "content": _json_safe(item.get("content", {})),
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


def merge_solve_state(
    solve_state: Dict[str, Any] | None,
    **updates: Any,
) -> Dict[str, Any]:
    """复制并更新求解状态，避免节点原地覆盖图状态。"""

    merged = deepcopy(dict(solve_state or {}))
    for key, value in updates.items():
        if value is not None:
            merged[key] = deepcopy(value)
    merged.setdefault("reasoning_artifacts", {})
    merged.setdefault("verified_reasoning_artifacts", {})
    merged.setdefault("remaining_budget", {})
    return merged


def refresh_remaining_budget(solve_state: Dict[str, Any]) -> Dict[str, Any]:
    """刷新剩余推理轮数。"""

    refreshed = dict(solve_state or {})
    maximum = safe_int(refreshed.get("max_reasoning_rounds"), 10)
    used = safe_int(refreshed.get("used_reasoning_rounds"), 0)
    refreshed["remaining_budget"] = {
        "reasoning_rounds": max(0, maximum - used),
    }
    return refreshed


def soft_deadline_reached(solve_state: Mapping[str, Any] | None) -> bool:
    """判断当前题目是否已经到达主动收尾时间。"""

    if not isinstance(solve_state, Mapping):
        return False
    deadline = solve_state.get("soft_deadline_at")
    if not isinstance(deadline, (int, float)):
        return False
    return time.monotonic() >= float(deadline)


def record_unknown_cause(
    solve_state: Dict[str, Any] | None,
    cause: str,
    *,
    detail: str = "",
) -> Dict[str, Any]:
    """记录无法形成答案的原因。"""

    updated = merge_solve_state(solve_state)
    normalized = str(cause or "state_incomplete").strip() or "state_incomplete"
    causes = list(updated.get("unknown_causes", []) or [])
    causes.append({"cause": normalized, "detail": str(detail or "").strip()})
    updated["unknown_cause"] = normalized
    updated["unknown_causes"] = causes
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
    "InternGraphState",
    "NodeResult",
    "emit_runtime_event",
    "initial_solve_state",
    "merge_solve_state",
    "module_enabled",
    "normalize_node_result",
    "record_unknown_cause",
    "refresh_remaining_budget",
    "render_trace",
    "reset_runtime_event_sink",
    "safe_int",
    "set_runtime_event_sink",
    "soft_deadline_reached",
    "state_value",
    "string_list",
]

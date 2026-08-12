"""由执行框架管理的运行时上下文、节点边界与转移决策。"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping

from .checkpoint import LocalCheckpointStore, SolveStateSnapshot
from .context import ContextBuilder, ContextView
from .memory import LocalMemoryStore
from .reducers import StateReducerError, reduce_solve_state


@dataclass
class RuntimeContext:
    run_id: str
    problem_id: str
    checkpointer: LocalCheckpointStore
    store: LocalMemoryStore
    context_builder: ContextBuilder = field(default_factory=ContextBuilder)
    request_count: int = 0
    retry_count: int = 0
    timeout_count: int = 0
    cancelled: bool = False
    request_budget: int = 0
    token_budget: int = 0
    tool_budget: int = -1
    timeout_seconds: float = 0.0
    capability_pool: list[str] = field(default_factory=list)
    allowed_tools: list[str] = field(default_factory=list)
    execution_mode: str = "competition"
    debug: bool = False

    def view(self, name: str, state: Mapping[str, Any], *, max_chars: int = 32_000) -> ContextView:
        return self.context_builder.build(name, state, max_chars=max_chars)


@dataclass(frozen=True)
class TransitionDecision:
    next_node: str
    reason: str = ""
    state_update: dict[str, Any] = field(default_factory=dict)
    terminal: bool = False


class StaleStateError(RuntimeError):
    """节点结果基于较旧的已提交图版本生成。"""


class LocalWorkflowRuntime:
    """封装现有 LangGraph 节点的检查点与恢复接口。"""

    def __init__(
        self,
        *,
        checkpointer: LocalCheckpointStore | None = None,
        context_builder: ContextBuilder | None = None,
        store: LocalMemoryStore | None = None,
    ) -> None:
        self.checkpointer = checkpointer or LocalCheckpointStore()
        self.context_builder = context_builder or ContextBuilder()
        self.store = store or LocalMemoryStore()

    def context(self, state: Mapping[str, Any]) -> RuntimeContext:
        solve_state = state.get("solve_state") if isinstance(state.get("solve_state"), Mapping) else state
        solve_state = solve_state if isinstance(solve_state, Mapping) else {}
        metadata = state.get("metadata", {})
        metadata = metadata if isinstance(metadata, Mapping) else {}
        return RuntimeContext(
            run_id=str(solve_state.get("run_id") or metadata.get("run_id") or solve_state.get("session_id") or "run_unknown"),
            problem_id=str(solve_state.get("problem_id") or metadata.get("problem_id") or metadata.get("idx") or "problem_unknown"),
            checkpointer=self.checkpointer,
            store=self.store,
            context_builder=self.context_builder,
            request_budget=_safe_int(solve_state.get("max_total_reasoning_rounds"), 0),
            token_budget=_safe_int(solve_state.get("max_tokens"), 0),
            tool_budget=_safe_int(solve_state.get("max_step_tool_calls"), -1),
            timeout_seconds=_safe_float(
                metadata.get("timeout_seconds")
                or solve_state.get("timeout_seconds")
                or 0.0
            ),
            capability_pool=_string_list(solve_state.get("active_capabilities")),
            allowed_tools=_string_list(solve_state.get("active_tools")),
            execution_mode=str(metadata.get("execution_mode") or "competition"),
            debug=bool(metadata.get("debug", False)),
        )

    def before_node(self, state: Mapping[str, Any], node: str) -> SolveStateSnapshot:
        """在节点运行前立即持久化最后一次提交的状态。"""
        context = self.context(state)
        snapshot = self.checkpointer.save_state(
            state,
            run_id=context.run_id,
            problem_id=context.problem_id,
            current_node=str(node),
            current_step_id=str(_solve_state(state).get("current_step_id") or ""),
            source="node_boundary",
        )
        _emit_runtime_event(
            "checkpoint_saved",
            {
                "phase": "before_node",
                "node": str(node),
                "run_id": context.run_id,
                "problem_id": context.problem_id,
                "graph_version": snapshot.graph_version,
                "checkpoint_id": snapshot.checkpoint_id,
                "source": snapshot.source,
            },
        )
        return snapshot

    def after_node(
        self,
        state: Mapping[str, Any],
        node: str,
        update: Mapping[str, Any],
    ) -> SolveStateSnapshot:
        """在 LangGraph 提交前持久化可重放的待处理写入。"""
        context = self.context(state)
        snapshot = self.checkpointer.save_pending_write(
            state,
            node=str(node),
            update=update,
            run_id=context.run_id,
            problem_id=context.problem_id,
        )
        _emit_runtime_event(
            "pending_write",
            {
                "node": str(node),
                "run_id": context.run_id,
                "problem_id": context.problem_id,
                "graph_version": snapshot.graph_version,
                "checkpoint_id": snapshot.checkpoint_id,
                "pending_write_count": len(snapshot.pending_writes),
            },
        )
        return snapshot

    def commit_node_result(
        self,
        state: Mapping[str, Any],
        node: str,
        result: Mapping[str, Any],
    ) -> dict[str, Any]:
        """在本地提交边界应用一个节点结果。

        LangGraph 负责进程内通道合并，竞赛运行时则保留明确的快照与恢复边界。
        归约器在此应用节点的 ``solve_state``，并且只推进一次本地图版本。
        """

        current = _solve_state(state)
        proposed = result.get("solve_state") if isinstance(result, Mapping) else None
        proposed = dict(proposed) if isinstance(proposed, Mapping) else {}
        base_version = proposed.pop("base_graph_version", None)
        if base_version is not None and int(base_version) != int(current.get("graph_version", 1) or 1):
            raise StaleStateError(
                f"node {node} result is based on graph version {base_version}, "
                f"current version is {current.get('graph_version', 1)}"
            )

        next_version = max(
            int(current.get("graph_version", 1) or 1),
            int(proposed.get("graph_version", 1) or 1),
        ) + 1
        proposed["graph_version"] = next_version
        committed_solve_state = reduce_solve_state(
            current,
            proposed,
            problem_id=str(current.get("problem_id") or ""),
            run_id=str(current.get("run_id") or ""),
        )

        committed = deepcopy(dict(result))
        committed["solve_state"] = committed_solve_state
        event_log = list(committed.get("event_log", []) or [])
        context = self.context(state)
        event_log.append(
            {
                "event_id": f"event_commit_{next_version:06d}",
                "event_type": "state_committed",
                "node": str(node),
                "step": str(committed_solve_state.get("current_step_id") or ""),
                "run_id": context.run_id,
                "problem_id": context.problem_id,
                "graph_version_before": int(current.get("graph_version", 1) or 1),
                "graph_version_after": next_version,
                "content": {"node": str(node)},
            }
        )
        committed["event_log"] = event_log
        _emit_runtime_event(
            "state_committed",
            {
                "node": str(node),
                "step": str(committed_solve_state.get("current_step_id") or ""),
                "run_id": context.run_id,
                "problem_id": context.problem_id,
                "graph_version_before": int(current.get("graph_version", 1) or 1),
                "graph_version_after": next_version,
            },
        )
        return committed

    def save_final(self, state: Mapping[str, Any], *, node: str = "finalize") -> SolveStateSnapshot:
        context = self.context(state)
        snapshot = self.checkpointer.save_state(
            state,
            run_id=context.run_id,
            problem_id=context.problem_id,
            current_node=str(node),
            source="final_commit",
        )
        _emit_runtime_event(
            "checkpoint_saved",
            {
                "phase": "final_commit",
                "node": str(node),
                "run_id": context.run_id,
                "problem_id": context.problem_id,
                "graph_version": snapshot.graph_version,
                "checkpoint_id": snapshot.checkpoint_id,
                "source": snapshot.source,
            },
        )
        return snapshot

    def latest(self, run_id: str) -> SolveStateSnapshot | None:
        return self.checkpointer.load_latest(run_id)

    def restore_latest(self, run_id: str) -> dict[str, Any] | None:
        snapshot = self.latest(run_id)
        if snapshot is None:
            return None
        if snapshot.pending_writes:
            return replay_pending_writes(snapshot)
        return deepcopy(snapshot.state)

    @staticmethod
    def runtime_error_update(error: Mapping[str, Any]) -> dict[str, Any]:
        """为非数学故障返回可安全归约的更新。"""
        value = dict(error or {})
        code = str(value.get("error_code") or value.get("code") or "RUNTIME_ERROR").upper()
        record = {
            "error_code": code,
            "message": str(value.get("message") or "运行时错误。"),
            "affects_math_state": False,
            "replan_allowed": False,
        }
        return {"runtime_error": record, "runtime_errors": [record]}

    @staticmethod
    def reduce_runtime_error(state: Mapping[str, Any], error: Mapping[str, Any]) -> dict[str, Any]:
        current = _solve_state(state)
        update = LocalWorkflowRuntime.runtime_error_update(error)
        reduced = reduce_solve_state(current, update)
        result = deepcopy(dict(state))
        result["solve_state"] = reduced
        return result


def replay_pending_writes(snapshot: SolveStateSnapshot) -> dict[str, Any]:
    """重放序列化的节点更新，无需重新运行节点或工具。"""
    state = deepcopy(snapshot.state)
    solve_state = _solve_state(state)
    for pending in snapshot.pending_writes:
        if not isinstance(pending, Mapping):
            continue
        update = pending.get("update", {})
        if not isinstance(update, Mapping):
            continue
        nested = update.get("solve_state")
        if isinstance(nested, Mapping):
            solve_state = reduce_solve_state(solve_state, nested)
        for key, value in update.items():
            if key == "solve_state":
                continue
            if key == "event_log":
                existing = state.get("event_log", [])
                state["event_log"] = [*(existing if isinstance(existing, list) else []), *list(value or [])]
            else:
                state[key] = deepcopy(value)
    state["solve_state"] = solve_state
    return state


def _solve_state(state: Mapping[str, Any]) -> dict[str, Any]:
    value = state.get("solve_state") if isinstance(state.get("solve_state"), Mapping) else state
    return deepcopy(dict(value)) if isinstance(value, Mapping) else {}


def _safe_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _safe_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, (list, tuple)):
        return []
    return [str(item).strip() for item in value if str(item).strip()]


def _emit_runtime_event(event_type: str, content: Mapping[str, Any]) -> None:
    """将运行时边界事件转发到单次求解的接收端，同时避免导入耦合。"""

    try:
        from ..state import emit_runtime_event

        emit_runtime_event(event_type, dict(content))
    except Exception:
        # 可观测性逻辑绝不能导致求解失败，包括导入恢复期间或运行时脱离求解器使用时。
        return


__all__ = [
    "LocalWorkflowRuntime",
    "RuntimeContext",
    "StaleStateError",
    "TransitionDecision",
    "replay_pending_writes",
]

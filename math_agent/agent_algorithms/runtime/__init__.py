"""受 LangGraph 启发的 Intern 本地运行时契约。

本包刻意保持与模型供应商无关，也不会向官方接口暴露内部状态对象。
它通过显式的本地状态、归约器、检查点和上下文语义补充现有流程拓扑。
"""

from .checkpoint import LocalCheckpointStore, SolveCheckpoint, SolveStateSnapshot
from .context import ContextBuilder, ContextView
from .memory import LocalMemoryStore, MemoryRecord
from .reducers import StateReducerError, reduce_solve_state
from .workflow import LocalWorkflowRuntime, RuntimeContext, StaleStateError, TransitionDecision

__all__ = [
    "ContextBuilder",
    "ContextView",
    "LocalCheckpointStore",
    "LocalMemoryStore",
    "MemoryRecord",
    "LocalWorkflowRuntime",
    "RuntimeContext",
    "StaleStateError",
    "SolveCheckpoint",
    "SolveStateSnapshot",
    "StateReducerError",
    "TransitionDecision",
    "reduce_solve_state",
]

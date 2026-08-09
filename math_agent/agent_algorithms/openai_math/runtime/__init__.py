"""LangGraph-inspired local runtime contracts for OpenAI-Math.

The package is intentionally provider-independent and does not expose any of
its state objects to the Intern API. It complements the installed LangGraph
topology with explicit local state, reducer, checkpoint and context semantics.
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

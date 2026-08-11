# OpenAI-Math 算法调度器：创建运行环境和 Workflow，为每道题初始化状态并启动求解流程。
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Mapping

from llm_client import InternChatClient

from math_agent.agent_algorithms.openai_math.bootstrap import build_environment
from math_agent.agent_algorithms.openai_math.config import AgentConfig
from math_agent.agent_algorithms.openai_math.workflows import build_workflow
from math_agent.mathmcp import protocol as mathmcp_protocol
from math_agent.schemas import StructuredResult
from math_agent.agent_algorithms.openai_math.state import (
    OpenAIMathGraphState,
    initial_solve_state,
    math_state_from_graph_state,
    render_trace,
    state_summary,
)
from math_agent.agent_algorithms.openai_math.runtime import (
    LocalCheckpointStore,
    LocalMemoryStore,
    LocalWorkflowRuntime,
)
from math_agent.agent_algorithms.openai_math.runtime.state_schema import canonicalize_solve_state


def _adapt_client(client: Any) -> InternChatClient | Any:
    """Validate the competition client's model communication interface."""

    if callable(getattr(client, "chat", None)):
        return client
    raise TypeError("OpenAIMathSolver requires a client with a callable chat() method.")


def _adapt_config(config: Any) -> AgentConfig:
    """Convert entry-layer or foreign algorithm settings to OpenAI-Math config."""

    if config is None:
        return AgentConfig()
    if isinstance(config, AgentConfig):
        return config

    allowed = set(AgentConfig.__dataclass_fields__)
    if isinstance(config, Mapping):
        values = {key: value for key, value in config.items() if key in allowed}
    else:
        values = {
            key: getattr(config, key)
            for key in allowed
            if hasattr(config, key)
        }
    return AgentConfig(**values)


@dataclass
class OpenAIMathSolver:
    """OpenAI-Math algorithm scheduler.

    This file is the single algorithm-level dispatch entry. It owns only
    environment creation, workflow startup, per-problem state initialization,
    and final result normalization. Parsing, routing, reasoning, verification,
    MathMCP state handling, and answer compilation live in state and node modules.
    """

    client: Any
    config: AgentConfig | None = None

    algorithm_name: str = "OpenAI-Math"
    algorithm_version: str = "1.0"

    def __post_init__(self) -> None:
        self.config = _adapt_config(self.config)
        self.client = _adapt_client(self.client)
        self._environment = build_environment(self.client, self.config)
        self._workflow = build_workflow(self._environment)

    def solve(self, problem: str, metadata: Dict[str, Any] | None = None) -> Dict[str, Any]:
        runtime_metadata = dict(metadata or {})
        graph_state = self._initial_graph_state(problem, runtime_metadata)
<<<<<<< HEAD
        run_id = str(graph_state["solve_state"].get("run_id") or "run_unknown")
        checkpoint_dir = str(runtime_metadata.get("checkpoint_dir") or getattr(self.config, "checkpoint_dir", "") or "")
        self._environment.workflow_runtime = LocalWorkflowRuntime(
            checkpointer=LocalCheckpointStore(
                root=checkpoint_dir or None,
                retention=int(getattr(self.config, "checkpoint_retention", 128)),
            ),
            store=LocalMemoryStore(
                str(runtime_metadata.get("memory_dir") or getattr(self.config, "memory_dir", "") or "") or None
            ),
        )
        recovery_attempts = 0
        while True:
            try:
                # The solving policy is intentionally not capped by a fixed
                # reasoning/tool-round budget. A later controller owns the
                # stopping policy; this remains an emergency graph ceiling.
                final_state = self._workflow.invoke(
                    graph_state,
                    config={
                        "recursion_limit": int(
                            getattr(self.config, "graph_recursion_limit", 200)
                        ),
                        "configurable": {"thread_id": run_id},
                    },
                )
                self._environment.workflow_runtime.save_final(final_state)
                break
            except Exception as exc:  # noqa: BLE001 - keep per-item execution resilient.
                snapshot = self._environment.workflow_runtime.latest(run_id)
                restored = self._environment.workflow_runtime.restore_latest(run_id)
                max_recovery = max(
                    0,
                    int(getattr(self.config, "max_checkpoint_recovery_attempts", 1)),
                )
                if (
                    recovery_attempts < max_recovery
                    and snapshot is not None
                    and restored is not None
                    and str(snapshot.current_node or "").strip()
                ):
                    recovery_attempts += 1
                    if snapshot.pending_writes:
                        restored["resume_from_node"] = str(snapshot.current_node)
                        restored["resume_node"] = "__continue__"
                    else:
                        restored["resume_node"] = str(snapshot.current_node)
                    events = list(restored.get("event_log", []) or [])
                    events.append(
                        {
                            "event_id": f"event_checkpoint_restore_{recovery_attempts}",
                            "event_type": "checkpoint_restored",
                            "node": str(snapshot.current_node),
                            "run_id": run_id,
                            "problem_id": snapshot.problem_id,
                            "graph_version_before": snapshot.graph_version,
                            "graph_version_after": snapshot.graph_version,
                            "content": {
                                "attempt": recovery_attempts,
                                "source": snapshot.source,
                                "pending_write_count": len(snapshot.pending_writes),
                                "error": f"{type(exc).__name__}: {exc}",
                            },
                        }
                    )
                    restored["event_log"] = events
                    graph_state = restored
                    continue

                restored = restored or graph_state
                restored = self._environment.workflow_runtime.reduce_runtime_error(
                    restored,
                    {
                        "error_code": "WORKFLOW_ERROR",
                        "message": f"{type(exc).__name__}: {exc}",
                    },
                )
                final_state = self._graph_error_state(exc, restored)
                self._environment.workflow_runtime.save_final(final_state, node="workflow_error")
                break
=======
        try:
            # The solving policy is intentionally not capped by a fixed
            # reasoning/tool-round budget. A later controller will own the
            # stopping policy; keep only a high graph-level safety ceiling for
            # the interim implementation.
            final_state = self._workflow.invoke(
                graph_state,
                config={"recursion_limit": 100000},
            )
        except Exception as exc:  # noqa: BLE001 - keep per-item execution resilient.
            final_state = self._graph_error_state(exc, graph_state)
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
        return self._normalize_final_state(final_state)

    def _initial_graph_state(self, problem: str, metadata: Dict[str, Any]) -> OpenAIMathGraphState:
        session_id = str(metadata.get("session_id") or mathmcp_protocol.new_protocol_id("session"))
        run_id = str(metadata.get("run_id") or mathmcp_protocol.new_protocol_id("run"))
        problem_id = str(metadata.get("problem_id") or metadata.get("idx") or "problem_unknown")
        runtime_limits = dict(metadata)
        runtime_limits.setdefault("max_reroutes", 1)
        return {
            "problem": problem,
            "metadata": dict(metadata),
            "session_id": session_id,
            "protocol_version": mathmcp_protocol.PROTOCOL_VERSION,
            "solve_state": canonicalize_solve_state(initial_solve_state(
                runtime_limits,
                session_id=session_id,
            ) | {"problem": problem, "run_id": run_id, "problem_id": problem_id, "original_problem": problem}, problem_id=problem_id, run_id=run_id),
            "event_log": [
                {
                    "event_id": "event_00001",
                    "node": "input",
                    "step": "input",
                    "event_type": "problem_received",
                    "content": {
                        "idx": metadata.get("idx", 0),
                        "problem": problem,
                    },
                }
            ],
        }

    def _graph_error_state(self, exc: Exception, graph_state: OpenAIMathGraphState) -> Dict[str, Any]:
        summary = state_summary(math_state_from_graph_state(graph_state))
        return {
            "solve_state": dict(graph_state.get("solve_state", {})),
            "event_log": list(graph_state.get("event_log", []) or []),
            "llm_context": dict(graph_state.get("llm_context", {}) or {}),
            "final_response": "UNKNOWN",
            "structured_result": StructuredResult.llm(
                "UNKNOWN",
                subject="general",
                subfield="general",
                confidence=0.0,
                summary="LangGraph workflow execution failed.",
                hint="Check extract, route, policy, tool, verify, and finalize nodes.",
                metadata={
                    "state_summary": summary,
                    "error": f"{type(exc).__name__}: {exc}",
                },
            ).to_dict(),
            "event_log": [
                *list(graph_state.get("event_log", []) or []),
                {
                    "event_id": f"event_{len(graph_state.get('event_log', []) or []) + 1:05d}",
                    "node": "workflow",
                    "step": "graph_error",
                    "event_type": "workflow_failed",
                    "content": {
                        "error": f"{type(exc).__name__}: {exc}",
                        "state_summary": summary,
                    },
                }
            ],
        }

    def _normalize_final_state(self, final_state: Dict[str, Any]) -> Dict[str, Any]:
        final_response = str(final_state.get("final_response", "") or "").strip() or "UNKNOWN"
        structured_result = final_state.get("structured_result")
        if not isinstance(structured_result, dict):
            solve_state = final_state.get("solve_state", {})
            if not isinstance(solve_state, dict):
                solve_state = {}
            route_data = solve_state.get("route", {}) or {}
            structured_result = StructuredResult.llm(
                final_response,
                subject=route_data.get("subject", "general"),
                subfield=route_data.get("subfield", "general"),
                confidence=0.0,
                summary="Workflow finished without a structured result.",
                hint="Check routing, answer compilation, and verification stages.",
                metadata={
                    "state_summary": state_summary(math_state_from_graph_state(final_state))
                },
            ).to_dict()
        event_log = final_state.get("event_log", [])
        return {
            "final_response": final_response,
            "structured_result": structured_result,
            "solve_state": final_state.get("solve_state", {}),
            "event_log": event_log if isinstance(event_log, list) else [],
            "llm_context": final_state.get("llm_context", {}),
            "trace": render_trace(event_log),
        }

__all__ = ["OpenAIMathSolver"]


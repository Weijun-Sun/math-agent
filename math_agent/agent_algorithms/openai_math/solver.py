# OpenAI-Math 算法调度器：创建运行环境和 Workflow，为每道题初始化状态并启动求解流程。
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict

from llm_client import InternChatClient

from math_agent.agent_algorithms.openai_math.bootstrap import OpenAIMathEnvironment, build_environment
from math_agent.agent_algorithms.openai_math.config import AgentConfig
from math_agent.agent_algorithms.openai_math.workflow import build_workflow
from math_agent.mathmcp import protocol as mathmcp_protocol
from math_agent.schemas import StructuredResult
from math_agent.agent_algorithms.openai_math.state import OpenAIMathGraphState


def _adapt_client(client: Any) -> InternChatClient | Any:
    """Normalize either an SDK client or an existing chat wrapper."""

    if callable(getattr(client, "chat", None)):
        return client
    if getattr(getattr(client, "chat", None), "completions", None) is not None:
        return InternChatClient(sdk_client=client)
    raise TypeError("OpenAIMathSolver requires InternChatClient or an OpenAI SDK client.")


@dataclass
class OpenAIMathSolver:
    """OpenAI-Math algorithm scheduler.

    This file is the single algorithm-level dispatch entry. It owns only
    environment creation, workflow startup, per-problem state initialization,
    and final result normalization. Parsing, routing, reasoning, verification,
    MathMCP state handling, and answer compilation live in the environment and
    stage modules.
    """

    client: Any
    config: AgentConfig | None = None

    algorithm_name: str = "OpenAI-Math"
    algorithm_version: str = "1.0"

    def __post_init__(self) -> None:
        self.config = self.config or AgentConfig()
        self.client = _adapt_client(self.client)
        self._environment = build_environment(self.client, self.config)
        self._workflow = build_workflow(self._environment)

    def solve(self, problem: str, metadata: Dict[str, Any] | None = None) -> Dict[str, Any]:
        runtime_metadata = dict(metadata or {})
        graph_state = self._initial_graph_state(problem, runtime_metadata)
        try:
            final_state = self._workflow.invoke(graph_state)
        except Exception as exc:  # noqa: BLE001 - keep per-item execution resilient.
            final_state = self._graph_error_state(exc, graph_state)
        return self._normalize_final_state(final_state)

    def _initial_graph_state(self, problem: str, metadata: Dict[str, Any]) -> OpenAIMathGraphState:
        session_id = str(metadata.get("session_id") or mathmcp_protocol.new_protocol_id("session"))
        metadata.setdefault("max_tool_calls", self.config.max_tool_calls_per_round * max(1, self.config.max_rounds))
        metadata.setdefault("max_reasoning_rounds", max(1, self.config.max_rounds))
        metadata.setdefault("max_reroutes", 1)
        return {
            "raw_problem": problem,
            "idx": metadata.get("idx", 0),
            "session_id": session_id,
            "protocol_version": mathmcp_protocol.PROTOCOL_VERSION,
            "solve_state": self._environment._initial_solve_state(problem, metadata, session_id=session_id),
        }

    def _graph_error_state(self, exc: Exception, graph_state: OpenAIMathGraphState) -> Dict[str, Any]:
        state_summary = self._environment._state_summary(self._environment._math_state_from_graph_state(graph_state))
        return {
            "solve_state": dict(graph_state.get("solve_state", {})),
            "final_response": "UNKNOWN",
            "structured_result": StructuredResult.llm(
                "UNKNOWN",
                subject="general",
                subfield="general",
                confidence=0.0,
                summary="LangGraph workflow execution failed.",
                hint="Check extract, route, policy, tool, verify, and finalize nodes.",
                metadata={
                    "state_summary": state_summary,
                    "error": f"{type(exc).__name__}: {exc}",
                },
            ).to_dict(),
            "trace": [
                {
                    "step": "graph_error",
                    "content": {
                        "error": f"{type(exc).__name__}: {exc}",
                        "state_summary": state_summary,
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
                    "state_summary": self._environment._state_summary(self._environment._math_state_from_graph_state(final_state))
                },
            ).to_dict()
        trace = final_state.get("trace", [])
        return {
            "final_response": final_response,
            "structured_result": structured_result,
            "trace": trace if isinstance(trace, list) else [trace],
        }

    def __getattr__(self, name: str) -> Any:
        """Delegate diagnostic/helper access to the environment.

        The scheduler stays focused on workflow startup while preserving existing debugging
        and test access patterns through the solver instance.
        """
        return getattr(self._environment, name)


__all__ = ["OpenAIMathSolver"]


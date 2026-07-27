# DRT-Math 算法调度器：创建运行环境和 Workflow，为每道题初始化状态并启动求解流程。
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict

from llm_client import InternChatClient

from math_agent.agent_algorithms.drt_math.bootstrap import DRTMathEnvironment, build_environment
from math_agent.agent_algorithms.drt_math.config import AgentConfig
from math_agent.agent_algorithms.drt_math.workflow import build_workflow
from math_agent.mathmcp import protocol as mathmcp_protocol
from math_agent.schemas import StructuredResult

from .state import MathGraphState


@dataclass
class DRTMathSolver:
    """DRT-Math algorithm scheduler.

    This file is the single algorithm-level dispatch entry. It owns only
    environment creation, workflow startup, per-problem state initialization,
    and final result normalization. Parsing, routing, reasoning, verification,
    MathMCP state handling, and answer compilation live in the environment and
    stage modules.
    """

    client: InternChatClient
    config: AgentConfig | None = None

    algorithm_name: str = "DRT-Math"
    algorithm_version: str = "1.0"

    def __post_init__(self) -> None:
        self.config = self.config or AgentConfig()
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

    def _initial_graph_state(self, problem: str, metadata: Dict[str, Any]) -> MathGraphState:
        session_id = str(metadata.get("session_id") or mathmcp_protocol.new_protocol_id("session"))
        metadata.setdefault("max_tool_calls", self.config.max_tool_calls_per_round * max(1, self.config.max_rounds))
        metadata.setdefault("max_reasoning_rounds", max(1, self.config.max_rounds))
        metadata.setdefault("max_reroutes", 1)
        return {
            "raw_problem": problem,
            "idx": metadata.get("idx", 0),
            "session_id": session_id,
            "protocol_version": mathmcp_protocol.PROTOCOL_VERSION,
            "round_id": 0,
            "repair_hint": "",
            "solve_state": self._environment._initial_solve_state(problem, metadata, session_id=session_id),
            "active_tools": [],
            "capabilities": [],
            "loaded_tools": [],
            "required_evidence": [],
            "verified_facts": [],
            "latest_observations": [],
            "claims": [],
            "verified_claims": [],
            "failed_claims": [],
            "budgets": {},
            "verification_report": {},
            "policy_artifact": {},
            "action_request": {},
            "action_request_error": {},
            "policy_action": "stop",
            "policy_plan": [],
            "policy_current_step": 0,
            "policy_decision_summary": "",
            "policy_candidate_answer": "",
            "policy_reroute_request": {},
            "pending_tool_requests": [],
            "executed_tool_request_ids": [],
            "tool_round_id": 0,
            "fallback_calls_used": 0,
            "fallback_reason_used": False,
            "tool_feedback": [],
            "compiled_artifact": {},
            "policy_candidates": [],
            "compiled_candidates": [],
            "scored_candidates": [],
            "candidate_pool": [],
            "attempts": [],
            "routes": [],
            "rules": [],
            "errors": [],
            "trace": [],
            "done": False,
        }

    def _graph_error_state(self, exc: Exception, graph_state: MathGraphState) -> Dict[str, Any]:
        state_summary = self._environment._state_summary(self._environment._math_state_from_graph_state(graph_state))
        return {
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
            structured_result = StructuredResult.llm(
                final_response,
                subject=(final_state.get("route", {}) or {}).get("subject", "general"),
                subfield=(final_state.get("route", {}) or {}).get("subfield", "general"),
                confidence=0.0,
                summary="Workflow finished without a structured result.",
                hint="Check routing, answer compilation, and verification stages.",
                metadata={
                    "state_summary": self._environment._state_summary(
                        self._environment._math_state_from_graph_state(final_state)
                    )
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


__all__ = ["DRTMathSolver"]

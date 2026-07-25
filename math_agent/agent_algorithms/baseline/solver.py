from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Dict

from llm_client import InternChatClient

from math_agent.agent_algorithms.drt_math.config import AgentConfig
from math_agent.agent_algorithms.drt_math.solver import ReasoningAgent as DRTReasoningAgent


@dataclass
class BaselineSolver:
    client: InternChatClient
    config: AgentConfig | None = None

    algorithm_name: str = "baseline"
    algorithm_version: str = "1.0"

    def __post_init__(self) -> None:
        cfg = replace(
            self.config or AgentConfig(),
            enable_rules=False,
            enable_dynamic_tools=False,
            enable_verifier=False,
            policy_sample_times=1,
            max_rounds=1,
            max_tool_rounds=0,
            max_tool_calls_per_round=1,
        )
        self._agent = DRTReasoningAgent(self.client, cfg)

    def solve(self, problem: str, metadata: Dict[str, Any] | None = None) -> Dict[str, Any]:
        return self._agent.solve(problem, metadata or {})

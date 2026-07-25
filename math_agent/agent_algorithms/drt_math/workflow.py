from __future__ import annotations

from llm_client import InternChatClient

from .config import AgentConfig

from .solver import DRTMathSolver


def build_workflow(client: InternChatClient, config: AgentConfig | None = None) -> DRTMathSolver:
    return DRTMathSolver(client=client, config=config)

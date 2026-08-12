"""Intern 工作流入口。"""

from __future__ import annotations

from typing import Any

from math_agent.agent_algorithms.workflows.routed import RoutedInternWorkflow
from math_agent.agent_algorithms.workflows.selector import (
    PROOF_ANSWER_TYPES,
    select_workflow,
)


def build_workflow(agent: Any) -> RoutedInternWorkflow:
    """构建 Intern 单题路由工作流。"""

    return RoutedInternWorkflow(agent)


__all__ = [
    "PROOF_ANSWER_TYPES",
    "RoutedInternWorkflow",
    "build_workflow",
    "select_workflow",
]

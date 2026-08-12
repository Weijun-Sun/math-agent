"""Intern 工作流入口。"""

from __future__ import annotations

from typing import Any

from math_agent.agent_algorithms.workflows.routed import GeneralInternWorkflow


def build_workflow(agent: Any) -> GeneralInternWorkflow:
    """构建 Intern 单题通用工作流。"""

    return GeneralInternWorkflow(agent)


__all__ = [
    "GeneralInternWorkflow",
    "build_workflow",
]

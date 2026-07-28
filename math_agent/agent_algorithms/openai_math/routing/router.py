# OpenAI-Math 路由器模块：根据题意结构选择数学领域、方法、工具和验证资源。
from __future__ import annotations

from typing import Any


def route(agent: Any, problem: str, parsed=None):  # noqa: ANN001
    return agent._route_problem(problem, parsed)


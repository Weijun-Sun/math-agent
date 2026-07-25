from __future__ import annotations

from typing import Any


def route(agent: Any, problem: str, parsed=None):  # noqa: ANN001
    return agent._route_problem(problem, parsed)

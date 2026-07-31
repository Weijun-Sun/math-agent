"""Deterministic rule adapters for Mathematical Analysis."""

from __future__ import annotations

from typing import Any


def rule_elementary_calculus(
    problem: str,
    subject: str = "calculus",
) -> dict[str, Any] | None:
    """Description:
    Solve one directly parseable elementary limit, derivative, or integral problem.

    Args:
        problem: The complete calculus problem text containing one unambiguous operation.
        subject: The routed subject label attached to a successful structured result.

    Returns:
        A structured calculus result as a JSON object, or None when the rule cannot parse the problem.
    """

    from math_agent.rule_tools.rule_solvers import solve_problem_by_rule

    return solve_problem_by_rule(problem, "elementary_calculus", subject)

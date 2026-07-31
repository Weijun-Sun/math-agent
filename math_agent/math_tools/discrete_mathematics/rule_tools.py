"""Deterministic rule adapters for Discrete Mathematics."""

from __future__ import annotations

from typing import Any


def rule_combinatorics_counting(
    problem: str,
    subject: str = "combinatorics",
) -> dict[str, Any] | None:
    """Description:
    Solve one directly parseable finite counting, simple probability, or expectation problem.

    Args:
        problem: The complete discrete problem text containing an explicit finite counting model.
        subject: The routed subject label attached to a successful structured result.

    Returns:
        A structured counting result as a JSON object, or None when the rule cannot parse the problem.
    """

    from math_agent.rule_tools.rule_solvers import solve_problem_by_rule

    return solve_problem_by_rule(problem, "combinatorics_counting", subject)

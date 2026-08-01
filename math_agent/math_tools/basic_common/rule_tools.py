"""Shared adapters for deterministic full-problem rules."""

from __future__ import annotations

from typing import Any


def rule_solve_by_priority(
    problem: str,
    subject: str = "general",
    rule_priority: list[str] | None = None,
) -> dict[str, Any] | None:
    """Description:
    Run deterministic rule solvers in the requested priority order.

    Args:
        problem: The complete mathematical problem text passed to the deterministic rule solver.
        subject: The routed subject label attached to a successful result; use a stable category name.
        rule_priority: An optional ordered sequence of rule names to try first; omit it to use the solver default order.

    Returns:
        A structured rule-result mapping, or None when no deterministic rule applies.
    """

    from math_agent.rule_tools.rule_solvers import solve_problem_by_priority

    return solve_problem_by_priority(problem, subject, rule_priority)

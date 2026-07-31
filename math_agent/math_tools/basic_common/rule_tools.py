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
        problem: The complete mathematical problem text to parse with deterministic rules.
        subject: The routed subject label attached to a successful structured result.
        rule_priority: An optional ordered JSON array of deterministic rule names to try first.

    Returns:
        A structured rule result as a JSON object, or None when no deterministic rule applies.
    """

    from math_agent.rule_tools.rule_solvers import solve_problem_by_priority

    return solve_problem_by_priority(problem, subject, rule_priority)

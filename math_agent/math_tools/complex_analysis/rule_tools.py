"""Deterministic rule adapters for Complex Analysis."""

from __future__ import annotations

from typing import Any


def rule_simple_residue(
    problem: str,
    subject: str = "complex_analysis",
) -> dict[str, Any] | None:
    """Description:
    Solve one directly parseable complex-residue problem with the deterministic residue rule.

    Args:
        problem: The complete residue problem text containing the function and target pole.
        subject: The routed subject label attached to a successful structured result.

    Returns:
        A structured residue result as a JSON object, or None when the rule cannot parse the problem.
    """

    from math_agent.rule_tools.rule_solvers import solve_problem_by_rule

    return solve_problem_by_rule(problem, "simple_residue", subject)

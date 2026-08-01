"""Deterministic rule adapters for Discrete Mathematics."""

from __future__ import annotations

from typing import Any


def rule_combinatorics_counting(
    problem: str,
    subject: str = "combinatorics",
) -> dict[str, Any] | None:
    """Description:
    Use only when one short problem is directly parseable by the registered combinatorics counting rules. It may cover finite counting, simple probability, or expectation. Do not pass a multi-part problem, proof request, ambiguous wording, or a problem requiring an unsupported theorem.

    Args:
        problem: One short, self-contained discrete problem with one explicit finite counting, simple probability, or expectation target. Do not pass multi-part or unsupported problems.
        subject: Optional routing label copied into the structured result; it does not change the calculation. Defaults to combinatorics.

    Returns:
        A structured rule-solver result object, or None when no supported pattern is recognized.
    """

    from math_agent.rule_tools.rule_solvers import solve_problem_by_rule

    return solve_problem_by_rule(problem, "combinatorics_counting", subject)

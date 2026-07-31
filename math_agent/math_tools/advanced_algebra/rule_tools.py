"""Deterministic rule adapters for Advanced Algebra."""

from __future__ import annotations

from typing import Any


TOOL_CONDITIONS = {
    "rule_linear_algebra_symbolic": "problem must contain exactly one supported target and either a LaTeX matrix environment or, for eigenvalues, an explicit diag(...) expression.",
}


def rule_linear_algebra_symbolic(
    problem: str,
) -> dict[str, Any] | None:
    """Description:
    Parse and solve one short LaTeX matrix request for determinant, rank, trace, or eigenvalues.

    Args:
        problem: A short self-contained problem with exactly one supported operation and a matrix written in a LaTeX matrix environment such as \begin{pmatrix}1&2\\3&4\end{pmatrix}; an explicit diag(...) expression is also accepted for eigenvalues.

    Returns:
        A StructuredResult object containing final_answer plus routing, rule, engine, summary, and check metadata; None when no single supported operation and matrix can be parsed.
    """

    from math_agent.rule_tools.rule_solvers import solve_problem_by_rule

    return solve_problem_by_rule(problem, "linear_algebra_symbolic", "advanced_algebra")

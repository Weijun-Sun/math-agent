"""Deterministic rule adapters for Complex Analysis."""

from __future__ import annotations

from typing import Any


def rule_simple_residue(
    problem: str,
    subject: str = "complex_analysis",
) -> dict[str, Any] | None:
    """Description:
    Use this tool whenever a short raw problem statement explicitly asks for one residue and contains one parseable function and target pole. The function may be written as LaTeX or as a plain SymPy-style expression such as f(z)=1/((z-2)*(z-3)^2). Do not manually extract the expression, solve the residue, or pass a multi-part complex-analysis problem. Treat a returned final_answer as authoritative for the parsed residue request; a missing result means the text was not safely recognized.

    Args:
        problem: The complete single-residue problem text containing one explicit LaTeX or plain SymPy-style function formula and the target pole; do not pass unrelated context or multiple tasks.
        subject: The routing label stored in a successful structured result; normally keep the default "complex_analysis".

    Returns:
        A StructuredResult-compatible object containing final_answer and rule metadata, or None when the supported residue pattern cannot be parsed.
    """

    from math_agent.rule_tools.rule_solvers import solve_problem_by_rule

    return solve_problem_by_rule(problem, "simple_residue", subject)

from __future__ import annotations

from math_agent.rule_tools import rule_solvers


def solve_algebra_rule(problem: str, rule_name: str = "linear_algebra_symbolic", subject: str = "linear_algebra"):
    return rule_solvers.solve_problem_by_rule(problem, rule_name, subject=subject)


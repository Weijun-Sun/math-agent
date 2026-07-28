from __future__ import annotations

from math_agent.rule_tools import rule_solvers


def solve_number_theory_rule(problem: str, rule_name: str = "number_theory_arithmetic", subject: str = "number_theory"):
    return rule_solvers.solve_problem_by_rule(problem, rule_name, subject=subject)


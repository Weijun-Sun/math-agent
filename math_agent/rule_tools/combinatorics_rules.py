from __future__ import annotations

from math_agent.rule_tools import rule_solvers


def solve_combinatorics_rule(problem: str, rule_name: str = "combinatorics_counting", subject: str = "combinatorics"):
    return rule_solvers.solve_problem_by_rule(problem, rule_name, subject=subject)


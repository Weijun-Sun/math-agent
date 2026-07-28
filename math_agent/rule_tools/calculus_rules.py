from __future__ import annotations

from math_agent.rule_tools import rule_solvers


def solve_calculus_rule(problem: str, rule_name: str = "elementary_calculus", subject: str = "calculus"):
    return rule_solvers.solve_problem_by_rule(problem, rule_name, subject=subject)


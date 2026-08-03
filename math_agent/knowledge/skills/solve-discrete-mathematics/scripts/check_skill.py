"""Run deterministic checks for the project-local discrete mathematics skill."""

from __future__ import annotations

import sys
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[5]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from math_agent.knowledge.skills.discrete_math import classify, load_references  # noqa: E402
from math_agent.agent_algorithms.openai_math.nodes.route import build_route  # noqa: E402
from math_agent.knowledge.taxonomy import subjects  # noqa: E402
from math_agent.mathmcp.tool_dispatcher import MathToolDispatcher  # noqa: E402


CASES = (
    ("Prove every k-regular bipartite graph has a perfect matching", "matching_flow", "prove"),
    ("Count subsets with no two adjacent elements", "combinatorial_counting", "count"),
    ("Prove R is an equivalence relation", "discrete_sets_relations", "prove"),
    ("Solve the recurrence a_n=3a_{n-1}-2a_{n-2}", "recurrence_generating_functions", "compute"),
    ("Determine whether a propositional formula is a tautology", "discrete_logic", "decide"),
    ("Solve 3x congruent to 5 modulo 7", "discrete_number_theory", "compute"),
    ("Prove a subgroup has order dividing the group order", "algebraic_structures", "prove"),
)


def main() -> int:
    agent = type(
        "CheckAgent",
        (),
        {
            "config": type(
                "CheckConfig",
                (),
                {"enable_dynamic_tools": False, "enable_verifier": False},
            )(),
            "tool_dispatcher": MathToolDispatcher(),
        },
    )()
    for problem, expected_subtype, expected_task in CASES:
        result = classify(problem)
        if (result.subtype, result.task_type) != (expected_subtype, expected_task):
            print(
                f"FAIL: {problem}\n"
                f"  expected: {expected_subtype}/{expected_task}\n"
                f"  actual:   {result.subtype}/{result.task_type}"
            )
            return 1
        subject = subjects.classify_subject(problem)
        subfield = subjects.classify_subfield(problem, subject)
        if subfield != expected_subtype:
            print(f"FAIL taxonomy: {problem}: {subject}/{subfield}")
            return 1
        if not load_references(result.reference_files, max_chars=600):
            print(f"FAIL references: {problem}")
            return 1
        route = build_route(agent, problem)
        if route.skill_name != "solve-discrete-mathematics":
            print(f"FAIL skill route: {problem}: {route.skill_name}")
            return 1
        if len(route.reference_files) > 2:
            print(f"FAIL reference bound: {problem}: {route.reference_files}")
            return 1
        if not set(route.tools).issubset(
            set(agent.tool_dispatcher.available_tool_names())
            | {"rule_number_theory_arithmetic", "rule_combinatorics_counting"}
        ):
            print(f"FAIL unregistered tool route: {problem}: {route.tools}")
            return 1
    print(f"OK: {len(CASES)} discrete-math routing cases")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

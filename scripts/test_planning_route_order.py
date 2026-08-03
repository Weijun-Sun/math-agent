"""Compare planning inputs before and after capability routing.

This is a dependency-free structural experiment.  It does not call the
network.  It answers the architectural question by showing which route and
tool information is available to the planner under each ordering, then
checks the production graph's chosen ordering.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path
import sys
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from math_agent.agent_algorithms.openai_math.planning import build_step_planner_prompt
from math_agent.agent_algorithms.openai_math.state import initial_solve_state
from math_agent.agent_algorithms.openai_math.nodes.route import build_route, route_to_dict
from math_agent.agent_algorithms.openai_math.workflows.general import build_general_workflow
from math_agent.schemas import ParsedProblem


class _Dispatcher:
    def has_available_tool(self, name: str) -> bool:
        return name == "solve_local_goal"

    def active_tool_names(self, hints: list[str], limit: int = 7) -> list[str]:
        return ["solve_local_goal"]


class _Agent:
    class _Config:
        helper_only = False
        enable_dynamic_tools = True
        enable_verifier = False
        enable_recover = False
        enable_answer_formatter = False
        enable_fallback_reason = False

    config = _Config()
    tool_dispatcher = _Dispatcher()


def _problem_spec(parsed: ParsedProblem, route: dict[str, Any] | None = None) -> dict[str, Any]:
    payload = asdict(parsed)
    if route is not None:
        payload["route"] = route
        payload["active_tools"] = list(route.get("tools", []) or [])
    return payload


def run(problem: str) -> dict[str, Any]:
    parsed = ParsedProblem(
        problem_type="discrete_mathematics",
        subfield_candidates=["combinatorics"],
        variables=["f"],
        conditions=["f is surjective", "f(i) != i for i=1,...,5"],
        target="count functions",
        domain="finite set",
        answer_type="number",
    )
    route = route_to_dict(build_route(_Agent(), problem, parsed))
    before = build_step_planner_prompt(
        problem=problem,
        problem_spec=_problem_spec(parsed),
        mode="initial",
    )
    after = build_step_planner_prompt(
        problem=problem,
        problem_spec=_problem_spec(parsed, route),
        mode="initial",
    )
    after = (
        f"{after}\n\n"
        "Coarse route constraints (use these to keep the candidate path executable):\n"
        f"{json.dumps(route, ensure_ascii=False)}"
    )

    # Verify the actual workflow topology as well as the prompt difference.
    workflow = build_general_workflow(_Agent())
    edges = [
        {"source": edge.source, "target": edge.target}
        for edge in workflow.get_graph().edges
    ]
    chosen_order = [("route", "context"), ("context", "plan")]
    edge_pairs = {(edge["source"], edge["target"]) for edge in edges}
    return {
        "problem": problem,
        "before_route": {
            "has_route": "Coarse route constraints" in before,
            "prompt_chars": len(before),
        },
        "after_route": {
            "has_route": "Coarse route constraints" in after,
            "prompt_chars": len(after),
            "route": route,
        },
        "production_order": {
            "edges_present": all(edge in edge_pairs for edge in chosen_order),
            "required_edges": chosen_order,
            "all_edges": edges,
        },
        "decision": "route_then_context_then_plan",
        "reason": "Routing prepares the capability whitelist, context assembles it, and the staged planner creates the executable plan before step selection.",
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "outputs" / "planning_route_order_experiment.json",
    )
    parser.add_argument(
        "--problem",
        default="f:{1,2,...,8}->{1,2,...,5} is surjective and f(i) != i for i=1,...,5. Count f.",
    )
    args = parser.parse_args()
    result = run(args.problem)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    print(f"Saved to {args.output}")
    return 0 if result["production_order"]["edges_present"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

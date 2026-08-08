from __future__ import annotations

from fractions import Fraction
from math import comb
from types import SimpleNamespace

import sympy as sp

from math_agent.agent_algorithms.openai_math.config import AgentConfig
from math_agent.agent_algorithms.openai_math.discovery_mode import (
    build_discovery_plan_payload,
    classify_discovery_problem,
    discovery_completion_issues,
    initialize_discovery_tracking,
    record_verified_discovery_step,
)
from math_agent.agent_algorithms.openai_math.nodes.plan import plan_node
from math_agent.agent_algorithms.openai_math.nodes.route import build_route_node
from math_agent.agent_algorithms.openai_math.state import initial_solve_state
from math_agent.math_tools.discrete_mathematics.discovery_tools import (
    discover_exact_sequence,
    verify_discovery_formula,
)
from math_agent.mathmcp.code_agent import CODE_AGENT_PROMPT
from math_agent.mathmcp.tool_dispatcher import MathToolDispatcher


CARD_PROBLEM = (
    "设n是正整数。有n张红色卡片与n张蓝色卡片，初始红色卡片写0，蓝色卡片写1。"
    "一次操作选择红卡上的实数x和蓝卡上的实数y，满足x<y，将两数擦去并在两卡写下(x+y)/2。"
    "求最小正整数n，使得任意有限次操作后可以让所有红色卡片上的实数之和大于100。"
)


def test_raw_classifier_detects_local_operation_threshold_without_subject_route() -> None:
    decision = classify_discovery_problem(CARD_PROBLEM)

    assert decision.enabled is True
    assert decision.operation_family == "averaging_replacement"
    assert decision.target_family == "minimum_parameter_threshold"
    assert "repeated_or_local_operation" in decision.reasons


def test_classifier_detects_english_reachability_but_rejects_direct_arithmetic() -> None:
    english = (
        "There are n tokens with integer values. In each operation choose two tokens, "
        "remove them, and replace both values by their average. Determine the minimum n "
        "that guarantees a reachable state whose total exceeds T."
    )

    assert classify_discovery_problem(english).enabled is True
    assert classify_discovery_problem("Compute 17*23 exactly.").enabled is False
    assert classify_discovery_problem("Find the maximum of x(1-x) on [0,1].").enabled is False


def test_route_activates_discovery_even_when_ordinary_routing_is_disabled() -> None:
    agent = SimpleNamespace(
        config=AgentConfig(enable_routing=False),
        tool_dispatcher=MathToolDispatcher(),
    )
    solve_state = initial_solve_state({}, session_id="discovery-route")
    solve_state["parsed"] = {
        "problem_type": "general",
        "target": "求最小正整数n",
        "answer_type": "number",
    }

    result = build_route_node(
        agent,
        {"problem": CARD_PROBLEM, "solve_state": solve_state},
    )

    routed = result["solve_state"]
    assert routed["problem_mode"] == "discovery"
    assert routed["planning_requested"] is True
    assert "discover_exact_sequence" in routed["active_tools"]
    assert "verify_discovery_formula" in routed["active_tools"]


def test_discovery_plan_is_deterministic_multistage_and_does_not_call_planner() -> None:
    class _NoPlannerAgent:
        config = AgentConfig(enable_deterministic_discovery_plan=True)

        def openai_planner_llm(self, *args, **kwargs):
            raise AssertionError("deterministic discovery plan must not call the planner")

    solve_state = initial_solve_state({}, session_id="discovery-plan")
    solve_state.update(
        {
            "problem": CARD_PROBLEM,
            "problem_mode": "discovery",
            "planning_requested": True,
            "discovery_profile": {
                "max_states": 100_000,
                "max_transitions": 1_000_000,
                "small_parameter_limit": 8,
                "minimum_hypotheses": 2,
            },
        }
    )
    result = plan_node(
        _NoPlannerAgent(),
        {"problem": CARD_PROBLEM, "solve_state": solve_state},
    )

    plan = result["solve_state"]["plan_state"]
    assert list(plan["steps"]) == [f"step_{index}" for index in range(1, 8)]
    assert result["solve_state"]["planning_diagnostics"]["source"] == "deterministic_discovery"
    assert result["solve_state"]["discovery_step_roles"]["step_4"] == "falsification"
    assert len(result["solve_state"]["discovery_obligations"]) == 9


def test_finite_evidence_cannot_pass_gate_until_proof_chain_is_verified() -> None:
    state = {
        "problem_mode": "discovery",
        "proof_obligations": [],
        "candidate_pool": [],
    }
    state = initialize_discovery_tracking(state)
    for step_id in ("step_1", "step_2", "step_3", "step_4"):
        state = record_verified_discovery_step(
            state,
            step_id=step_id,
            artifacts=[
                {
                    "artifact_id": f"artifact_{step_id}",
                    "content": f"finite-scope verified output for {step_id}",
                }
            ],
        )

    assert any(item["status"] == "experimental" for item in state["candidate_pool"])
    assert not any(item["status"] == "proved" for item in state["candidate_pool"])
    issue_types = {item["type"] for item in discovery_completion_issues(state)}
    assert "unresolved_discovery_obligations" in issue_types
    assert "no_proved_discovery_candidate" in issue_types


def test_verified_construction_upper_bound_and_synthesis_open_final_gate() -> None:
    state = initialize_discovery_tracking(
        {"problem_mode": "discovery", "proof_obligations": [], "candidate_pool": []}
    )
    for step_id in (f"step_{index}" for index in range(1, 8)):
        state = record_verified_discovery_step(
            state,
            step_id=step_id,
            artifacts=[
                {
                    "artifact_id": f"artifact_{step_id}",
                    "content": f"independently verified result for {step_id}",
                }
            ],
        )

    assert all(item["status"] == "proved" for item in state["discovery_obligations"])
    assert any(item["status"] == "proved" for item in state["candidate_pool"])
    assert discovery_completion_issues(state) == []


def test_sequence_tools_preserve_finite_scope_and_exact_counterexamples() -> None:
    discovered = discover_exact_sequence(
        [str(index * index) for index in range(8)],
        start_index=0,
        enable_sympy_guess=False,
    )
    rejected = verify_discovery_formula(
        ["0", "1", "4", "10", "16"],
        "n**2",
        start_index=0,
    )

    assert discovered["evidence_scope"]["universal_proof"] is False
    assert discovered["candidates"]
    assert discovered["candidates"][0]["status"] == "verified_on_range"
    assert rejected["status"] == "rejected"
    assert rejected["verification"]["counterexample"] == {
        "index": 3,
        "actual": "10",
        "predicted": "9",
    }


def test_code_agent_contract_allows_one_bounded_structured_exact_experiment() -> None:
    assert "bounded structured experiment" in CODE_AGENT_PROMPT
    assert "complete/truncated" in CODE_AGENT_PROMPT
    assert "never a proof of optimality" in CODE_AGENT_PROMPT


def test_discovery_plan_payload_contains_no_problem_specific_answer() -> None:
    payload = build_discovery_plan_payload(
        {
            "problem": CARD_PROBLEM,
            "solve_state": {
                "problem": CARD_PROBLEM,
                "discovery_profile": {
                    "max_states": 100_000,
                    "max_transitions": 1_000_000,
                    "small_parameter_limit": 8,
                    "minimum_hypotheses": 2,
                },
            },
        }
    )
    serialized = str(payload)
    assert "106" not in serialized
    assert "matching_bounds" in payload["strategy"]["name"]


def test_card_problem_regression_rediscovers_ratio_and_threshold_from_exact_data() -> None:
    # Benchmark facts live only in the regression test.  Production discovery
    # code receives an arbitrary exact sequence and contains neither this
    # formula nor the expected threshold.
    deficits = [
        Fraction(n * comb(2 * n, n), 4 ** n)
        for n in range(1, 13)
    ]
    discovered = discover_exact_sequence(
        [str(value) for value in deficits],
        start_index=1,
        max_ratio_degree=2,
        enable_sympy_guess=False,
    )
    n = sp.Symbol("n", integer=True)
    ratios = [
        sp.sympify(item["ratio"], locals={"n": n})
        for item in discovered["candidates"]
        if item["kind"] == "rational_ratio" and item["ratio"]
    ]
    assert any(sp.simplify(ratio - (2 * n + 1) / (2 * n)) == 0 for ratio in ratios)

    first = next(
        size
        for size in range(1, 200)
        if Fraction(size) - Fraction(size * comb(2 * size, size), 4 ** size) > 100
    )
    assert first == 106
    previous = first - 1
    assert Fraction(previous) - Fraction(
        previous * comb(2 * previous, previous), 4 ** previous
    ) <= 100


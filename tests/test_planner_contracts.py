from __future__ import annotations

import pytest

from math_agent.agent_algorithms.openai_math.nodes.plan import build_plan_state
from math_agent.agent_algorithms.openai_math.planning.step_planner import parse_step_plan
from math_agent.agent_algorithms.openai_math.planning.step_planner import plan_fingerprint
from math_agent.agent_algorithms.openai_math.planning.failure_ledger import record_failed_strategy
from math_agent.agent_algorithms.openai_math.nodes.extract import (
    _build_root_goal_spec,
    _initial_proof_obligations,
)
from math_agent.schemas import ParsedProblem
from math_agent.agent_algorithms.openai_math.state import initial_solve_state


def test_planner_extracts_verifiable_obligation_contract_fields() -> None:
    response = (
        "Step 1: GOAL: Establish the local bound | "
        "INPUT: the original inequality conditions | "
        "EXPECTED_OUTPUT: a bound proof | "
        "SUCCESS_CRITERIA: the bound is justified for every permitted input | "
        "DEPENDENCIES: none | ROOT_OBLIGATION_ID: root_bound | TASK_TYPE: prove | "
        "OUTPUT_SCHEMA: proof with assumptions, derivation, and conclusion | "
        "RISK_TAGS: quantifier, boundary | VERIFIER_PROFILE: forward_review | "
        "METHOD_HINTS: consider a direct inequality argument"
    )

    parsed = parse_step_plan(response)

    assert parsed.parse_ok, parsed.parse_error
    step = parsed.steps[0]
    assert step.root_obligation_id == "root_bound"
    assert step.task_type == "prove"
    assert step.output_schema.startswith("proof with assumptions")
    assert step.risk_tags == ["quantifier", "boundary"]
    assert step.verifier_profile == "forward_review"


def test_planner_quality_warns_about_chapter_sized_and_locked_method_steps() -> None:
    response = (
        "Step 1: GOAL: Prove termination and compute the answer and verify the bound | "
        "INPUT: the transition rule | EXPECTED_OUTPUT: a proof | "
        "SUCCESS_CRITERIA: prove using Phi and show the triangle count decreases | "
        "DEPENDENCIES: none"
    )

    parsed = parse_step_plan(response)

    assert parsed.parse_ok, parsed.parse_error
    assert "invalid_plan_quality:step_too_large:step_1" in parsed.quality_warnings
    assert "invalid_plan_quality:unverified_assumption:step_1" in parsed.quality_warnings


def test_plan_state_rejects_fact_ids_that_are_not_active_verified() -> None:
    solve_state = initial_solve_state({})
    solve_state.update(
        {
            "problem": "Prove a local claim.",
            "fact_ledger": {
                "F1": {
                    "fact_id": "F1",
                    "step_id": "step_0",
                    "status": "verified",
                    "active": True,
                    "result": "the trusted premise",
                }
            },
        }
    )
    state = {"problem": solve_state["problem"], "solve_state": solve_state}
    payload = {
        "steps": [
            {
                "id": "step_1",
                "goal": "Use the trusted premise to establish the local claim",
                "input": "the original conditions",
                "expected_output": "a local proof",
                "output_schema": "proof with conclusion",
                "success_criteria": ["the local claim is justified"],
                "dependencies": [],
                "allowed_fact_ids": ["F_missing"],
            }
        ]
    }

    with pytest.raises(ValueError, match="unavailable verified facts"):
        build_plan_state(payload, state=state)


def test_plan_state_preserves_allowed_fact_contract() -> None:
    solve_state = initial_solve_state({})
    solve_state.update(
        {
            "problem": "Prove a local claim.",
            "fact_ledger": {
                "F1": {
                    "fact_id": "F1",
                    "step_id": "step_0",
                    "status": "verified",
                    "active": True,
                    "result": "the trusted premise",
                }
            },
        }
    )
    state = {"problem": solve_state["problem"], "solve_state": solve_state}
    plan = build_plan_state(
        {
            "steps": [
                {
                    "id": "step_1",
                    "goal": "Establish the local claim",
                    "input": "the trusted premise",
                    "expected_output": "a local proof",
                    "success_criteria": ["the local claim is justified"],
                    "dependencies": [],
                    "allowed_fact_ids": ["F1"],
                    "task_type": "prove",
                }
            ]
        },
        state=state,
    )

    assert plan.steps["step_1"].allowed_fact_ids == ["F1"]
    assert plan.steps["step_1"].output_schema == "a local proof"


def test_failed_strategy_records_counterexample_and_forbids_replay() -> None:
    entries = record_failed_strategy(
        [],
        method="binary potential",
        hypothesis="the potential decreases on every move",
        counterexample="state HTH violates the claimed decrease",
        step_id="step_2",
    )

    assert entries[0]["method_family"] == "binary_encoding"
    assert entries[0]["status"] == "falsified"
    assert entries[0]["forbidden_until_replanned"] is True
    assert entries[0]["usable_as_premise"] is False
    assert entries[0]["counterexample"]


def test_plan_fingerprint_ignores_step_ids_and_formatting() -> None:
    first = {
        "steps": [{
            "id": "step_1", "goal": "Establish X", "input": "C",
            "expected_output": "a proof", "success_criteria": ["X holds"],
            "dependencies": [],
        }]
    }
    second = {
        "steps": [{
            "id": "step_9", "goal": " establish   x ", "input": "c",
            "expected_output": "a proof", "success_criteria": ["x holds"],
            "dependencies": [],
        }]
    }

    assert plan_fingerprint(first) == plan_fingerprint(second)


def test_coin_problem_has_distinct_termination_and_average_obligations() -> None:
    spec = _build_root_goal_spec(
        "show finiteness and determine the average value",
        "integer",
        "number",
        "Show that l(C) is finite, and determine its average value.",
    )
    parsed = ParsedProblem(
        answer_type="number",
        target="show finiteness and determine the average value",
        root_goal_spec=spec,
    )

    obligations = _initial_proof_obligations(parsed)

    assert [item["id"] for item in obligations] == ["termination", "average_value"]


def test_small_case_verification_literals_are_not_answer_leakage() -> None:
    response = (
        "Step 1: GOAL: Verify the derived expression on small cases n=1,2,3 | "
        "INPUT: the verified expression from step_0 and the original transition rule | "
        "EXPECTED_OUTPUT: a verification table | "
        "SUCCESS_CRITERIA: computed values for n=1,2,3 match the verified expression | "
        "DEPENDENCIES: none | TASK_TYPE: verify | OUTPUT_SCHEMA: verification table"
    )

    parsed = parse_step_plan(response)

    assert parsed.parse_ok
    assert "result_leaked" not in ";".join(parsed.quality_warnings)

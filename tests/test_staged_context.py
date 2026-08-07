from __future__ import annotations

from math_agent.agent_algorithms.openai_math.planning.models import (
    Artifact,
    StepState,
    StrategyState,
    empty_plan_state,
)
from math_agent.agent_algorithms.openai_math.reasoning.progress_context import (
    build_executor_context,
    build_integrator_context,
    build_planner_context,
    build_verifier_context,
)


def _state() -> dict:
    plan = empty_plan_state("prove the claim")
    plan["version"] = 2
    plan["current_step_id"] = "s2"
    plan["strategy"] = StrategyState(
        name="double_counting",
        confidence=0.7,
        fallback_hints=["max_flow"],
    ).__dict__
    plan["steps"] = {
        "s1": StepState(
            step_id="s1",
            goal="establish the graph assumptions",
            status="completed",
            artifact_ids=["a1"],
        ).__dict__,
        "s2": StepState(
            step_id="s2",
            goal="prove the key inequality",
            dependencies=["s1"],
            success_criteria=["derive the inequality for every subset"],
            status="active",
        ).__dict__,
        "s3": StepState(
            step_id="s3",
            goal="write the final conclusion",
            dependencies=["s2"],
            status="pending",
        ).__dict__,
    }
    plan["artifacts"] = {
        "a1": Artifact(
            artifact_id="a1",
            artifact_type="lemma",
            content="The graph is bipartite.",
            source_step="s1",
            status="verified",
            evidence_ids=["tool_1"],
            plan_version=2,
        ).__dict__,
        "a2": Artifact(
            artifact_id="a2",
            artifact_type="candidate",
            content="Unverified guess.",
            source_step="s2",
            status="candidate",
            plan_version=2,
        ).__dict__,
    }
    return {
        "problem": "Prove the claim.",
        "solve_state": {
            "problem": "Prove the claim.",
            "parsed": {
                "problem_type": "proof",
                "subfield_candidates": ["matching_flow"],
                "target": "prove the claim",
                "answer_type": "proof",
            },
            "route": {
                "subject": "discrete_math",
                "subfield": "matching_flow",
                "methods": ["hall_theorem"],
                "tools": ["is_connected"],
            },
            "plan_state": plan,
            "current_step_id": "s2",
            "active_tools": ["solve_local_goal"],
            "remaining_budget": {"reasoning_rounds": 3, "reroutes": 1},
            "working_memory": {"next_obligation": "bound the degree"},
            "hard_constraints": ["must hold for every subset"],
            "tool_evidence": {
                "tool_1": {
                    "tool_id": "tool_1",
                    "request_id": "request_1",
                    "source": {"name": "is_connected"},
                    "status": "success",
                    "verified": True,
                    "result": {"connected": True},
                }
            },
        },
    }


def test_planner_context_keeps_verified_artifacts_and_plan_summary() -> None:
    context = build_planner_context(_state())

    assert context["context_type"] == "planner"
    assert context["P_plan"]["current_step_id"] == "s2"
    assert [item["id"] for item in context["K_verified_artifacts"]] == ["a1"]


def test_executor_context_exposes_only_the_minimal_step_contract() -> None:
    context = build_executor_context(_state())

    assert context["context_type"] == "executor"
    assert context["P_current_step"]["id"] == "s2"
    assert context["K_known_conditions"]["items"][0]["condition_id"] == "K1"
    assert context["K_known_conditions"]["items"][0]["statement"] == "The graph is bipartite."
    assert context["K_known_conditions"]["items"][0]["scope"]["conditions"] == [
        "must hold for every subset"
    ]
    assert context["W_working_memory"]["items"] == []


def test_self_contained_local_step_omits_full_original_problem() -> None:
    unique_original = (
        "FULL_ORIGINAL_PROBLEM_TEXT_SHOULD_NOT_BE_SENT_TO_LOCAL_REASONING "
        "with a separate final demand."
    )
    state = _state()
    state["problem"] = unique_original
    state["solve_state"]["problem"] = unique_original
    state["solve_state"]["plan_state"]["steps"]["s2"]["input"] = (
        "For every subset S of the stated bipartite graph, use the verified "
        "bipartite premise from s1 and derive the required neighborhood bound."
    )

    executor = build_executor_context(state)
    verifier = build_verifier_context(state, candidate={"artifact_ids": ["a1"]})

    assert "problem" not in executor["Q_problem"]
    assert "problem_fallback" not in executor["Q_problem"]
    assert unique_original not in str(executor)
    assert unique_original not in str(verifier)


def test_incomplete_local_step_never_restores_original_problem() -> None:
    state = _state()
    state["solve_state"]["plan_state"]["steps"]["s2"]["input"] = "use the original problem"

    context = build_executor_context(state)

    assert "problem_fallback" not in context["Q_problem"]
    assert "Prove the claim." not in str(context)


def test_every_step_receives_all_extracted_conditions_without_raw_problem() -> None:
    state = _state()
    raw_problem = "UNIQUE RAW ROOT PROBLEM: prove the theorem and compute Z."
    root_target = "prove the theorem and compute Z"
    variables = [f"variable_{index}" for index in range(1, 34)]
    conditions = [f"condition_{index}" for index in range(1, 38)]
    hard_constraints = [f"hard_constraint_{index}" for index in range(1, 36)]
    subfields = [f"subfield_{index}" for index in range(1, 9)]
    state["problem"] = raw_problem
    state["solve_state"]["problem"] = raw_problem
    state["solve_state"]["parsed"].update({
        "target": root_target,
        "variables": variables,
        "conditions": conditions,
        "subfield_candidates": subfields,
    })
    state["solve_state"]["hard_constraints"] = hard_constraints

    for step_id in ("s1", "s2", "s3"):
        context = build_executor_context(state, step_id=step_id)
        contract = context["Q_problem"]
        assert contract["variables"] == variables
        assert contract["conditions"] == conditions
        assert contract["hard_constraints"] == hard_constraints
        assert contract["subfield_candidates"] == subfields
        assert raw_problem not in str(context)
        assert root_target not in str(contract)

    planner_context = build_planner_context(state)
    parsed = planner_context["Q_original"]["parsed"]
    assert parsed["variables"] == variables
    assert parsed["conditions"] == conditions
    assert parsed["subfield_candidates"] == subfields
    assert planner_context["Q_original"]["hard_constraints"] == hard_constraints


def test_executor_context_does_not_leak_unscoped_facts() -> None:
    state = _state()
    state["solve_state"]["fact_ledger"] = {
        "F1": {
            "fact_id": "F1",
            "step_id": "s1",
            "status": "verified",
            "active": True,
            "result": "trusted premise",
        },
        "F2": {
            "fact_id": "F2",
            "step_id": "other_step",
            "status": "verified",
            "active": True,
            "result": "unrelated premise",
        },
    }

    context = build_executor_context({**state, "solve_state": {
        **state["solve_state"],
        "plan_state": {
            **state["solve_state"]["plan_state"],
            "steps": {
                **state["solve_state"]["plan_state"]["steps"],
                "s2": {
                    **state["solve_state"]["plan_state"]["steps"]["s2"],
                    "allowed_fact_ids": ["F1"],
                    "available_fact_ids": [],
                },
            },
        },
    }})

    items = context["K_known_conditions"]["items"]
    assert [item["statement"] for item in items] == ["trusted premise"]


def test_executor_context_with_no_dependencies_exposes_no_facts() -> None:
    state = _state()
    state["solve_state"]["fact_ledger"] = {
        "F1": {
            "fact_id": "F1",
            "step_id": "s1",
            "status": "verified",
            "active": True,
            "result": "trusted premise",
        }
    }
    state["solve_state"]["plan_state"]["steps"]["s2"]["dependencies"] = []
    state["solve_state"]["plan_state"]["steps"]["s2"]["allowed_fact_ids"] = []

    context = build_executor_context(state)

    assert context["K_known_conditions"]["items"] == []


def test_verifier_context_selects_artifact_evidence() -> None:
    context = build_verifier_context(
        _state(),
        candidate={"artifact_ids": ["a1"]},
    )

    assert context["context_type"] == "verifier"
    assert context["P_current_step"]["id"] == "s2"
    assert [item["tool_id"] for item in context["E_evidence"]] == ["tool_1"]


def test_integrator_context_only_contains_verified_artifacts() -> None:
    context = build_integrator_context(_state())

    assert context["context_type"] == "integrator"
    assert [item["id"] for item in context["K_verified_artifacts"]] == ["a1"]
    assert context["P_completed_steps"][0]["id"] == "s1"

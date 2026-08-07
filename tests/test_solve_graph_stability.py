from __future__ import annotations

from math_agent.agent_algorithms.openai_math.nodes.plan import (
    _parse_plan_payload,
    build_plan_state,
)
from math_agent.agent_algorithms.openai_math.nodes.select_step import select_step_node
from math_agent.agent_algorithms.openai_math.nodes.verify_complete import (
    _deterministic_complete,
)
from math_agent.agent_algorithms.openai_math.planning.models import (
    Artifact,
    PlanState,
    StepState,
    plan_state_to_dict,
)
from math_agent.agent_algorithms.openai_math.planning.failure_ledger import (
    record_failed_strategy,
)
from math_agent.agent_algorithms.openai_math.solve_graph import (
    SolveGraphInvariantError,
    SolveGraphManager,
)
from math_agent.agent_algorithms.openai_math.state import initial_solve_state
from math_agent.agent_algorithms.openai_math.state import plan_bank_updates


def _verified_prefix_state() -> dict:
    first = Artifact(
        artifact_id="step_1_artifact_1",
        artifact_uid="plan_v1:step_1:attempt_1:step_1_artifact_1",
        plan_id="plan_v1",
        plan_version=1,
        source_step="step_1",
        status="verified",
    )
    second = Artifact(
        artifact_id="step_2_artifact_1",
        artifact_uid="plan_v1:step_2:attempt_1:step_2_artifact_1",
        plan_id="plan_v1",
        plan_version=1,
        source_step="step_2",
        status="verified",
    )
    plan = PlanState(
        version=1,
        plan_id="plan_v1",
        steps={
            "step_1": StepState(
                step_id="step_1",
                plan_id="plan_v1",
                goal="formalize",
                input="problem",
                expected_output="formalization",
                success_criteria=["formalization is exact"],
                status="completed",
                current_artifact_id=first.artifact_id,
                current_verified_artifact_id=first.artifact_id,
                artifact_ids=[first.artifact_id],
            ),
            "step_2": StepState(
                step_id="step_2",
                plan_id="plan_v1",
                goal="prove the upper bound",
                input="formalization",
                expected_output="upper bound",
                dependencies=["step_1"],
                success_criteria=["bound is proved"],
                status="completed",
                current_artifact_id=second.artifact_id,
                current_verified_artifact_id=second.artifact_id,
                artifact_ids=[second.artifact_id],
            ),
        },
        artifacts={first.artifact_id: first, second.artifact_id: second},
    )
    solve_state = initial_solve_state({"max_replans": 3})
    solve_state.update({
        "problem": "determine the extremal value",
        "plan_state": plan_state_to_dict(plan),
        "replan_requested": True,
        "fact_ledger": {
            first.artifact_id: {
                "fact_id": first.artifact_id,
                "step_id": "step_1",
                "status": "verified",
                "active": True,
            },
            second.artifact_id: {
                "fact_id": second.artifact_id,
                "step_id": "step_2",
                "status": "verified",
                "active": True,
            },
        },
    })
    return {"problem": solve_state["problem"], "solve_state": solve_state}


def test_suffix_replan_remaps_verified_prefix_dependencies_without_self_cycle() -> None:
    state = _verified_prefix_state()
    payload = {
        "steps": [
            {
                "id": "step_1",
                "goal": "construct an extremal example",
                "input": "the verified formalization and upper bound",
                "expected_output": "an explicit construction",
                "dependencies": ["step_1", "step_2"],
                "success_criteria": ["all construction conditions are checked"],
            },
            {
                "id": "step_2",
                "goal": "combine the upper bound and construction",
                "input": "the verified upper bound and new construction",
                "expected_output": "the exact extremal value",
                "dependencies": ["step_1", "step_2"],
                "success_criteria": ["both inequalities are established"],
            },
        ]
    }

    replanned = build_plan_state(payload, state=state)

    assert replanned.version == 2
    assert replanned.steps["step_1"].status == "pending"
    assert replanned.steps["step_2"].status == "pending"
    assert replanned.steps["step_1"].dependencies == []
    assert set(replanned.steps["step_1"].allowed_fact_ids) == {
        "step_1_artifact_1",
        "step_2_artifact_1",
    }
    assert replanned.steps["step_2"].dependencies == ["step_1"]
    assert "step_2_artifact_1" in replanned.steps["step_2"].allowed_fact_ids


def test_real_suffix_replan_protocol_accepts_previous_step_references() -> None:
    raw = """
Step 1: GOAL: Construct an extremal example | INPUT: verified step_1 and step_2 facts | EXPECTED_OUTPUT: an explicit construction | SUCCESS_CRITERIA: all coordinates are checked | DEPENDENCIES: step_1, step_2

Step 2: GOAL: Conclude the exact value | INPUT: the new construction and verified upper bound | EXPECTED_OUTPUT: an exact formula | SUCCESS_CRITERIA: upper and lower bounds coincide | DEPENDENCIES: step_1, step_2
"""
    payload = _parse_plan_payload(raw, mode="replan")
    replanned = build_plan_state(payload, state=_verified_prefix_state())

    assert replanned.steps["step_1"].dependencies == []
    assert replanned.steps["step_2"].dependencies == ["step_1"]


def test_same_local_step_id_never_inherits_completed_status_in_new_plan() -> None:
    state = _verified_prefix_state()
    payload = {
        "strategy": {"name": "fallback_direct_reasoning"},
        "steps": [{
            "id": "step_1",
            "goal": "finish the still-open construction",
            "input": "verified prefix facts",
            "expected_output": "a complete construction",
            "dependencies": [],
            "success_criteria": ["construction is verified"],
        }],
    }

    fallback = build_plan_state(payload, state=state, fallback_used=True)

    assert fallback.steps["step_1"].status == "pending"
    assert fallback.steps["step_1"].current_artifact_id == ""
    assert fallback.steps["step_1"].current_verified_artifact_id == ""


def test_completed_plan_cannot_finalize_while_required_root_is_open() -> None:
    solve_state = initial_solve_state({})
    plan = PlanState(
        version=2,
        plan_id="plan_v2",
        steps={
            "step_1": StepState(step_id="step_1", status="completed"),
        },
    )
    solve_state.update({
        "plan_state": plan_state_to_dict(plan),
        "root_obligations": [{
            "obligation_id": "root_1",
            "goal": "determine the exact value",
            "required": True,
            "status": "open",
        }],
    })

    result = select_step_node(None, {"solve_state": solve_state})

    assert result["solve_state"]["planning_decision"] == "replan"
    assert result["solve_state"]["replan_requested"] is True
    assert result["trace"][0]["content"]["status"] == "plan_completed_root_open"


def test_final_verifier_ignores_superseded_plan_obligations() -> None:
    manager = SolveGraphManager(None, problem="prove a claim")
    graph = manager.record_root_obligations([
        {"obligation_id": "root_1", "goal": "prove the claim", "status": "closed"}
    ])
    manager = SolveGraphManager(graph)
    graph = manager.compile_plan(
        plan_version=1,
        strategy="failed route",
        steps=[StepState(
            step_id="step_1",
            goal="old lemma",
            goal_claim="old lemma",
            status="blocked",
        )],
    )
    manager = SolveGraphManager(graph)
    graph = manager.compile_plan(
        plan_version=2,
        strategy="replacement",
        steps=[StepState(
            step_id="step_1",
            goal="new proof",
            goal_claim="new proof",
            status="completed",
        )],
        previous_plan_version=1,
        parent_plan_id="plan_v1",
        created_from="replan",
    )
    graph["nodes"]["plan_v2:obligation:step_1"]["status"] = "closed"
    plan = PlanState(
        version=2,
        plan_id="plan_v2",
        steps={"step_1": StepState(step_id="step_1", status="completed")},
    )
    result = _deterministic_complete(
        plan,
        {
            "solution_graph": graph,
            "root_obligation_closed": True,
            "root_obligations": [{
                "obligation_id": "root_1",
                "required": True,
                "status": "closed",
            }],
            "P_solving_steps": [{"step_id": "step_1", "result": "proved"}],
            "fact_ledger": {"fact_1": {"status": "verified"}},
        },
    )

    assert not any(
        issue["type"] == "proof_graph_not_closed" for issue in result["issues"]
    )


def test_artifact_graph_identity_is_scoped_after_replan() -> None:
    manager = SolveGraphManager(None)
    graph = manager.add_artifact(
        artifact_id="step_1_artifact_1",
        artifact_uid="plan_v1:step_1:attempt_1:step_1_artifact_1",
        step_id="step_1",
        plan_version=1,
        content="first",
    )
    manager = SolveGraphManager(graph)
    graph = manager.add_artifact(
        artifact_id="step_1_artifact_1",
        artifact_uid="plan_v2:step_1:attempt_1:step_1_artifact_1",
        step_id="step_1",
        plan_version=2,
        content="second",
    )

    artifact_nodes = [
        node for node in graph["nodes"].values()
        if node.get("node_type") == "artifact"
    ]
    assert len(artifact_nodes) == 2
    assert {node["content"] for node in artifact_nodes} == {"first", "second"}


def test_graph_manager_rejects_two_active_frontiers() -> None:
    manager = SolveGraphManager(None)
    graph = manager.compile_plan(
        plan_version=1,
        strategy="test",
        steps=[StepState(step_id="step_1"), StepState(step_id="step_2")],
    )
    manager = SolveGraphManager(graph)
    manager.activate_step(plan_version=1, step_id="step_1")

    try:
        manager.activate_step(plan_version=1, step_id="step_2")
    except SolveGraphInvariantError as exc:
        assert exc.code == "MULTIPLE_ACTIVE_STEPS"
    else:
        raise AssertionError("second active Step should be rejected")


def test_rejected_candidate_artifact_does_not_count_as_graph_progress() -> None:
    manager = SolveGraphManager(None)
    before = manager.signature()
    graph = manager.add_artifact(
        artifact_id="candidate_1",
        artifact_uid="plan_v1:step_1:attempt_1:candidate_1",
        step_id="step_1",
        plan_version=1,
        content="an unverified attempt",
        status="candidate",
    )

    assert SolveGraphManager(graph).signature() == before


def test_plan_bank_tracks_execution_state_for_the_accepted_plan() -> None:
    accepted = plan_state_to_dict(PlanState(
        version=1,
        plan_id="plan_v1",
        steps={"step_1": StepState(step_id="step_1", status="pending")},
    ))
    executed = plan_state_to_dict(PlanState(
        version=1,
        plan_id="plan_v1",
        steps={"step_1": StepState(step_id="step_1", status="completed")},
    ))
    updates = plan_bank_updates(
        {
            "accepted_plan_id": "plan_v1",
            "active_plan_id": "plan_v1",
            "accepted_plan": accepted,
            "active_plan": accepted,
        },
        executed,
    )

    assert updates["accepted_plan"]["steps"]["step_1"]["status"] == "completed"
    assert updates["active_plan"]["steps"]["step_1"]["status"] == "completed"


def test_distinct_failed_claims_in_one_method_family_are_not_overwritten() -> None:
    first = record_failed_strategy(
        [],
        method="cyclic construction",
        hypothesis="shift by one",
        counterexample="n=5",
        step_id="step_4",
    )
    second = record_failed_strategy(
        first,
        method="cyclic construction",
        hypothesis="shift by two",
        counterexample="n=8",
        step_id="step_4",
    )

    assert len(second) == 2
    assert {item["counterexample"] for item in second} == {"n=5", "n=8"}

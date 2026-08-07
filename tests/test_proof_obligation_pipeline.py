from __future__ import annotations

from types import SimpleNamespace

from math_agent.agent_algorithms.openai_math.nodes.commit_step import commit_step_node
from math_agent.agent_algorithms.openai_math.nodes.verify_complete import verify_complete_node
from math_agent.agent_algorithms.openai_math.nodes.verify_step import verify_step_node
from math_agent.agent_algorithms.openai_math.nodes.proof_finalize import proof_finalize_node
from math_agent.agent_algorithms.openai_math.planning.plan_critic import parse_plan_critic_response
from math_agent.agent_algorithms.openai_math.planning.step_planner import parse_step_plan
from math_agent.agent_algorithms.openai_math.reasoning.progress_context import build_executor_context
from math_agent.agent_algorithms.openai_math.state import initial_solve_state
from math_agent.agent_algorithms.openai_math.knowledge_state import record_plan


DIRAC_PLAN = """[[PLAN_BEGIN]]
[[STEP_BEGIN]]
[[STEP_ID_BEGIN]]step_1[[STEP_ID_END]]
[[GOAL_BEGIN]]Establish the endpoint-neighborhood obligation for a longest path[[GOAL_END]]
[[INPUT_BEGIN]]A finite simple graph with minimum degree at least n/2 and a longest path P[[INPUT_END]]
[[EXPECTED_OUTPUT_BEGIN]]a local endpoint-neighborhood lemma[[EXPECTED_OUTPUT_END]]
[[SUCCESS_CRITERIA_BEGIN]]The lemma is stated with its quantifiers and all assumptions needed for later use[[SUCCESS_CRITERIA_END]]
[[DEPENDENCIES_BEGIN]]none[[DEPENDENCIES_END]]
[[GOAL_CLAIM_BEGIN]]For the selected longest path, characterize the allowed positions of neighbors of each endpoint[[GOAL_CLAIM_END]]
[[OBLIGATION_TYPE_BEGIN]]lemma[[OBLIGATION_TYPE_END]]
[[LOCAL_ASSUMPTIONS_BEGIN]]The graph is finite and simple; P is a longest path[[LOCAL_ASSUMPTIONS_END]]
[[BRANCH_ID_BEGIN]]main[[BRANCH_ID_END]]
[[STEP_END]]
[[STEP_BEGIN]]
[[STEP_ID_BEGIN]]step_2[[STEP_ID_END]]
[[GOAL_BEGIN]]Derive the endpoint-neighborhood counting bound from the verified endpoint lemma[[GOAL_END]]
[[INPUT_BEGIN]]The verified result of step_1 and minimum degree at least n/2[[INPUT_END]]
[[EXPECTED_OUTPUT_BEGIN]]a rigorous lower-bound argument[[EXPECTED_OUTPUT_END]]
[[SUCCESS_CRITERIA_BEGIN]]The bound is derived for every permitted graph and preserves the original degree assumptions[[SUCCESS_CRITERIA_END]]
[[DEPENDENCIES_BEGIN]]step_1[[DEPENDENCIES_END]]
[[GOAL_CLAIM_BEGIN]]Use the endpoint lemma to close the counting obligation needed for a spanning cycle[[GOAL_CLAIM_END]]
[[OBLIGATION_TYPE_BEGIN]]bound[[OBLIGATION_TYPE_END]]
[[AVAILABLE_FACT_IDS_BEGIN]]step_1_artifact_1[[AVAILABLE_FACT_IDS_END]]
[[BRANCH_ID_BEGIN]]main[[BRANCH_ID_END]]
[[STEP_END]]
[[STEP_END]]
[[PLAN_END]]
"""


def _agent() -> SimpleNamespace:
    return SimpleNamespace(
        config=SimpleNamespace(
            enable_step_verifier=False,
            enable_final_verifier=False,
        )
    )


def _plan_state() -> dict:
    parsed = parse_step_plan(DIRAC_PLAN, problem="prove a Hamiltonian cycle theorem")
    assert parsed.parse_ok, parsed.parse_error
    assert parsed.steps[0].obligation_type == "lemma"
    assert parsed.steps[1].available_fact_ids == ["step_1_artifact_1"]
    return {
        "version": 1,
        "plan_id": "plan_v1",
        "status": "active",
        "global_goal": "prove a Hamiltonian cycle theorem",
        "steps": {
            f"step_{index}": {
                **step.to_dict(),
                "plan_id": "plan_v1",
                "status": "active" if index == 1 else "pending",
            }
            for index, step in enumerate(parsed.steps, start=1)
        },
        "attempts": {},
        "artifacts": {},
        "current_step_id": "step_1",
        "failure_events": [],
        "replan_count": 0,
    }


def _state() -> dict:
    solve_state = initial_solve_state({"max_reasoning_rounds": 8}, session_id="proof-test")
    solve_state.update(
        {
            "problem": "Let G be a finite simple graph on n vertices with minimum degree at least n/2. Prove that G has a Hamiltonian cycle.",
            "parsed": {"problem_type": "proof", "answer_type": "proof", "target": "a Hamiltonian cycle exists"},
            "planning_enabled": True,
            "plan_state": _plan_state(),
            "plan_version": 1,
            "current_step_id": "step_1",
        }
    )
    solve_state["solution_graph"] = record_plan(
        solve_state["solution_graph"],
        plan_version=1,
        strategy="proof_obligations",
        steps=[
            type("Step", (), item)()
            for item in solve_state["plan_state"]["steps"].values()
        ],
        problem=solve_state["problem"],
    )
    return {"problem": solve_state["problem"], "solve_state": solve_state}


def _complete_step(state: dict, step_id: str, result: str, proof_artifact: dict) -> dict:
    solve_state = state["solve_state"]
    solve_state["current_step_id"] = step_id
    solve_state["plan_state"]["current_step_id"] = step_id
    solve_state["plan_state"]["steps"][step_id]["status"] = "active"
    solve_state["action_request"] = {
        "action": "submit_step_result",
        "step_result": {"step_id": step_id, "result": result, "status": "success"},
        "proof_artifact": proof_artifact,
    }
    committed = commit_step_node(None, state)
    return verify_step_node(_agent(), committed)


def test_proof_obligation_plan_and_fact_chain_reaches_final_readiness() -> None:
    state = _state()
    assert any(
        node.get("node_type") == "proof_obligation"
        for node in state["solve_state"].get("solution_graph", {}).get("nodes", {}).values()
    )
    context = build_executor_context(state)
    current = context["P_current_step"]
    assert current["goal_claim"].startswith("For the selected longest path")
    assert current["obligation_type"] == "lemma"
    assert current["branch_id"] == "main"

    state = _complete_step(
        state,
        "step_1",
        "For every longest path P, the neighbors of each endpoint occur only in the positions forced by maximality.",
        {
            "main_claim": "For every longest path P, endpoint neighbors satisfy the maximality position condition.",
            "obligation_type": "lemma",
            "assumptions": ["G is finite and simple", "P is a longest path"],
            "argument_steps": ["A neighbor outside the permitted positions would extend P."],
            "unresolved_obligations": [],
        },
    )
    assert state["solve_state"]["fact_ledger"]["step_1_artifact_1"]["status"] == "verified"
    fact = state["solve_state"]["fact_ledger"]["step_1_artifact_1"]
    assert fact["statement"].startswith("For every longest path")
    assert fact["fact_type"] == "lemma"
    assert state["solve_state"]["solution_graph"]["nodes"][
        "plan_v1:obligation:step_1"
    ]["status"] == "closed"

    state["solve_state"]["current_step_id"] = "step_2"
    state["solve_state"]["plan_state"]["current_step_id"] = "step_2"
    state = _complete_step(
        state,
        "step_2",
        "The endpoint-neighborhood condition and the minimum-degree bound close the required counting inequality.",
        {
            "main_claim": "The required endpoint counting obligation holds for every permitted graph.",
            "obligation_type": "bound",
            "used_fact_ids": ["step_1_artifact_1"],
            "argument_steps": ["Apply the verified endpoint condition and count distinct eligible neighbors."],
            "unresolved_obligations": [],
        },
    )
    final = verify_complete_node(_agent(), state)
    assert final["solve_state"]["final_submission_ready"] is True
    assert final["solve_state"]["final_verification_status"] == "passed"


def test_nonempty_proof_artifact_is_admitted_with_open_obligation_warning() -> None:
    state = _state()
    state = _complete_step(
        state,
        "step_1",
        "A partial endpoint argument.",
        {
            "main_claim": "A partial endpoint claim.",
            "obligation_type": "lemma",
            "unresolved_obligations": ["Handle the second endpoint and preserve the universal quantifier."],
        },
    )
    assert state["solve_state"]["fact_ledger"]
    assert state["solve_state"]["step_verification_status"] == "passed"
    report = state["solve_state"]["verification_report"]
    assert report["gate"]["warnings"][0]["type"] == "open_proof_obligations"


def test_staged_proof_cannot_finalize_from_unverified_fallback_submission() -> None:
    state = _state()
    state["solve_state"]["proof_submissions"] = [
        {"part_id": 1, "content": "A full-looking but unverified proof."}
    ]
    result = proof_finalize_node(
        SimpleNamespace(config=SimpleNamespace(enable_verifier=False)),
        state,
    )
    assert result["final_response"] == "UNKNOWN"
    assert result["structured_result"]["unresolved_obligations"]


def test_plan_critic_protocol_remains_plan_review_only() -> None:
    review = parse_plan_critic_response(
        "[[PLAN_CRITIC_STATUS_BEGIN]]\naccepted\n[[PLAN_CRITIC_STATUS_END]]\n"
        "[[PLAN_CRITIC_ISSUES_BEGIN]]\n[[PLAN_CRITIC_ISSUES_END]]"
    )
    assert review.status == "accept"
    assert review.issues == []

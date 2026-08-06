from __future__ import annotations

from types import SimpleNamespace

from math_agent.agent_algorithms.openai_math.nodes.commit_step import commit_step_node
from math_agent.agent_algorithms.openai_math.nodes.finalize import finalize_answer_node
from math_agent.agent_algorithms.openai_math.nodes.verify_step import verify_step_node
from math_agent.agent_algorithms.openai_math.planning.models import StepState, empty_plan_state
from math_agent.agent_algorithms.openai_math.reasoning.progress_context import build_executor_context
from math_agent.agent_algorithms.openai_math.state import initial_solve_state
from math_agent.schemas.model_response_adapter import ModelResponse


class _PanelAgent:
    class _Config:
        enable_step_verifier = True
        enable_adversarial_verifier = True
        enable_verification_arbitrator = False
        positive_reviewer_max_tokens = 256
        adversarial_checker_max_tokens = 256
        verification_arbitrator_max_tokens = 256

    config = _Config()

    def openai_positive_reviewer_agent(self, prompt, **kwargs):
        del prompt, kwargs
        return ModelResponse(
            content=(
                "[[REVIEW_STATUS_BEGIN]]incomplete[[REVIEW_STATUS_END]]\n"
                "[[REVIEW_REASON_TYPE_BEGIN]]missing_justification[[REVIEW_REASON_TYPE_END]]\n"
                "[[CLAIM_REVIEWS_BEGIN]]\n"
                "c1 | passed | first local identity is established\n"
                "c2 | incomplete | optimality argument is still missing\n"
                "[[CLAIM_REVIEWS_END]]"
            ),
            finish_reason="stop",
        )

    def openai_adversarial_checker_agent(self, prompt, **kwargs):
        del prompt, kwargs
        return ModelResponse(
            content="[[REVIEW_STATUS_BEGIN]]no_flaw[[REVIEW_STATUS_END]]",
            finish_reason="stop",
        )


def _state() -> dict:
    solve_state = initial_solve_state({"max_reasoning_rounds": 4}, session_id="reliability")
    plan = empty_plan_state("close the local obligation")
    plan.update(
        {
            "version": 1,
            "plan_id": "plan_v1",
            "status": "active",
            "steps": {
                "step_1": StepState(
                    step_id="step_1",
                    plan_id="plan_v1",
                    goal="Establish the local obligation",
                    input="Original conditions",
                    success_criteria=["Both claims are justified"],
                    status="active",
                ).__dict__
            },
            "current_step_id": "step_1",
        }
    )
    solve_state.update(
        {
            "problem": "Prove the local obligation.",
            "parsed": {"problem_type": "proof", "target": "the obligation"},
            "planning_enabled": True,
            "plan_state": plan,
            "plan_version": 1,
            "current_step_id": "step_1",
            "policy_artifact": {
                "conclusions": [
                    {
                        "content": "C1 and C2 are the local conclusions.",
                        "claims": [
                            {"claim_id": "c1", "statement": "C1 is established."},
                            {"claim_id": "c2", "statement": "C2 still needs justification."},
                        ],
                    }
                ]
            },
            "action_request": {
                "action": "submit_step_result",
                "step_result": {
                    "step_id": "step_1",
                    "result": "C1 and C2 are the local conclusions.",
                    "status": "success",
                },
            },
        }
    )
    return {"problem": solve_state["problem"], "solve_state": solve_state}


def test_partial_claim_review_commits_only_the_verified_claim() -> None:
    committed = commit_step_node(None, _state())
    result = verify_step_node(_PanelAgent(), committed)
    solve_state = result["solve_state"]

    assert solve_state["step_verification_status"] == "incomplete"
    assert list(solve_state["fact_ledger"]) == ["step_1_artifact_1:c1"]
    fact = solve_state["fact_ledger"]["step_1_artifact_1:c1"]
    assert fact["status"] == "verified"
    assert fact["trust_status"] == "verified"
    assert fact["usable_as_premise"] is True
    claims = solve_state["plan_state"]["artifacts"]["step_1_artifact_1"]["claims"]
    assert {item["claim_id"]: item["status"] for item in claims} == {
        "c1": "verified",
        "c2": "incomplete",
    }
    assert solve_state["plan_state"]["steps"]["step_1"]["status"] == "pending"
    assert solve_state["step_failure_counters"]["step_1"]["incomplete_count"] == 1
    assert solve_state["step_failure_counters"]["step_1"]["route_failure_count"] == 0


def test_working_memory_exposes_trust_status_and_not_global_facts() -> None:
    state = _state()
    state["solve_state"]["working_memory"] = {
        "established_in_step": [{"id": "T1", "statement": "x=2"}],
        "hypothesis": [{"id": "H1", "statement": "perhaps y=3"}],
        "failed_attempt": [{"id": "F1", "statement": "the first route failed"}],
    }
    context = build_executor_context(state)
    items = {item["id"]: item for item in context["W_working_memory"]["items"]}

    assert items["T1"]["usable_as_premise"] is True
    assert items["H1"]["usable_as_premise"] is False
    assert items["F1"]["usable_as_premise"] is False
    assert context["K_known_conditions"]["items"] == []


def test_unknown_final_answer_clears_submission_readiness() -> None:
    solve_state = initial_solve_state({"max_reasoning_rounds": 1}, session_id="unknown")
    solve_state.update(
        {
            "verification_status": "passed",
            "final_verification_status": "passed",
            "final_submission_ready": True,
        }
    )
    agent = SimpleNamespace(
        config=SimpleNamespace(enable_answer_formatter=False, enable_verifier=False)
    )

    result = finalize_answer_node(
        agent,
        {"problem": "No answer candidate remains.", "solve_state": solve_state},
    )

    assert result["final_response"] == "UNKNOWN"
    assert result["solve_state"]["verification_status"] == "answer_unavailable"
    assert result["solve_state"]["final_verification_status"] == "answer_unavailable"
    assert result["solve_state"]["final_submission_ready"] is False
    assert result["trace"][0]["event_type"] == "answer_unavailable"

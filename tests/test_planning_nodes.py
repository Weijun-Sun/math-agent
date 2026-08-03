from __future__ import annotations

from types import SimpleNamespace

from math_agent.agent_algorithms.openai_math.nodes.integrate import integrate_node
from math_agent.agent_algorithms.openai_math.nodes.commit_step import commit_step_node
from math_agent.agent_algorithms.openai_math.nodes.plan import (
    build_plan_state,
    plan_node,
)
from math_agent.agent_algorithms.openai_math.nodes.proof_reason import after_proof_reason
from math_agent.agent_algorithms.openai_math.nodes.reason import after_reason, reason_node
from math_agent.agent_algorithms.openai_math.nodes.select_step import select_step_node
from math_agent.agent_algorithms.openai_math.nodes.verify_step import (
    after_step_verification,
    verify_step_node,
)
from math_agent.agent_algorithms.openai_math.planning.models import (
    Artifact,
    StepState,
    empty_plan_state,
)
from math_agent.schemas.model_response_adapter import ModelResponse, ModelToolCall
from math_agent.agent_algorithms.openai_math.state import initial_solve_state
from math_agent.agent_algorithms.openai_math.workflows.general import _after_select_step as general_after_select_step
from math_agent.agent_algorithms.openai_math.workflows.proof import _after_select_step as proof_after_select_step


class _PlannerAgent:
    class _Config:
        planner_temperature = 0.0
        planner_max_tokens = 512

    config = _Config()

    def __init__(self, content: str):
        self.content = content

    def openai_planner_llm(self, prompt: str, **kwargs):
        assert "context_type" in prompt
        return SimpleNamespace(content=self.content)


def _state() -> dict:
    solve_state = initial_solve_state(
        {
            "max_reasoning_rounds": 3,
        },
        session_id="test",
    )
    solve_state.update(
        {
            "problem": "Prove the claim.",
            "parsed": {
                "problem_type": "proof",
                "target": "prove the claim",
                "answer_type": "proof",
            },
            "route": {
                "methods": ["direct_reasoning"],
                "skill_review_required": False,
            },
        }
    )
    return {
        "problem": "Prove the claim.",
        "solve_state": solve_state,
    }


def test_plan_node_commits_valid_plan() -> None:
    response = """
    {
      "global_goal": "prove the claim",
      "strategy": {
        "name": "direct_proof",
        "confidence": 0.8,
        "fallback_hints": ["contradiction"],
        "failure_conditions": ["a required premise is false"]
      },
      "steps": [
        {
          "id": "s1",
          "goal": "establish the premises",
          "dependencies": [],
          "success_criteria": ["all premises are explicit"]
        },
        {
          "id": "s2",
          "goal": "derive the conclusion",
          "dependencies": ["s1"],
          "success_criteria": ["the target statement follows"]
        }
      ]
    }
    """
    result = plan_node(_PlannerAgent(response), _state())
    plan = result["solve_state"]["plan_state"]

    assert plan["version"] == 1
    assert plan["strategy"]["name"] == "direct_proof"
    assert list(plan["steps"]) == ["s1", "s2"]
    assert result["trace"][0]["event_type"] == "plan_created"


def test_invalid_dependency_cycle_is_rejected() -> None:
    payload = {
        "global_goal": "prove",
        "steps": [
            {"id": "s1", "goal": "a", "dependencies": ["s2"], "success_criteria": ["a"]},
            {"id": "s2", "goal": "b", "dependencies": ["s1"], "success_criteria": ["b"]},
        ],
    }

    try:
        build_plan_state(payload, state=_state())
    except ValueError as exc:
        assert "cycle" in str(exc)
    else:
        raise AssertionError("cyclic plan should be rejected")


def test_selector_follows_dependency_order() -> None:
    state = _state()
    plan = empty_plan_state("prove")
    plan["steps"] = {
        "s1": StepState(
            step_id="s1",
            goal="first",
            success_criteria=["first complete"],
        ).__dict__,
        "s2": StepState(
            step_id="s2",
            goal="second",
            dependencies=["s1"],
            success_criteria=["second complete"],
        ).__dict__,
    }
    state["solve_state"]["plan_state"] = plan

    first = select_step_node(None, state)
    first_state = first["solve_state"]
    assert first_state["current_step_id"] == "s1"
    assert first_state["planning_decision"] == "execute_step"

    first_state["plan_state"]["steps"]["s1"]["status"] = "completed"
    second = select_step_node(None, {"solve_state": first_state})
    assert second["solve_state"]["current_step_id"] == "s2"


def test_plan_node_falls_back_to_one_step_on_invalid_model_output() -> None:
    result = plan_node(_PlannerAgent("not json"), _state())
    plan = result["solve_state"]["plan_state"]

    assert result["trace"][0]["content"]["fallback_used"] is True
    assert list(plan["steps"]) == ["s1"]
    assert plan["strategy"]["status"] == "fallback"


def _staged_state() -> dict:
    state = _state()
    plan = empty_plan_state("prove the claim")
    plan["version"] = 1
    plan["steps"] = {
        "s1": StepState(
            step_id="s1",
            goal="establish the premise",
            success_criteria=["premise is explicit"],
            status="active",
        ).__dict__,
        "s2": StepState(
            step_id="s2",
            goal="derive the conclusion",
            dependencies=["s1"],
            success_criteria=["claim follows"],
        ).__dict__,
    }
    solve_state = state["solve_state"]
    solve_state.update(
        {
            "planning_enabled": True,
            "plan_state": plan,
            "current_step_id": "s1",
            "active_tools": ["solve_local_goal"],
            "policy_action": "submit_answer",
            "policy_artifact": {
                "action": "submit_answer",
                "conclusions": [
                    {
                        "conclusion_id": "c1",
                        "part_id": 1,
                        "role": "logical",
                        "conclusion_type": "logical",
                        "content": "The premise holds.",
                        "tool_ids": [],
                    }
                ],
            },
        }
    )
    return state


def test_step_commit_records_candidate_and_selects_next_step() -> None:
    committed = commit_step_node(None, _staged_state())
    solve_state = committed["solve_state"]
    plan = solve_state["plan_state"]

    assert plan["steps"]["s1"]["status"] == "verifying"
    assert plan["steps"]["s1"]["artifact_ids"] == ["s1_artifact_1"]
    assert plan["artifacts"]["s1_artifact_1"]["status"] == "candidate"
    assert solve_state["current_step_id"] == ""

    verified = verify_step_node(
        SimpleNamespace(config=SimpleNamespace(enable_step_verifier=False)),
        committed,
    )
    assert verified["solve_state"]["step_verification_status"] == "passed"
    assert verified["solve_state"]["plan_state"]["steps"]["s1"]["status"] == "completed"
    assert verified["solve_state"]["plan_state"]["artifacts"]["s1_artifact_1"]["status"] == "verified"

    selected = select_step_node(None, verified)
    assert selected["solve_state"]["current_step_id"] == "s2"
    assert selected["solve_state"]["planning_decision"] == "execute_step"


def test_step_verification_failure_records_ledger_and_requests_replan() -> None:
    state = _staged_state()
    state["solve_state"]["policy_artifact"]["conclusions"][0]["tool_ids"] = ["missing_tool"]
    committed = commit_step_node(None, state)
    agent = SimpleNamespace(
        config=SimpleNamespace(
            enable_step_verifier=False,
            enable_fallback_reason=False,
            max_fallback_calls=0,
        )
    )

    result = verify_step_node(agent, committed)
    solve_state = result["solve_state"]

    assert solve_state["step_verification_status"] == "failed"
    assert solve_state["replan_requested"] is True
    assert solve_state["failure_ledger"][0]["step_id"] == "s1"
    assert solve_state["plan_state"]["steps"]["s1"]["status"] == "pending"
    assert solve_state["plan_state"]["artifacts"]["s1_artifact_1"]["status"] == "rejected"
    assert after_step_verification(agent, result) == "plan"


def test_integrator_collects_verified_artifacts_into_final_candidates() -> None:
    state = _staged_state()
    plan = empty_plan_state("prove the claim")
    plan["version"] = 2
    plan["steps"] = {
        "s1": StepState(
            step_id="s1",
            goal="establish the premise",
            status="completed",
            success_criteria=["premise is explicit"],
        ).__dict__,
    }
    plan["artifacts"] = {
        "a1": Artifact(
            artifact_id="a1",
            artifact_type="logical",
            content="The premise holds.",
            source_step="s1",
            status="verified",
            evidence_ids=["tool_001"],
            depends_on_steps=[],
            plan_version=2,
            verification={"part_id": 1, "statement": "Premise"},
        ).__dict__,
    }
    state["solve_state"].update(
        {
            "planning_enabled": True,
            "plan_state": plan,
        }
    )

    result = integrate_node(None, state)
    solve_state = result["solve_state"]

    assert solve_state["planning_decision"] == "integrated"
    assert solve_state["verified_conclusions"]["a1"]["status"] == "verified"
    assert solve_state["compiled_candidates"][0]["source"] == "integrator"
    assert solve_state["proof_submissions"][0]["statement"] == "Premise"
    assert result["trace"][0]["event_type"] == "integration_completed"


def test_failed_step_replans_with_new_version_and_failure_context() -> None:
    state = _staged_state()
    state["solve_state"]["policy_artifact"]["conclusions"][0]["tool_ids"] = ["missing_tool"]
    committed = commit_step_node(None, state)
    failed = verify_step_node(
        SimpleNamespace(config=SimpleNamespace(enable_step_verifier=False)),
        committed,
    )
    response = """
    {
      "global_goal": "prove the claim",
      "strategy": {
        "name": "repair_with_explicit_premise",
        "confidence": 0.6,
        "fallback_hints": ["contradiction"],
        "failure_conditions": ["premise remains unsupported"]
      },
      "steps": [
        {
          "id": "s1",
          "goal": "re-establish the premise with valid evidence",
          "dependencies": [],
          "success_criteria": ["the premise is supported"]
        },
        {
          "id": "s2",
          "goal": "derive the conclusion",
          "dependencies": ["s1"],
          "success_criteria": ["the target follows"]
        }
      ]
    }
    """
    replanned = plan_node(_PlannerAgent(response), failed)
    solve_state = replanned["solve_state"]

    assert solve_state["plan_state"]["version"] == 2
    assert solve_state["plan_state"]["strategy"]["name"] == "repair_with_explicit_premise"
    assert solve_state["failure_ledger"]
    assert "s1_artifact_1" not in solve_state["plan_state"]["artifacts"]
    assert solve_state["replan_requested"] is False


class _RejectingStepVerifier:
    class _Config:
        enable_step_verifier = True
        step_verifier_temperature = 0.0
        step_verifier_max_tokens = 512

    config = _Config()

    def openai_step_verifier_agent(self, prompt, **kwargs):
        assert '"context_type": "verifier"' in prompt
        return ModelResponse(
            content='{"valid": false, "issues": [{"type": "incomplete", "message": "missing criterion"}], "repair_hint": "add the missing derivation"}',
            finish_reason="stop",
        )


def test_step_verifier_model_rejection_triggers_replan() -> None:
    committed = commit_step_node(None, _staged_state())
    result = verify_step_node(_RejectingStepVerifier(), committed)

    assert result["solve_state"]["step_verification_status"] == "failed"
    assert result["solve_state"]["repair_hint"] == "add the missing derivation"
    assert result["trace"][0]["event_type"] == "step_verification_failed"


def test_submit_answer_routes_to_step_commit_while_step_is_active() -> None:
    state = _staged_state()
    agent = SimpleNamespace(
        config=SimpleNamespace(
            max_reasoning_rounds=5,
            enable_fallback_reason=False,
            max_fallback_calls=0,
        )
    )
    assert after_reason(agent, state) == "commit_step"


def test_staged_workflow_selectors_route_to_integrator() -> None:
    state = _staged_state()
    state["solve_state"]["planning_enabled"] = True
    state["solve_state"]["planning_decision"] = "integrate"

    assert general_after_select_step(state) == "integrator"
    assert proof_after_select_step(state) == "integrator"


def test_proof_reason_finalize_path_follows_integrating_state() -> None:
    agent = SimpleNamespace(
        config=SimpleNamespace(
            enable_verifier=True,
            max_reasoning_rounds=5,
            max_fallback_calls=0,
        )
    )
    state = _staged_state()
    state["solve_state"].update(
        {
            "planning_enabled": True,
            "planning_decision": "integrate",
            "current_step_id": "",
            "policy_action": "submit_answer",
        }
    )

    assert after_proof_reason(agent, state) == "proof_finalize"


class _ReasonAgent:
    class _Config:
        policy_temperature = 0.0
        reason_max_tokens = 512
        enable_dynamic_tools = False
        max_reasoning_rounds = 5

    config = _Config()

    class _Dispatcher:
        def available_tool_names(self):
            return []

        def has_available_tool(self, name):
            return False

        def openai_tools_for_names(self, names):
            return []

    tool_dispatcher = _Dispatcher()

    def __init__(self):
        self.step_prompt = ""
        self.step_calls = 0

    def openai_step_reason_llm(self, prompt, **kwargs):
        self.step_prompt = prompt
        self.step_calls += 1
        return ModelResponse(
            tool_calls=[
                ModelToolCall(
                    call_id="submit_1",
                    name="submit_answer",
                    parsed_arguments={"final_answer": "The premise holds."},
                )
            ]
        )

    def openai_reason_llm(self, prompt, **kwargs):
        raise AssertionError("staged reasoning should use the step model")


def test_staged_reasoning_uses_executor_context_and_step_model() -> None:
    agent = _ReasonAgent()
    state = _staged_state()
    result = reason_node(agent, state)

    assert agent.step_calls == 1
    assert '"context_type": "executor"' in agent.step_prompt
    assert result["solve_state"]["policy_action"] == "submit_answer"
    assert after_reason(agent, result) == "commit_step"

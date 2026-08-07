from __future__ import annotations

from types import SimpleNamespace

from math_agent.agent_algorithms.openai_math.nodes.integrate import integrate_node
from math_agent.agent_algorithms.openai_math.nodes.finalize import finalize_answer_node
from math_agent.agent_algorithms.openai_math.nodes.format_answer import format_answer_node
from math_agent.agent_algorithms.openai_math.nodes.commit_step import commit_step_node
from math_agent.agent_algorithms.openai_math.nodes.plan import (
    build_plan_state,
    plan_node,
)
from math_agent.agent_algorithms.openai_math.nodes.proof_reason import (
    _response_artifact as proof_response_artifact,
    after_proof_reason,
)
from math_agent.agent_algorithms.openai_math.nodes.reason import after_reason, reason_node
from math_agent.agent_algorithms.openai_math.nodes.recover import after_recover
from math_agent.agent_algorithms.openai_math.nodes.select_step import select_step_node
from math_agent.agent_algorithms.openai_math.nodes.verify_step import (
    _counterexample_key,
    _extract_counterexample,
    after_step_verification,
    verify_step_node,
)
from math_agent.agent_algorithms.openai_math.reasoning import progress_context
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


class _CriticProtocolAgent(_PlannerAgent):
    class _Config(_PlannerAgent._Config):
        enable_plan_critic = True
        planner_max_attempts = 2
        plan_critic_temperature = 0.0
        plan_critic_max_tokens = 2048
        plan_critic_thinking_mode = False

    config = _Config()

    def __init__(self, content: str, critic_responses: list[str]):
        super().__init__(content)
        self.critic_responses = list(critic_responses)
        self.planner_calls = 0
        self.critic_calls = 0
        self.critic_kwargs: list[dict] = []

    def openai_planner_llm(self, prompt: str, **kwargs):
        self.planner_calls += 1
        return SimpleNamespace(content=self.content)

    def openai_plan_critic_llm(self, prompt: str, **kwargs):
        self.critic_calls += 1
        self.critic_kwargs.append(dict(kwargs))
        return SimpleNamespace(content=self.critic_responses.pop(0))


def _valid_two_step_plan_response() -> str:
    return """
    [[PLAN_BEGIN]]
    [[STEP_BEGIN]]
    [[STEP_ID_BEGIN]]step_1[[STEP_ID_END]]
    [[GOAL_BEGIN]]Establish the premises[[GOAL_END]]
    [[INPUT_BEGIN]]the explicit premises of the claim[[INPUT_END]]
    [[EXPECTED_OUTPUT_BEGIN]]a proof or exact mathematical expression[[EXPECTED_OUTPUT_END]][[SUCCESS_CRITERIA_BEGIN]]all required premises are stated as conditions[[SUCCESS_CRITERIA_END]]
    [[DEPENDENCIES_BEGIN]]none[[DEPENDENCIES_END]]
    [[STEP_END]]
    [[STEP_BEGIN]]
    [[STEP_ID_BEGIN]]step_2[[STEP_ID_END]]
    [[GOAL_BEGIN]]Derive the conclusion[[GOAL_END]]
    [[INPUT_BEGIN]]the premises recorded in step_1[[INPUT_END]]
    [[EXPECTED_OUTPUT_BEGIN]]a proof or exact mathematical expression[[EXPECTED_OUTPUT_END]][[SUCCESS_CRITERIA_BEGIN]]the target statement is established from accepted premises[[SUCCESS_CRITERIA_END]]
    [[DEPENDENCIES_BEGIN]]step_1[[DEPENDENCIES_END]]
    [[STEP_END]]
    [[PLAN_END]]
    """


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
    [[PLAN_BEGIN]]
    [[STEP_BEGIN]]
    [[STEP_ID_BEGIN]]step_1[[STEP_ID_END]]
    [[GOAL_BEGIN]]Establish the premises[[GOAL_END]]
    [[INPUT_BEGIN]]the explicit premises of the claim[[INPUT_END]]
    [[EXPECTED_OUTPUT_BEGIN]]a proof or exact mathematical expression[[EXPECTED_OUTPUT_END]][[SUCCESS_CRITERIA_BEGIN]]all required premises are stated as conditions[[SUCCESS_CRITERIA_END]]
    [[DEPENDENCIES_BEGIN]]none[[DEPENDENCIES_END]]
    [[STEP_END]]
    [[STEP_BEGIN]]
    [[STEP_ID_BEGIN]]step_2[[STEP_ID_END]]
    [[GOAL_BEGIN]]Derive the conclusion[[GOAL_END]]
    [[INPUT_BEGIN]]the premises recorded in step_1[[INPUT_END]]
    [[EXPECTED_OUTPUT_BEGIN]]a proof or exact mathematical expression[[EXPECTED_OUTPUT_END]][[SUCCESS_CRITERIA_BEGIN]]the target statement is established from accepted premises[[SUCCESS_CRITERIA_END]]
    [[DEPENDENCIES_BEGIN]]step_1[[DEPENDENCIES_END]]
    [[STEP_END]]
    [[PLAN_END]]
    """
    result = plan_node(_PlannerAgent(response), _state())
    plan = result["solve_state"]["plan_state"]

    assert plan["version"] == 1
    assert plan["strategy"]["name"] == "strict_step_plan"
    assert list(plan["steps"]) == ["step_1", "step_2"]
    assert result["trace"][0]["event_type"] == "plan_created"


def test_critic_protocol_failure_repairs_critic_without_regenerating_plan() -> None:
    agent = _CriticProtocolAgent(
        _valid_two_step_plan_response(),
        [
            (
                "[[PLAN_CRITIC_STATUS_BEGIN]]accept"
                "[[PLAN_CRITIC_STATUS_BEGIN]]\n"
                "[[PLAN_CRITIC_ISSUES_BEGIN]]none[[PLAN_CRITIC_ISSUES_END]]"
            ),
            (
                "[[PLAN_CRITIC_STATUS_BEGIN]]accept[[PLAN_CRITIC_STATUS_END]]\n"
                "[[PLAN_CRITIC_ISSUES_BEGIN]]none[[PLAN_CRITIC_ISSUES_END]]"
            ),
        ],
    )

    result = plan_node(agent, _state())
    plan = result["solve_state"]["plan_state"]

    assert list(plan["steps"]) == ["step_1", "step_2"]
    assert agent.planner_calls == 1
    assert agent.critic_calls == 2
    assert agent.critic_kwargs[1]["max_tokens"] == 512
    assert agent.critic_kwargs[1]["thinking_mode"] is False
    assert result["solve_state"]["accepted_plan"]["steps"]


def test_critic_protocol_failure_twice_keeps_candidate_plan_provisional() -> None:
    agent = _CriticProtocolAgent(
        _valid_two_step_plan_response(),
        ["missing markers", "still missing markers"],
    )

    result = plan_node(agent, _state())
    solve_state = result["solve_state"]

    assert list(solve_state["plan_state"]["steps"]) == ["step_1", "step_2"]
    assert solve_state["planning_enabled"] is True
    assert solve_state["plan_status"] == "success"
    assert solve_state["plan_state"]["strategy"]["name"] == "strict_step_plan"
    assert solve_state["planning_diagnostics"]["critic_reviews"][0]["status"] == "deferred"
    assert "critic_markers_missing" in solve_state["planning_diagnostics"]["parse_error"]
    assert agent.planner_calls == 1
    assert agent.critic_calls == 2


def test_invalid_dependency_cycle_is_rejected() -> None:
    payload = {
        "global_goal": "prove",
        "steps": [
            {"id": "step_1", "goal": "a", "input": "x", "expected_output": "a proof", "dependencies": ["step_2"], "success_criteria": ["a"]},
            {"id": "step_2", "goal": "b", "input": "a", "expected_output": "a proof", "dependencies": ["step_1"], "success_criteria": ["b"]},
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
    assert list(plan["steps"]) == ["step_1"]
    assert plan["strategy"]["status"] == "fallback"


def test_plan_accepts_scalar_success_criteria_from_model() -> None:
    payload = {
        "global_goal": "compute the answer",
        "steps": [
            {
                "id": "step_1",
                "goal": "derive the invariant",
                "input": "the stated conditions",
                "expected_output": "an invariant statement",
                "dependencies": [],
                "success_criteria": "the invariant is explicit",
            },
            {
                "id": "step_2",
                "goal": "use the invariant",
                "input": "the invariant from step_1",
                "expected_output": "a proof",
                "dependencies": "step_1",
                "success_criteria": "the target follows",
            },
        ],
    }

    plan = build_plan_state(payload, state=_state())

    assert list(plan.steps) == ["step_1", "step_2"]
    assert plan.steps["step_1"].success_criteria == ["the invariant is explicit"]
    assert plan.steps["step_2"].dependencies == ["step_1"]


def test_transient_model_timeout_retries_without_using_math_round() -> None:
    agent = SimpleNamespace(
        config=SimpleNamespace(
            max_model_request_failures=2,
            enable_fallback_reason=False,
            max_fallback_calls=0,
        )
    )
    state = {
        "solve_state": {
            "policy_action": "stop",
            "action_request_error": {"error_code": "PROTOCOL_PARSE_ERROR"},
            "model_request_error": "APITimeoutError: Request timed out.",
            "model_request_failures": 1,
            "max_model_request_failures": 2,
            "max_reasoning_rounds": 4,
            "used_reasoning_rounds": 0,
            "current_step_id": "s1",
            "planning_enabled": True,
            "remaining_budget": {},
        }
    }

    assert after_reason(agent, state) == "reason"

    state["solve_state"]["model_request_failures"] = 2
    assert after_reason(agent, state) == "finalize"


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

    first_result = verify_step_node(agent, committed)
    first_state = first_result["solve_state"]

    assert first_state["step_verification_status"] == "rejected"
    assert first_state["verification_report"]["reason_type"] == "insufficient_information"
    assert first_state["verification_report"]["recovery_action"] == "retry_current_step_then_replan_if_repeated"
    assert first_state["replan_requested"] is False
    assert first_state["step_verification_failures"]["s1"] == 1
    assert after_step_verification(agent, first_result) == "select_step"

    retry_selected = select_step_node(None, first_result)
    retry_committed = commit_step_node(None, retry_selected)
    second_result = verify_step_node(agent, retry_committed)
    solve_state = second_result["solve_state"]

    assert solve_state["step_verification_status"] == "blocked"
    assert solve_state["replan_requested"] is True
    assert solve_state["step_verification_failures"]["s1"] == 2
    assert solve_state["failure_ledger"][0]["step_id"] == "s1"
    assert solve_state["failure_ledger"][0]["reason_type"] == "insufficient_information"
    assert solve_state["plan_state"]["steps"]["s1"]["status"] == "blocked"
    assert solve_state["plan_state"]["artifacts"]["s1_artifact_1"]["status"] == "rejected"
    assert after_step_verification(agent, second_result) == "plan"


def test_concrete_wrong_claim_example_is_recorded_as_counterexample() -> None:
    text = (
        "The construction fails for n=5: c_0=c_2=3, so the third "
        "coordinates are not distinct."
    )
    extracted = _extract_counterexample(
        [{"type": "review_issue", "message": text}],
        reason_type="wrong_claim",
    )

    assert extracted == text
    assert "n=5" in _counterexample_key(extracted).replace(" ", "")


def test_deterministic_counterexample_blocks_fact_admission() -> None:
    state = _staged_state()
    state["solve_state"]["problem"] = r"""
    For any integer n >= 2, let N(n) be the maximal number of triples
    (a_{i}, b_{i}, c_{i}) of nonnegative integers satisfying
    a_{i}+b_{i}+c_{i}=n and, for i != j,
    a_{i}\neq a_{j}, b_{i}\neq b_{j}, c_{i}\neq c_{j}.
    """
    state["solve_state"]["policy_artifact"]["conclusions"][0]["content"] = (
        r"N(n) \leq \left\lfloor\frac{n+2}{2}\right\rfloor."
    )

    result = verify_step_node(
        SimpleNamespace(
            config=SimpleNamespace(
                enable_step_verifier=False,
                enable_working_fact_mode=True,
            )
        ),
        commit_step_node(None, state),
    )
    solve_state = result["solve_state"]

    assert solve_state["step_verification_status"] == "rejected"
    assert solve_state["verification_report"]["reason_type"] == "wrong_claim"
    assert solve_state["fact_ledger"] == {}
    assert solve_state["failure_ledger"][0]["issues"][0]["type"] == (
        "deterministic_counterexample"
    )
    assert solve_state["failed_strategy_ledger"][0]["status"] == "falsified"
    assert "n=3" in solve_state["failed_strategy_ledger"][0]["counterexample"]


def test_legacy_working_fact_switch_cannot_reenable_llm_review() -> None:
    class _WorkingFactAgent:
        config = SimpleNamespace(
            enable_step_verifier=True,
            enable_working_fact_mode=True,
            max_step_conflict_arbitrations=1,
        )

        def openai_step_verifier_agent(self, *args, **kwargs):
            raise AssertionError("working-fact mode must not call the LLM reviewer")

    result = verify_step_node(_WorkingFactAgent(), commit_step_node(None, _staged_state()))
    solve_state = result["solve_state"]

    assert solve_state["step_verification_status"] == "passed"
    assert solve_state["plan_state"]["steps"]["s1"]["status"] == "completed"
    assert solve_state["fact_ledger"]
    assert solve_state["working_fact_ledger"] == {}

    selected = select_step_node(None, result)
    context = progress_context.build_executor_context(selected, step_id="s2")
    known = context["K_known_conditions"]["items"]
    assert known[0]["trust_status"] == "verified"
    assert known[0]["usable_as_premise"] is True


def test_final_verified_plan_routes_to_final_submission_reasoning() -> None:
    state = _staged_state()
    plan = state["solve_state"]["plan_state"]
    for step in plan["steps"].values():
        step["status"] = "completed"
    state["solve_state"].update(
        {
            "step_verification_status": "passed",
        }
    )
    agent = SimpleNamespace(config=SimpleNamespace(enable_fallback_reason=False))

    assert after_step_verification(agent, state) == "verify_complete"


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
    [[PLAN_BEGIN]]
    [[STEP_BEGIN]]
    [[STEP_ID_BEGIN]]step_1[[STEP_ID_END]]
    [[GOAL_BEGIN]]Re-establish the premise with valid evidence[[GOAL_END]]
    [[INPUT_BEGIN]]the unsupported premise and the original claim[[INPUT_END]]
    [[EXPECTED_OUTPUT_BEGIN]]a proof or exact mathematical expression[[EXPECTED_OUTPUT_END]][[SUCCESS_CRITERIA_BEGIN]]the premise is established with valid support[[SUCCESS_CRITERIA_END]]
    [[DEPENDENCIES_BEGIN]]none[[DEPENDENCIES_END]]
    [[STEP_END]]
    [[STEP_BEGIN]]
    [[STEP_ID_BEGIN]]step_2[[STEP_ID_END]]
    [[GOAL_BEGIN]]Derive the conclusion[[GOAL_END]]
    [[INPUT_BEGIN]]the supported premise from step_1[[INPUT_END]]
    [[EXPECTED_OUTPUT_BEGIN]]a proof or exact mathematical expression[[EXPECTED_OUTPUT_END]][[SUCCESS_CRITERIA_BEGIN]]the target is established from the supported premise[[SUCCESS_CRITERIA_END]]
    [[DEPENDENCIES_BEGIN]]step_1[[DEPENDENCIES_END]]
    [[STEP_END]]
    [[PLAN_END]]
    """
    replanned = plan_node(_PlannerAgent(response), failed)
    solve_state = replanned["solve_state"]

    assert solve_state["plan_state"]["version"] == 2
    assert solve_state["plan_state"]["strategy"]["name"] == "strict_step_plan"
    assert solve_state["failure_ledger"]
    assert "s1_artifact_1" not in solve_state["plan_state"]["artifacts"]
    assert solve_state["replan_requested"] is False


class _ReviewerMustNotRun:
    class _Config:
        enable_step_verifier = True
        enable_adversarial_verifier = True
        enable_verification_arbitrator = False
        step_verifier_temperature = 0.0
        step_verifier_max_tokens = 512
        positive_reviewer_max_tokens = 512
        adversarial_checker_max_tokens = 512

    config = _Config()

    def openai_step_verifier_agent(self, prompt, **kwargs):
        raise AssertionError("step result admission must not call an LLM reviewer")

    def openai_adversarial_checker_agent(self, prompt, **kwargs):
        raise AssertionError("step result admission must not call an LLM reviewer")


def test_step_gate_does_not_call_configured_llm_reviewers() -> None:
    committed = commit_step_node(None, _staged_state())
    result = verify_step_node(_ReviewerMustNotRun(), committed)

    assert result["solve_state"]["step_verification_status"] == "passed"
    assert result["solve_state"]["fact_ledger"]
    assert result["trace"][0]["event_type"] == "step_verification_passed"


def test_terminal_step_passes_without_calling_llm_reviewer() -> None:
    state = _staged_state()
    plan = state["solve_state"]["plan_state"]
    plan["steps"] = {"s1": plan["steps"]["s1"]}
    plan["steps"]["s1"]["goal"] = "Determine the final answer"

    result = verify_step_node(_ReviewerMustNotRun(), commit_step_node(None, state))

    assert result["solve_state"]["step_verification_status"] == "passed"
    assert result["solve_state"]["fact_ledger"]
    assert after_step_verification(_ReviewerMustNotRun(), result) == "verify_complete"


def test_finalizer_submits_noncontradicted_best_candidate_without_promoting_fact() -> None:
    solve_state = initial_solve_state({})
    solve_state["best_available_candidates"] = [
        {
            "candidate_id": "best:plan_v1:step_3:a1",
            "source": "step_artifact",
            "answer": "The complete proposed answer is 42, with its derivation.",
            "content": "The complete proposed answer is 42, with its derivation.",
            "review_status": "uncertain",
            "verification_strength": "llm_evidence_only",
            "contradicted": False,
            "compiled_artifact": {
                "answer": "The complete proposed answer is 42, with its derivation.",
                "answer_valid": True,
            },
        }
    ]
    agent = SimpleNamespace(
        config=SimpleNamespace(
            enable_answer_formatter=False,
            enable_verifier=False,
        )
    )

    result = finalize_answer_node(agent, {"solve_state": solve_state})

    assert result["final_response"].startswith("The complete proposed answer is 42")
    assert result["structured_result"]["source"] == "best_available_candidate"
    assert result["solve_state"]["fact_ledger"] == {}
    assert result["trace"][0]["content"]["verification_status"] == "uncertain"


def test_formatter_materializes_working_fact_fallback_after_protocol_exhaustion() -> None:
    class _FallbackFormatterAgent:
        config = SimpleNamespace(
            enable_answer_formatter=True,
            enable_verifier=False,
            answer_formatter_max_tokens=2048,
            answer_formatter_thinking_mode=False,
        )

        def openai_answer_formatter_llm(self, prompt, **kwargs):
            del kwargs
            assert "first useful derivation" in prompt
            assert "candidate answer 42" in prompt
            return ModelResponse(
                content=(
                    "[[ANSWER_BEGIN]]\n"
                    "first useful derivation, therefore the candidate answer is 42.\n"
                    "[[ANSWER_END]]"
                ),
                finish_reason="stop",
            )

    solve_state = initial_solve_state({})
    solve_state["working_fact_ledger"] = {
        "working:1": {
            "fact_id": "working:1",
            "step_id": "step_1",
            "status": "working",
            "active": True,
            "statement": "first useful derivation",
        },
        "working:2": {
            "fact_id": "working:2",
            "step_id": "step_2",
            "status": "working",
            "active": True,
            "statement": "candidate answer 42",
        },
    }
    state = {"problem": "Determine the answer.", "solve_state": solve_state}

    formatted = format_answer_node(_FallbackFormatterAgent(), state)
    candidate = formatted["solve_state"]["compiled_candidates"][0]

    assert candidate["source"] == "working_fact_fallback"
    assert candidate["answer_formatter_used"] is True
    assert "42" in candidate["answer"]
    assert formatted["solve_state"]["fact_ledger"] == {}


def test_protocol_exhaustion_routes_working_facts_to_formatter() -> None:
    solve_state = initial_solve_state({})
    solve_state.update(
        {
            "planning_enabled": True,
            "current_step_id": "step_4",
            "action_failure_streak": 2,
            "action_request_error": {
                "error_code": "PROTOCOL_PARSE_ERROR",
            },
            "working_fact_ledger": {
                "working:1": {
                    "status": "working",
                    "active": True,
                    "statement": "candidate answer 42",
                }
            },
        }
    )
    agent = SimpleNamespace(
        config=SimpleNamespace(
            enable_answer_formatter=True,
            enable_verifier=False,
            enable_fallback_reason=False,
            max_model_request_failures=2,
            max_reasoning_rounds=10,
        )
    )

    assert after_reason(agent, {"solve_state": solve_state}) == "format_answer"


def test_failure_memory_contains_verified_fact_snapshot() -> None:
    state = _staged_state()
    state["solve_state"]["fact_ledger"] = {
        "F0": {
            "fact_id": "F0",
            "step_id": "previous",
            "status": "verified",
            "result": "n is a positive integer",
        },
        "bad": {"status": "rejected", "result": "do not reuse"},
    }
    state["solve_state"]["policy_artifact"]["conclusions"][0]["tool_ids"] = ["missing_tool"]
    result = verify_step_node(
        SimpleNamespace(config=SimpleNamespace(enable_step_verifier=False)),
        commit_step_node(None, state),
    )
    failure = result["solve_state"]["failure_ledger"][0]

    assert failure["verified_fact_ids"] == ["F0"]
    assert failure["verified_facts"] == [
        {"fact_id": "F0", "step_id": "previous", "statement": "n is a positive integer"}
    ]


def test_blocked_step_counts_as_first_failure_before_replanning() -> None:
    state = _staged_state()
    state["solve_state"]["policy_artifact"] = {"conclusions": []}
    state["solve_state"]["action_request"] = {
        "action": "submit_step_result",
        "step_result": {"step_id": "s1", "result": "insufficient information", "status": "blocked"},
    }
    agent = SimpleNamespace(config=SimpleNamespace(enable_step_verifier=False))

    first = verify_step_node(agent, commit_step_node(None, state))
    assert first["solve_state"]["step_verification_failures"]["s1"] == 1
    assert first["solve_state"]["replan_requested"] is False
    assert after_step_verification(agent, first) == "select_step"

    retry = select_step_node(None, first)
    second = verify_step_node(agent, commit_step_node(None, retry))
    assert second["solve_state"]["step_verification_failures"]["s1"] == 2
    assert second["solve_state"]["replan_requested"] is True
    assert after_step_verification(agent, second) == "plan"


def test_reasoning_budget_is_counted_per_active_step() -> None:
    state = _staged_state()
    state["solve_state"].update(
        {
            "max_reasoning_rounds": 1,
            "max_total_reasoning_rounds": 10,
            "used_reasoning_rounds": 1,
            "step_reasoning_rounds": {"s1": 1, "s2": 0},
            "policy_action": "",
            "compiled_candidates": [],
        }
    )
    agent = SimpleNamespace(
        config=SimpleNamespace(
            max_reasoning_rounds=1,
            enable_fallback_reason=False,
            max_fallback_calls=0,
        )
    )
    assert after_reason(agent, state) == "finalize"

    state["solve_state"]["current_step_id"] = "s2"
    assert after_reason(agent, state) == "recover"


def test_submit_answer_is_rejected_while_step_is_active() -> None:
    state = _staged_state()
    agent = SimpleNamespace(
        config=SimpleNamespace(
            max_reasoning_rounds=5,
            enable_fallback_reason=False,
            max_fallback_calls=0,
        )
    )
    assert after_reason(agent, state) == "recover"


def test_staged_workflow_selectors_route_to_final_verifier() -> None:
    state = _staged_state()
    state["solve_state"]["planning_enabled"] = True
    state["solve_state"]["planning_decision"] = "verify_complete"

    assert general_after_select_step(state) == "verify_complete"
    assert proof_after_select_step(state) == "verify_complete"


def test_final_verifier_pass_routes_to_deterministic_integration() -> None:
    from math_agent.agent_algorithms.openai_math.nodes.verify_complete import (
        after_verify_complete,
    )

    state = _staged_state()
    state["solve_state"].update(
        {
            "final_verification_status": "passed",
            "final_submission_ready": True,
        }
    )

    assert after_verify_complete(None, state) == "integrate"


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
            "final_verification_status": "passed",
            "final_submission_ready": True,
        }
    )

    assert after_proof_reason(agent, state) == "integrate"


def test_protocol_parse_failure_finalizes_without_fallback_or_replanning() -> None:
    solve_state = initial_solve_state({"max_replans": 10})
    solve_state.update(
        {
            "planning_enabled": True,
            "current_step_id": "s1",
            "action_request_error": {"error_code": "PROTOCOL_PARSE_ERROR"},
            "action_failure_streak": 2,
            "remaining_budget": {"replans": 10},
        }
    )
    agent = SimpleNamespace(
        config=SimpleNamespace(
            enable_fallback_reason=True,
            max_fallback_calls=1,
        )
    )

    assert after_reason(agent, {"solve_state": solve_state}) == "finalize"


def test_tool_budget_protocol_loop_is_cut_off_before_staged_fallback() -> None:
    solve_state = initial_solve_state({"max_replans": 10})
    solve_state.update(
        {
            "planning_enabled": True,
            "current_step_id": "s1",
            "step_tool_call_counts": {"s1": 2},
            "action_request_error": {"error_code": "PROTOCOL_PARSE_ERROR"},
            "action_failure_streak": 2,
            "remaining_budget": {"replans": 10},
        }
    )
    agent = SimpleNamespace(
        config=SimpleNamespace(
            enable_fallback_reason=True,
            max_fallback_calls=1,
        )
    )

    assert after_reason(agent, {"solve_state": solve_state}) == "finalize"


def test_proof_protocol_parse_failure_finalizes_without_fallback_or_replanning() -> None:
    solve_state = initial_solve_state({"max_replans": 10})
    solve_state.update(
        {
            "planning_enabled": True,
            "current_step_id": "s1",
            "action_request_error": {"error_code": "PROTOCOL_PARSE_ERROR"},
            "action_failure_streak": 2,
            "remaining_budget": {"replans": 10},
        }
    )
    agent = SimpleNamespace(
        config=SimpleNamespace(
            max_reasoning_rounds=5,
            enable_fallback_reason=True,
            max_fallback_calls=1,
        )
    )

    assert after_proof_reason(agent, {"solve_state": solve_state}) == "proof_finalize"


def test_proof_protocol_parse_failure_gets_one_recovery_round() -> None:
    solve_state = initial_solve_state({"max_replans": 10})
    solve_state.update(
        {
            "planning_enabled": True,
            "current_step_id": "s1",
            "action_request_error": {"error_code": "PROTOCOL_PARSE_ERROR"},
            "action_failure_streak": 1,
            "remaining_budget": {"replans": 10},
        }
    )
    agent = SimpleNamespace(
        config=SimpleNamespace(
            max_reasoning_rounds=5,
            enable_fallback_reason=True,
            max_fallback_calls=1,
        )
    )

    assert after_proof_reason(agent, {"solve_state": solve_state}) == "proof_recover"


def test_truncated_proof_tool_call_is_never_accepted() -> None:
    response = ModelResponse(
        finish_reason="length",
        tool_calls=[ModelToolCall(
            call_id="truncated_proof_1",
            name="submit_step_result",
            parsed_arguments={
                "step_id": "s1",
                "result": "A proof-shaped prefix that is not complete.",
                "status": "success",
            },
        )],
    )

    artifact = proof_response_artifact(response)

    assert artifact["parse_ok"] is False
    assert artifact["parse_error"] == "model_response_truncated"
    assert artifact["action"] == "stop"


class _ReasonAgent:
    class _Config:
        policy_temperature = 0.0
        reason_max_tokens = 512
        enable_dynamic_tools = False
        max_reasoning_rounds = 5
        enable_fallback_reason = False
        max_fallback_calls = 0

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
                    name="submit_step_result",
                    parsed_arguments={
                        "step_id": "s1",
                        "result": "The premise holds.",
                        "status": "success",
                    },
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
    assert result["solve_state"]["policy_action"] == "submit_step_result"
    assert after_reason(agent, result) == "commit_step"


def test_truncated_step_submission_and_placeholder_repair_never_commit() -> None:
    class _TruncatedReasonAgent(_ReasonAgent):
        def openai_step_reason_llm(self, prompt, **kwargs):
            self.step_calls += 1
            if self.step_calls == 1:
                return ModelResponse(
                    finish_reason="length",
                    tool_calls=[ModelToolCall(
                        call_id="truncated_1",
                        name="submit_step_result",
                        parsed_arguments={
                            "step_id": "s1",
                            "result": "An apparently complete but truncated proof.",
                            "status": "success",
                        },
                    )],
                )
            return ModelResponse(
                finish_reason="tool_calls",
                tool_calls=[ModelToolCall(
                    call_id="repair_1",
                    name="submit_step_result",
                    parsed_arguments={
                        "step_id": "s1",
                        "result": "Protocol repair response submitted; no mathematical claim added.",
                        "status": "success",
                    },
                )],
            )

    agent = _TruncatedReasonAgent()
    result = reason_node(agent, _staged_state())

    assert result["solve_state"]["policy_action"] == "stop"
    assert result["solve_state"]["action_request_error"]["error_code"] == "PROTOCOL_PARSE_ERROR"
    assert result["solve_state"]["action_failure_streak"] == 1
    assert after_reason(agent, result) == "recover"


def test_protocol_failure_recovers_latest_tool_artifact_into_step_verification() -> None:
    class _InvalidAfterToolAgent(_ReasonAgent):
        def openai_step_reason_llm(self, prompt, **kwargs):
            self.step_calls += 1
            if self.step_calls == 1:
                return ModelResponse(
                    finish_reason="tool_calls",
                    tool_calls=[ModelToolCall(
                        call_id="unavailable_helper",
                        name="solve_local_goal",
                        parsed_arguments={"subproblem": "repeat the helper"},
                    )],
                )
            return ModelResponse(
                finish_reason="tool_calls",
                tool_calls=[ModelToolCall(
                    call_id="placeholder_repair",
                    name="submit_step_result",
                    parsed_arguments={
                        "step_id": "s1",
                        "result": "Protocol repair response submitted; no mathematical claim added.",
                        "status": "success",
                    },
                )],
            )

    state = _staged_state()
    state["solve_state"].update(
        {
            "step_tool_call_counts": {"s1": 2},
            "tool_artifacts": {
                "tool_artifact_1": {
                    "artifact_id": "tool_artifact_1",
                    "transaction_id": "tx_1",
                    "step_id": "s1",
                    "raw_result": {
                        "result": "The complete helper derivation retained verbatim.",
                        "status": "uncertain",
                    },
                    "status": "candidate",
                }
            },
        }
    )

    agent = _InvalidAfterToolAgent()
    result = reason_node(agent, state)

    assert result["solve_state"]["policy_action"] == "submit_step_result"
    assert result["solve_state"]["action_request_error"] == {}
    step_result = result["solve_state"]["action_request"]["step_result"]
    assert step_result["result"] == "The complete helper derivation retained verbatim."
    assert step_result["source_tool_artifact_id"] == "tool_artifact_1"
    assert after_reason(agent, result) == "commit_step"


def test_exhausted_helper_budget_does_not_force_finalization_after_runtime_error() -> None:
    state = _staged_state()
    state["solve_state"].update({
        "step_tool_call_counts": {"s1": 2},
        "action_request_error": {"error_code": "PROTOCOL_PARSE_ERROR"},
        "action_failure_streak": 1,
    })

    assert after_recover(_ReasonAgent(), state) == "reason"


def test_native_proof_submission_bypasses_formatter_and_preserves_raw_text() -> None:
    state = _staged_state()
    raw_proof = (
        "Let Phi be nonnegative. In the first case Phi decreases by 1; "
        "in the second case Phi also decreases by 1. Therefore the process terminates."
    )
    state["solve_state"]["plan_state"]["steps"]["s1"]["task_type"] = "prove"
    state["solve_state"]["policy_action"] = "submit_step_result"
    state["solve_state"]["policy_artifact"] = {"conclusions": []}
    state["solve_state"]["action_request"] = {
        "action": "submit_step_result",
        "step_result": {
            "step_id": "s1",
            "result": raw_proof,
            "status": "success",
        },
    }

    assert after_reason(SimpleNamespace(config=SimpleNamespace()), state) == "commit_step"
    assert after_proof_reason(SimpleNamespace(config=SimpleNamespace()), state) == "commit_step"

    committed = commit_step_node(None, state)
    artifact = committed["solve_state"]["plan_state"]["artifacts"]["s1_artifact_1"]
    assert artifact["content"] == raw_proof

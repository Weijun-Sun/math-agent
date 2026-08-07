from types import SimpleNamespace

from math_agent.agent_algorithms.openai_math.config import AgentConfig
from math_agent.agent_algorithms.openai_math.nodes.plan import (
    _parse_plan_payload,
    _supported_critic_issues,
    plan_node,
)
from math_agent.agent_algorithms.openai_math.nodes.select_step import select_step_node
from math_agent.agent_algorithms.openai_math.reasoning.progress_context import build_executor_context
from math_agent.agent_algorithms.openai_math.state import initial_solve_state, merge_solve_state
from math_agent.schemas import ParsedProblem, RouteDecision
from math_agent.schemas.model_response_adapter import ModelResponse


PLAN_RESPONSE = (
    "[[PLAN_BEGIN]]\n"
    "[[STEP_BEGIN]]\n[[STEP_ID_BEGIN]]step_1[[STEP_ID_END]]\n"
    "[[GOAL_BEGIN]]Establish the counting model[[GOAL_END]]\n"
    "[[INPUT_BEGIN]]ten labeled objects and a committee of three[[INPUT_END]]\n"
    "[[EXPECTED_OUTPUT_BEGIN]]a proof or exact mathematical expression[[EXPECTED_OUTPUT_END]][[SUCCESS_CRITERIA_BEGIN]]a justified counting expression is established[[SUCCESS_CRITERIA_END]]\n"
    "[[DEPENDENCIES_BEGIN]]none[[DEPENDENCIES_END]]\n[[STEP_END]]\n"
    "[[STEP_BEGIN]]\n[[STEP_ID_BEGIN]]step_2[[STEP_ID_END]]\n"
    "[[GOAL_BEGIN]]Evaluate the resulting expression[[GOAL_END]]\n"
    "[[INPUT_BEGIN]]the verified counting expression from step_1[[INPUT_END]]\n"
    "[[EXPECTED_OUTPUT_BEGIN]]a proof or exact mathematical expression[[EXPECTED_OUTPUT_END]][[SUCCESS_CRITERIA_BEGIN]]a justified exact integer count is established[[SUCCESS_CRITERIA_END]]\n"
    "[[DEPENDENCIES_BEGIN]]step_1[[DEPENDENCIES_END]]\n[[STEP_END]]\n"
    "[[PLAN_END]]"
)


class _PlannerAgent:
    class _Config:
        planner_temperature = 0.0
        planner_max_tokens = 4096
        planner_thinking_mode = False
        max_conversation_chars = 256 * 1024

    config = _Config()

    def __init__(self) -> None:
        self.requests = []

    def openai_planner_llm(self, prompt, **kwargs):
        self.requests.append({"prompt": prompt, "kwargs": kwargs})
        return ModelResponse(content=PLAN_RESPONSE, finish_reason="stop")


def _state() -> dict:
    parsed = ParsedProblem(
        problem_type="discrete_mathematics",
        subfield_candidates=["combinatorics"],
        variables=["n"],
        conditions=["n >= 2"],
        target="count",
        domain="integer",
        answer_type="number",
    )
    route = RouteDecision(
        subject="discrete_mathematics",
        subfield="combinatorics",
        methods=["inclusion_exclusion"],
        fallback_methods=[],
        rules=["combinatorics_counting"],
        tools=["solve_code_agent"],
    )
    solve_state = initial_solve_state({}, session_id="test")
    solve_state = merge_solve_state(
        solve_state,
        problem="Count the objects.",
        parsed=parsed.__dict__,
        route=route.__dict__,
        active_tools=["solve_code_agent"],
        planning_requested=True,
    )
    return {"problem": "Count the objects.", "solve_state": solve_state}


def test_plan_node_is_a_model_stage_without_native_tools() -> None:
    agent = _PlannerAgent()
    result = plan_node(agent, _state())
    solve_state = result["solve_state"]

    assert solve_state["plan_status"] == "success"
    assert list(solve_state["plan_state"]["steps"]) == ["step_1", "step_2"]
    assert agent.requests[0]["kwargs"]["max_tokens"] == 4096
    assert agent.requests[0]["kwargs"]["thinking_mode"] is False
    assert "tools" not in agent.requests[0]["kwargs"]
    assert "Step N line protocol" in agent.requests[0]["prompt"]
    assert "GOAL, INPUT, EXPECTED_OUTPUT" in agent.requests[0]["prompt"]
    assert "SUCCESS_CRITERIA" in agent.requests[0]["prompt"]
    assert "self-contained" in agent.requests[0]["prompt"]
    assert "Step N text protocol" not in agent.requests[0]["prompt"]


def test_default_coverage_first_planning_skips_critic_and_accepts_nonempty_plan() -> None:
    response = (
        "Step 1: GOAL: Test the candidate value | INPUT: the stated conditions | "
        "EXPECTED_OUTPUT: candidate answer 42 | "
        "SUCCESS_CRITERIA: verify that the answer is 42 | DEPENDENCIES: none | "
        "METHOD_HINTS: directly test the candidate formula"
    )

    class _CoverageFirstAgent(_PlannerAgent):
        config = AgentConfig()

        def __init__(self) -> None:
            super().__init__()
            self.critic_calls = 0

        def openai_planner_llm(self, prompt, **kwargs):
            self.requests.append({"prompt": prompt, "kwargs": kwargs})
            return ModelResponse(content=response, finish_reason="stop")

        def openai_plan_critic_llm(self, prompt, **kwargs):
            self.critic_calls += 1
            raise AssertionError("Critic LLM must not run in coverage-first mode")

    agent = _CoverageFirstAgent()
    result = plan_node(agent, _state())
    review = result["solve_state"]["planning_diagnostics"]["critic_reviews"][0]

    assert result["solve_state"]["plan_status"] == "success"
    assert agent.critic_calls == 0
    assert review["review_mode"] == "deterministic_nonempty"
    assert review["planner_quality_warnings"]
    assert result["solve_state"]["planning_diagnostics"]["critic_llm_enabled"] is False


def test_plan_parser_allows_seven_relevant_steps_by_default() -> None:
    raw = "\n".join(
        f"Step {index}: GOAL: Establish local obligation {index} | "
        f"INPUT: problem conditions | EXPECTED_OUTPUT: a local fact | "
        f"SUCCESS_CRITERIA: local obligation {index} is justified | "
        f"DEPENDENCIES: {'none' if index == 1 else f'step_{index - 1}'}"
        for index in range(1, 8)
    )

    payload = _parse_plan_payload(raw, problem="Establish seven local obligations.")

    assert len(payload["steps"]) == 7


def test_planner_retry_retains_authoritative_problem_context() -> None:
    class _ProtocolRetryPlannerAgent(_PlannerAgent):
        def openai_planner_llm(self, prompt, **kwargs):
            self.requests.append({"prompt": prompt, "kwargs": kwargs})
            content = "not a valid plan" if len(self.requests) == 1 else PLAN_RESPONSE
            return ModelResponse(content=content, finish_reason="stop")

    agent = _ProtocolRetryPlannerAgent()
    result = plan_node(agent, _state())

    assert result["solve_state"]["plan_status"] == "success"
    assert len(agent.requests) == 2
    retry_prompt = agent.requests[1]["prompt"]
    assert "Authoritative planner input" in retry_prompt
    assert "Count the objects." in retry_prompt
    assert '"root_requirements"' in retry_prompt


def test_reasoning_context_exposes_current_step_only() -> None:
    agent = _PlannerAgent()
    state = _state()
    result = plan_node(agent, state)
    selected = select_step_node(None, {**state, "solve_state": result["solve_state"]})
    context = build_executor_context(
        {**state, "solve_state": selected["solve_state"]},
        active_tools=["solve_code_agent"],
    )

    assert context["P_current_step"]["id"] == "step_1"
    assert context["P_current_step"]["goal"] == "Establish the counting model"
    assert "step_2" not in str(context["P_current_step"])


def test_plan_node_records_unverified_result_without_forcing_replan() -> None:
    invalid = (
        "Step 1: GOAL: Apply Burnside's lemma | INPUT: a finite action | "
        "EXPECTED_OUTPUT: a proof or exact mathematical expression | SUCCESS_CRITERIA: the answer is 42 | DEPENDENCIES: none"
    )

    class _RetryingPlannerAgent(_PlannerAgent):
        def __init__(self) -> None:
            super().__init__()
            self.critic_calls = 0

        def openai_planner_llm(self, prompt, **kwargs):
            self.requests.append({"prompt": prompt, "kwargs": kwargs})
            content = invalid if len(self.requests) == 1 else PLAN_RESPONSE
            return ModelResponse(content=content, finish_reason="stop")

        def openai_plan_critic_llm(self, prompt, **kwargs):
            self.critic_calls += 1
            status = "rejected" if self.critic_calls == 1 else "accepted"
            issue = (
                "UNVERIFIED_CLAIM | step_1 | The success criterion contains an answer"
                if status == "rejected"
                else "none"
            )
            return ModelResponse(
                content=(
                    f"[[PLAN_CRITIC_STATUS_BEGIN]]{status}[[PLAN_CRITIC_STATUS_END]]\n"
                    "[[PLAN_CRITIC_ISSUES_BEGIN]]\n"
                    f"{issue}\n"
                    "[[PLAN_CRITIC_ISSUES_END]]"
                ),
                finish_reason="stop",
            )

    agent = _RetryingPlannerAgent()
    result = plan_node(agent, _state())
    diagnostics = result["solve_state"]["planning_diagnostics"]

    assert result["solve_state"]["plan_status"] == "success"
    assert len(agent.requests) == 1
    assert diagnostics["attempts"][0]["accepted"] is True
    review = diagnostics["critic_reviews"][0]
    assert review["status"] == "accept"
    assert review["issue_objects"][0]["code"] == "UNVERIFIED_CLAIM"
    assert review["issue_objects"][0]["blocks_execution"] is False


def test_plan_critic_step_size_objection_is_advisory() -> None:
    broad_plan = (
        "Step 1: GOAL: Solve the whole problem | INPUT: the original conditions | "
        "EXPECTED_OUTPUT: a proof | SUCCESS_CRITERIA: every requested conclusion is "
        "justified | DEPENDENCIES: none | METHOD_HINTS: none"
    )

    class _CritiquedPlannerAgent(_PlannerAgent):
        def __init__(self) -> None:
            super().__init__()
            self.critic_calls = 0

        def openai_planner_llm(self, prompt, **kwargs):
            self.requests.append({"prompt": prompt, "kwargs": kwargs})
            content = broad_plan if len(self.requests) == 1 else PLAN_RESPONSE
            return ModelResponse(content=content, finish_reason="stop")

        def openai_plan_critic_llm(self, prompt, **kwargs):
            self.critic_calls += 1
            if self.critic_calls == 1:
                content = (
                    "[[PLAN_CRITIC_STATUS_BEGIN]]rejected[[PLAN_CRITIC_STATUS_END]]\n"
                    "[[PLAN_CRITIC_ISSUES_BEGIN]]\n"
                    "STEP_TOO_LARGE | step_1 | The step is the whole problem\n"
                    "[[PLAN_CRITIC_ISSUES_END]]"
                )
            else:
                content = (
                    "[[PLAN_CRITIC_STATUS_BEGIN]]accepted[[PLAN_CRITIC_STATUS_END]]\n"
                    "[[PLAN_CRITIC_ISSUES_BEGIN]]none[[PLAN_CRITIC_ISSUES_END]]"
                )
            return ModelResponse(content=content, finish_reason="stop")

    agent = _CritiquedPlannerAgent()
    result = plan_node(agent, _state())
    diagnostics = result["solve_state"]["planning_diagnostics"]

    assert result["solve_state"]["plan_status"] == "success"
    assert len(agent.requests) == 1
    assert agent.critic_calls == 1
    assert diagnostics["critic_reviews"][0]["status"] == "accept"
    assert diagnostics["critic_reviews"][0]["issue_objects"][0]["severity"] == "advisory"


def test_plan_critic_repair_scope_protects_valid_prefix() -> None:
    broad_plan = (
        "Step 1: GOAL: Establish the counting model | INPUT: the stated objects | "
        "EXPECTED_OUTPUT: a local counting expression | SUCCESS_CRITERIA: the model is justified | DEPENDENCIES: none\n"
        "Step 2: GOAL: Solve the whole problem | INPUT: an unavailable local result | "
        "EXPECTED_OUTPUT: a proof | SUCCESS_CRITERIA: the target is complete | DEPENDENCIES: step_1"
    )

    class _SuffixRepairPlannerAgent(_PlannerAgent):
        def __init__(self) -> None:
            super().__init__()
            self.critic_calls = 0

        def openai_planner_llm(self, prompt, **kwargs):
            self.requests.append({"prompt": prompt, "kwargs": kwargs})
            content = broad_plan if len(self.requests) == 1 else PLAN_RESPONSE
            return ModelResponse(content=content, finish_reason="stop")

        def openai_plan_critic_llm(self, prompt, **kwargs):
            self.critic_calls += 1
            if self.critic_calls == 1:
                content = (
                    "[[PLAN_CRITIC_STATUS_BEGIN]]rejected[[PLAN_CRITIC_STATUS_END]]\n"
                    "[[PLAN_CRITIC_ISSUES_BEGIN]]\n"
                    "MISSING_DEPENDENCY | step_2 | required input is unavailable; "
                    "REPAIR_SCOPE: suffix_from=step_2\n"
                    "[[PLAN_CRITIC_ISSUES_END]]"
                )
            else:
                content = (
                    "[[PLAN_CRITIC_STATUS_BEGIN]]accepted[[PLAN_CRITIC_STATUS_END]]\n"
                    "[[PLAN_CRITIC_ISSUES_BEGIN]]none[[PLAN_CRITIC_ISSUES_END]]"
                )
            return ModelResponse(content=content, finish_reason="stop")

    agent = _SuffixRepairPlannerAgent()
    result = plan_node(agent, _state())

    assert result["solve_state"]["plan_status"] == "success"
    retry_prompt = agent.requests[1]["prompt"]
    assert "suffix_from=step_2" in retry_prompt
    assert "Establish the counting model" in retry_prompt


def test_repeated_advisory_critic_rejection_does_not_block_plan() -> None:
    class _BlockingPlannerAgent(_PlannerAgent):
        def openai_plan_critic_llm(self, prompt, **kwargs):
            return ModelResponse(
                content=(
                    "[[PLAN_CRITIC_STATUS_BEGIN]]rejected[[PLAN_CRITIC_STATUS_END]]\n"
                    "[[PLAN_CRITIC_ISSUES_BEGIN]]\n"
                    "STEP_TOO_LARGE | step_1 | The candidate is not local\n"
                    "[[PLAN_CRITIC_ISSUES_END]]"
                ),
                finish_reason="stop",
            )

    agent = _BlockingPlannerAgent()
    result = plan_node(agent, _state())
    solve_state = result["solve_state"]

    assert solve_state["plan_status"] == "success"
    assert solve_state["planning_enabled"] is True
    assert solve_state["plan_state"]["steps"]
    assert len(solve_state["planning_diagnostics"]["critic_reviews"]) == 1


def test_critic_dependency_objection_is_discarded_when_input_names_dependency() -> None:
    class _ContradictoryCriticAgent(_PlannerAgent):
        def openai_plan_critic_llm(self, prompt, **kwargs):
            return ModelResponse(
                content=(
                    "[[PLAN_CRITIC_STATUS_BEGIN]]rejected[[PLAN_CRITIC_STATUS_END]]\n"
                    "[[PLAN_CRITIC_ISSUES_BEGIN]]\n"
                    "CODE | step_2 | severity=repairable | ISSUE: dependency gap | "
                    "TEST: step_2 does not use the verified result of step_1 | "
                    "REPAIR_SCOPE: step_2 | MINIMAL_REPAIR: name step_1 | "
                    "BLOCKS_EXECUTION: true\n"
                    "[[PLAN_CRITIC_ISSUES_END]]"
                ),
                finish_reason="stop",
            )

    result = plan_node(_ContradictoryCriticAgent(), _state())

    assert result["solve_state"]["plan_status"] == "success"
    review = result["solve_state"]["planning_diagnostics"]["critic_reviews"][0]
    assert review["status"] == "accept"
    assert review["discarded_issue_objects"]


def test_local_repair_response_only_replaces_target_step() -> None:
    class _LocalRepairAgent(_PlannerAgent):
        def __init__(self) -> None:
            super().__init__()
            self.critic_calls = 0

        def openai_planner_llm(self, prompt, **kwargs):
            self.requests.append({"prompt": prompt, "kwargs": kwargs})
            if len(self.requests) == 1:
                return ModelResponse(content=(
                    "Step 1: GOAL: Keep the first verified obligation | "
                    "INPUT: the original conditions | EXPECTED_OUTPUT: a local fact | "
                    "SUCCESS_CRITERIA: the fact is justified | DEPENDENCIES: none\n"
                    "Step 2: GOAL: Solve the whole problem | INPUT: an unavailable local result | "
                    "EXPECTED_OUTPUT: a proof | SUCCESS_CRITERIA: the target is complete | "
                    "DEPENDENCIES: step_1"
                ), finish_reason="stop")
            return ModelResponse(content=(
                "Step 2: GOAL: Close the remaining local obligation | "
                "INPUT: the verified result of step_1 | EXPECTED_OUTPUT: a local proof | "
                "SUCCESS_CRITERIA: the local obligation is justified | DEPENDENCIES: step_1"
            ), finish_reason="stop")

        def openai_plan_critic_llm(self, prompt, **kwargs):
            self.critic_calls += 1
            status = "repair" if self.critic_calls == 1 else "accept"
            issue = (
                "MISSING_DEPENDENCY | step_2 | local dependency defect; REPAIR_SCOPE: step_2"
                if status == "repair" else "none"
            )
            return ModelResponse(content=(
                f"[[PLAN_CRITIC_STATUS_BEGIN]]{status}[[PLAN_CRITIC_STATUS_END]]\n"
                "[[PLAN_CRITIC_ISSUES_BEGIN]]\n"
                f"{issue}\n[[PLAN_CRITIC_ISSUES_END]]"
            ), finish_reason="stop")

    result = plan_node(_LocalRepairAgent(), _state())
    steps = result["solve_state"]["plan_state"]["steps"]
    assert steps["step_1"]["goal"] == "Keep the first verified obligation"
    assert steps["step_2"]["goal"] == "count"
    assert "Close the remaining local obligation" in steps["step_2"]["input"]
    assert result["solve_state"]["accepted_plan"]["steps"]["step_1"]["goal"] == (
        "Keep the first verified obligation"
    )


def test_accepted_plan_is_restored_when_critic_request_fails() -> None:
    class _AcceptedThenFailingCritic(_PlannerAgent):
        def __init__(self) -> None:
            super().__init__()
            self.fail_critic = False

        def openai_plan_critic_llm(self, prompt, **kwargs):
            if self.fail_critic:
                raise RuntimeError("critic timeout")
            return ModelResponse(content=(
                "[[PLAN_CRITIC_STATUS_BEGIN]]accept[[PLAN_CRITIC_STATUS_END]]\n"
                "[[PLAN_CRITIC_ISSUES_BEGIN]]none[[PLAN_CRITIC_ISSUES_END]]"
            ), finish_reason="stop")

    agent = _AcceptedThenFailingCritic()
    first = plan_node(agent, _state())
    state = {"problem": "Count the objects.", "solve_state": first["solve_state"]}
    agent.fail_critic = True
    state["solve_state"]["replan_requested"] = False
    second = plan_node(agent, state)

    assert second["solve_state"]["plan_status"] == "success"
    assert second["solve_state"]["planning_diagnostics"]["preserved_plan"] == "plan_v1"
    assert second["solve_state"]["active_plan_id"] == "plan_v1"


def test_nonblocking_critic_reject_is_downgraded_to_accept() -> None:
    class _NonblockingCritic(_PlannerAgent):
        def openai_plan_critic_llm(self, prompt, **kwargs):
            return ModelResponse(content=(
                "[[PLAN_CRITIC_STATUS_BEGIN]]reject[[PLAN_CRITIC_STATUS_END]]\n"
                "[[PLAN_CRITIC_ISSUES_BEGIN]]\n"
                "STEP_TOO_LARGE | step_1 | severity=repairable | "
                "ISSUE: this may be difficult | BLOCKS_EXECUTION: false\n"
                "[[PLAN_CRITIC_ISSUES_END]]"
            ), finish_reason="stop")

    result = plan_node(_NonblockingCritic(), _state())
    assert result["solve_state"]["plan_status"] == "success"
    assert result["solve_state"]["planning_diagnostics"]["critic_reviews"][0]["status"] == "accept"


def test_fact_conflict_requires_an_active_fact_citation() -> None:
    issue = {
        "code": "CONFLICT_WITH_FACT",
        "step_id": "step_1",
        "concrete_issue": "The route may conflict with a previous result",
        "test_or_counterexample": "inspect the ledger",
        "blocks_execution": True,
    }
    payload = {"steps": [{"id": "step_1", "dependencies": [], "input": "conditions"}]}
    facts = {
        "fact_7": {
            "fact_id": "fact_7",
            "statement": "n is positive",
            "status": "verified",
            "active": True,
        }
    }

    assert _supported_critic_issues(
        payload, [issue], verified_facts=facts, failures=[]
    ) == []

    cited = {
        **issue,
        "test_or_counterexample": "This directly contradicts fact_7",
    }
    assert _supported_critic_issues(
        payload, [cited], verified_facts=facts, failures=[]
    ) == [cited]


def test_failed_strategy_replay_requires_a_recorded_method_fingerprint() -> None:
    issue = {
        "code": "FAILED_STRATEGY_REPLAY",
        "step_id": "step_1",
        "concrete_issue": "This appears to repeat an old route",
        "test_or_counterexample": "compare methods",
        "blocks_execution": True,
    }
    payload = {"steps": [{"id": "step_1", "dependencies": [], "input": "conditions"}]}
    failures = [{
        "method_fingerprint": "binary_weighted_potential",
        "counterexample": "HTH",
        "forbidden_until_replanned": True,
    }]

    assert _supported_critic_issues(
        payload, [issue], verified_facts={}, failures=failures
    ) == []

    cited = {
        **issue,
        "test_or_counterexample": "reuses binary_weighted_potential",
    }
    assert _supported_critic_issues(
        payload, [cited], verified_facts={}, failures=failures
    ) == []

    replaying_payload = {
        "steps": [{
            "id": "step_1",
            "dependencies": [],
            "input": "conditions",
            "method_hints": ["binary_weighted_potential"],
        }]
    }
    assert _supported_critic_issues(
        replaying_payload, [cited], verified_facts={}, failures=failures
    ) == [cited]


def test_critic_cannot_call_a_verified_prefix_fact_a_missing_dependency() -> None:
    issue = {
        "code": "MISSING_DEPENDENCY",
        "step_id": "step_1",
        "concrete_issue": "step_2_artifact_1 is not produced earlier in this plan",
        "test_or_counterexample": "check step_2_artifact_1",
        "blocks_execution": True,
    }
    payload = {
        "steps": [{
            "id": "step_1",
            "dependencies": [],
            "input": "Use verified fact step_2_artifact_1",
        }]
    }
    facts = {
        "step_2_artifact_1": {
            "fact_id": "step_2_artifact_1",
            "status": "verified",
            "active": True,
        }
    }

    assert _supported_critic_issues(
        payload, [issue], verified_facts=facts, failures=[]
    ) == []


def test_unsupported_root_coverage_claim_cannot_block_a_relevant_plan() -> None:
    issue = {
        "code": "ROOT_COVERAGE_GAP",
        "step_id": "step_1",
        "concrete_issue": "The critic does not see how this reaches the root",
        "blocks_execution": True,
    }
    payload = {
        "steps": [{
            "id": "step_1",
            "goal": "Determine the requested maximum for every n",
            "dependencies": [],
            "input": "original conditions",
        }],
        "planner_quality_warnings": [],
    }

    assert _supported_critic_issues(
        payload, [issue], verified_facts={}, failures=[]
    ) == []


def test_failed_method_without_counterexample_is_not_a_hard_replay_block() -> None:
    issue = {
        "code": "FAILED_STRATEGY_REPLAY",
        "step_id": "step_1",
        "concrete_issue": "reuses cyclic_construction",
        "test_or_counterexample": "cyclic_construction",
        "blocks_execution": True,
    }
    payload = {
        "steps": [{
            "id": "step_1",
            "input": "conditions",
            "method_hints": ["cyclic_construction"],
        }]
    }
    failures = [{
        "method_family": "cyclic_construction",
        "counterexample": "",
        "forbidden_until_replanned": False,
    }]

    assert _supported_critic_issues(
        payload, [issue], verified_facts={}, failures=failures
    ) == []

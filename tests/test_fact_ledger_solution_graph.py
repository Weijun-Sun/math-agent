from __future__ import annotations

import json
from types import SimpleNamespace

from math_agent.agent_algorithms.openai_math.nodes.commit_step import commit_step_node
from math_agent.agent_algorithms.openai_math.nodes.format_step import format_step_node
from math_agent.agent_algorithms.openai_math.nodes.plan import plan_node
from math_agent.agent_algorithms.openai_math.nodes.verify_step import verify_step_node
from math_agent.agent_algorithms.openai_math.knowledge_state import record_plan
from math_agent.agent_algorithms.openai_math.planning.models import StepState, empty_plan_state
from math_agent.agent_algorithms.openai_math.reasoning.progress_context import (
    build_executor_context,
    build_planner_context,
)
from math_agent.agent_algorithms.openai_math.state import initial_solve_state
from math_agent.mathmcp.code_agent import (
    CODE_INTENT_PROTOCOL_VERSION,
    CODE_RESULT_PROTOCOL_VERSION,
    CodeAgentLLM,
    assemble_code_result,
    build_code_intent,
)
from math_agent.mathmcp.helper_llm import LocalGoalLLM


class _PlannerAgent:
    config = SimpleNamespace(
        planner_temperature=0.0,
        planner_max_tokens=1024,
        planner_thinking_mode=False,
    )

    def __init__(self, response: str) -> None:
        self.response = response

    def openai_planner_llm(self, prompt: str, **kwargs):
        del prompt, kwargs
        return SimpleNamespace(content=self.response)


class _FormatterAgent:
    config = SimpleNamespace(
        answer_formatter_max_tokens=1024,
        answer_formatter_thinking_mode=False,
    )

    def openai_answer_formatter_llm(self, prompt: str, **kwargs):
        del prompt, kwargs
        return SimpleNamespace(
            content="[[ANSWER_BEGIN]]\nI=7\n[[ANSWER_END]]"
        )


def _active_state() -> dict:
    solve_state = initial_solve_state({"max_reasoning_rounds": 4}, session_id="facts")
    plan = empty_plan_state("derive the target")
    plan["version"] = 1
    plan["steps"] = {
        "step_1": StepState(
            step_id="step_1",
            goal="Compute the exact local invariant I",
            input="I is defined by the accepted recurrence and boundary values",
            success_criteria=["return the exact value of I"],
            status="active",
        ).__dict__,
        "step_2": StepState(
            step_id="step_2",
            goal="Derive the target from the invariant I",
            input="the verified value of I from step_1",
            dependencies=["step_1"],
            success_criteria=["return the target conclusion"],
        ).__dict__,
    }
    solve_state.update(
        {
            "problem": "Derive the target.",
            "parsed": {"target": "the target", "answer_type": "number"},
            "planning_enabled": True,
            "plan_state": plan,
            "plan_version": 1,
            "current_step_id": "step_1",
            "policy_artifact": {"conclusions": []},
            "action_request": {
                "action": "submit_step_result",
                "step_result": {
                    "step_id": "step_1",
                    "result": "I=7",
                    "status": "success",
                },
            },
        }
    )
    return {"problem": "Derive the target.", "solve_state": solve_state}


def test_candidate_is_not_a_fact_until_step_verification_passes() -> None:
    committed = commit_step_node(None, _active_state())

    assert committed["solve_state"]["fact_ledger"] == {}
    artifact = committed["solve_state"]["plan_state"]["artifacts"]["step_1_artifact_1"]
    assert artifact["status"] == "candidate"
    assert artifact["attempt_id"]
    attempt_id = artifact["attempt_id"]
    attempts = committed["solve_state"]["plan_state"]["attempts"]
    assert attempts[attempt_id]["step_id"] == "step_1"
    assert attempts[attempt_id]["status"] == "submitted"
    assert any(
        node.get("node_type") == "attempt"
        and node.get("attempt_id") == attempt_id
        for node in committed["solve_state"]["solution_graph"]["nodes"].values()
    )

    verified = verify_step_node(
        SimpleNamespace(config=SimpleNamespace(enable_step_verifier=False)),
        committed,
    )
    facts = verified["solve_state"]["fact_ledger"]
    fact = facts["step_1_artifact_1"]

    assert fact["status"] == "verified"
    assert fact["goal"] == "Compute the exact local invariant I"
    assert fact["input"] == "Original problem conditions"
    assert fact["result"] == "I=7"
    assert fact["source_artifact_id"] == "step_1_artifact_1"
    assert (
        verified["solve_state"]["plan_state"]["attempts"][attempt_id]["status"]
        == "verified"
    )
    assert verified["solve_state"]["P_solving_steps"] == [
        {
            "step_id": "step_1",
            "goal": "Compute the exact local invariant I",
            "input": "Original problem conditions",
            "result": "I=7",
        }
    ]


def test_step_result_is_formatted_before_commit() -> None:
    state = _active_state()
    state["solve_state"]["policy_artifact"] = {
        "conclusions": [
            {"content": "[[ANSWER_BEGIN]]\nI=7\n[[ANSWER_END]]"}
        ]
    }
    formatted = format_step_node(_FormatterAgent(), state)
    assert formatted["solve_state"]["step_formatting_status"] == "passed"
    assert formatted["solve_state"]["policy_artifact"]["conclusions"] == [
        {
            "content": "I=7",
            "proof": "I=7",
            "part_id": 1,
            "status": "candidate",
        }
    ]
    committed = commit_step_node(None, formatted)
    artifact = committed["solve_state"]["plan_state"]["artifacts"]["step_1_artifact_1"]
    assert artifact["content"] == "I=7"


def test_final_answer_formatter_rejects_placeholder_only_output() -> None:
    from math_agent.agent_algorithms.openai_math.answering.final_answer_formatter import extract_marked_parts

    parts, error = extract_marked_parts("[[ANSWER_BEGIN]]\n最终答案\n[[ANSWER_END]]", 1)

    assert parts == {}
    assert error == "placeholder_answer"


def test_final_answer_formatter_prompt_requires_complete_solution_preservation() -> None:
    from math_agent.agent_algorithms.openai_math.answering.final_answer_formatter import build_prompt

    prompt = build_prompt(
        problem="Prove the bound and determine N.",
        candidate={
            "answer": "A derivation followed by N=7.",
            "policy_artifact": {"conclusions": []},
        },
        expected_count=1,
    )

    assert "完整解答" in prompt
    assert "关键推导" in prompt
    assert "不是只抽取最后一个公式" in prompt


def test_verified_step_resets_local_context_but_keeps_facts() -> None:
    state = _active_state()
    state["solve_state"].update(
        {
            "conversation_messages": [{"role": "assistant", "content": "old"}],
            "solve_progress": [{"result": "old tool result"}],
            "working_memory": {"old_step": "step_1"},
        }
    )
    verified = verify_step_node(
        SimpleNamespace(config=SimpleNamespace(enable_step_verifier=False)),
        commit_step_node(None, state),
    )
    solve_state = verified["solve_state"]
    assert solve_state["conversation_messages"] == []
    assert solve_state["solve_progress"] == []
    assert solve_state["working_memory"] == {}
    assert solve_state["llm_context"] == {}
    assert solve_state["fact_ledger"]["step_1_artifact_1"]["result"] == "I=7"


def test_executor_context_surfaces_recent_failure_feedback() -> None:
    state = _active_state()
    state["solve_state"].update(
        {
            "repair_hint": "close the missing justification",
            "failed_strategies": [{"method": "binary potential", "reason": "counterexample"}],
            "counterexamples": [{"counterexample": "step 1 increases"}],
        }
    )

    context = build_executor_context(state, step_id="step_1", active_tools=["solve_local_goal"])

    assert context["failure_feedback"]["repair_hint"] == "close the missing justification"
    assert context["failure_feedback"]["failed_strategies"][0]["method"] == "binary potential"
    assert context["failure_feedback"]["counterexamples"][0]["counterexample"] == "step 1 increases"


def test_verified_step_closes_matching_proof_obligation() -> None:
    state = _active_state()
    state["solve_state"]["plan_state"]["steps"]["step_1"]["goal"] = "Prove termination of the process"
    state["solve_state"]["plan_state"]["steps"]["step_1"]["task_type"] = "prove"
    state["solve_state"]["plan_state"]["steps"]["step_1"]["goal_claim"] = "Prove termination"
    state["solve_state"]["plan_state"]["steps"]["step_1"]["obligation_type"] = "termination"
    state["solve_state"].update(
        {
            "proof_obligations": [
                {"id": "termination", "type": "termination", "goal": "Prove termination", "status": "open"},
                {"id": "average_value", "type": "computation", "goal": "Compute the average value", "status": "open"},
            ],
            "unresolved_obligations": [
                {"id": "termination", "type": "termination", "goal": "Prove termination", "status": "open"},
                {"id": "average_value", "type": "computation", "goal": "Compute the average value", "status": "open"},
            ],
        }
    )
    verified = verify_step_node(
        SimpleNamespace(config=SimpleNamespace(enable_step_verifier=False)),
        commit_step_node(None, state),
    )

    obligations = verified["solve_state"]["proof_obligations"]
    assert obligations[0]["status"] == "closed"
    assert obligations[1]["status"] == "open"
    unresolved = verified["solve_state"]["unresolved_obligations"]
    assert [item["id"] for item in unresolved] == ["average_value"]




def test_coin_process_certificate_uses_deterministic_step_verification() -> None:
    solve_state = initial_solve_state({"max_reasoning_rounds": 4}, session_id="coin")
    plan = empty_plan_state("coin process average")
    plan["version"] = 1
    plan["steps"] = {
        "step_1": StepState(
            step_id="step_1",
            goal="Prove termination for the coin process",
            input="n is a positive integer; C is a sequence of n H/T coins",
            success_criteria=["the process reaches the all-T state in finite time for every C"],
            task_type="prove",
            verifier_profile="llm_judge",
            status="active",
            root_obligation_id="termination",
            obligation_type="termination",
        ).__dict__,
    }
    solve_state.update(
        {
            "problem": "Let n be a positive integer. Harry has n coins lined up on his desk...",
            "parsed": {
                "target": "prove termination and compute the average value",
                "answer_type": "proof_and_expression",
                "root_goal_spec": {
                    "target_object": "ell(C)",
                    "target_predicate": "coin_process_average",
                    "relation": "equals",
                    "value": "?",
                    "answer_type": "proof_and_expression",
                    "required_obligations": [
                        {"id": "termination", "type": "termination", "required": True, "status": "open"},
                        {"id": "average_value", "type": "computation", "required": True, "status": "open"},
                    ],
                },
            },
            "planning_enabled": True,
            "plan_state": plan,
            "plan_version": 1,
            "current_step_id": "step_1",
            "action_request": {
                "action": "submit_step_result",
                "step_result": {
                    "step_id": "step_1",
                    "result": "Proof that Phi(C)=2*S(C)-m(C)^2 is a nonnegative integer with Phi(C)=0 iff all coins are tails, and each operation reduces Phi by exactly 1, guaranteeing termination in finite steps.",
                    "status": "success",
                },
                "proof_artifact": {
                    "main_claim": "For any initial configuration C of n coins, the process terminates in a finite number of steps.",
                    "assumptions": [
                        "n is a positive integer",
                        "C is a sequence of n H/T coins",
                        "operation rule: if k>0 heads, flip the k-th coin; else stop",
                        "m(C) = number of heads in C",
                        "S(C) = sum of positions of heads in C (1-indexed)",
                        "Phi(C) = 2S(C) - m(C)^2",
                    ],
                    "supporting_claims": [
                        "Phi(C) is a nonnegative integer for all configurations C",
                        "Phi(C) = 0 if and only if all coins are tails (all-T state)",
                        "When k = m(C) > 0, flipping the k-th coin reduces Phi by exactly 1: if coin k is H, S decreases by k and m decreases by 1; if coin k is T, S increases by k and m increases by 1; in both cases Phi decreases by 1",
                        "Since Phi is a nonnegative integer that strictly decreases by 1 at each step, the process must terminate in finite steps",
                    ],
                },
            },
        }
    )

    committed = commit_step_node(None, {"problem": "...", "solve_state": solve_state})
    verified = verify_step_node(
        SimpleNamespace(config=SimpleNamespace(enable_step_verifier=True)),
        committed,
    )

    assert verified["solve_state"]["plan_state"]["steps"]["step_1"]["status"] == "completed"
    assert verified["solve_state"]["fact_ledger"]
    assert verified["solve_state"]["verification_report"]["deterministic"]["valid"] is True

def test_tool_agent_context_resets_together_without_erasing_audit_records() -> None:
    class _Client:
        def chat(self, **kwargs):
            del kwargs
            raise AssertionError("the reset test must not call the model")

    code_agent = CodeAgentLLM(_Client())
    helper = LocalGoalLLM(_Client(), code_agent_llm=code_agent)
    code_agent.conversation_messages = [{"role": "tool", "content": "old code"}]
    helper.conversation_messages = [{"role": "assistant", "content": "old helper"}]
    code_agent.calls.append({"result": {"status": "success"}})
    helper.request_history.append({"request": "audit"})

    helper.reset_context()

    assert code_agent.conversation_messages == []
    assert helper.conversation_messages == []
    assert len(code_agent.calls) == 1
    assert len(helper.request_history) == 1


def _tool_response(name: str, arguments: dict) -> dict:
    return {
        "choices": [
            {
                "message": {
                    "content": "",
                    "tool_calls": [
                        {
                            "id": "call_1",
                            "type": "function",
                            "function": {
                                "name": name,
                                "arguments": json.dumps(arguments),
                            },
                        }
                    ],
                },
                "finish_reason": "tool_calls",
            }
        ],
        "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
    }


def test_pure_local_proof_without_computation_does_not_expose_code_agent() -> None:
    class _Client:
        def __init__(self) -> None:
            self.tool_names: list[list[str]] = []

        def chat(self, **kwargs):
            self.tool_names.append(
                [tool["function"]["name"] for tool in kwargs.get("tools", [])]
            )
            return _tool_response(
                "submit_local_result",
                {"result": "The requested local lemma follows.", "status": "success"},
            )

    client = _Client()
    helper = LocalGoalLLM(
        client,
        code_agent_llm=SimpleNamespace(solve_code_agent=lambda **kwargs: kwargs),
    )

    result = helper.solve_local_goal(
        local_goal="Prove the local upper bound using the pigeonhole principle.",
        context="Only the current local proof obligation is relevant.",
        expected_output="proof of the local bound",
    )

    assert result["status"] == "success"
    assert client.tool_names == [["submit_local_result"]]


def test_local_proof_with_bounded_computation_exposes_code_agent() -> None:
    class _Client:
        def __init__(self) -> None:
            self.tool_names: list[list[str]] = []

        def chat(self, **kwargs):
            self.tool_names.append(
                [tool["function"]["name"] for tool in kwargs.get("tools", [])]
            )
            return _tool_response(
                "submit_local_result",
                {
                    "result": (
                        "The finite base cases were checked; the remaining symbolic "
                        "induction argument is included in this local proof."
                    ),
                    "status": "success",
                },
            )

    client = _Client()
    helper = LocalGoalLLM(
        client,
        code_agent_llm=SimpleNamespace(solve_code_agent=lambda **kwargs: kwargs),
    )

    result = helper.solve_local_goal(
        local_goal=(
            "Prove the recurrence claim, using finite enumeration for the base "
            "cases n=1,...,20 before the induction step."
        ),
        context="The recurrence and induction hypothesis are supplied.",
        expected_output="a proof with exact computed base-case evidence",
    )

    assert result["status"] == "success"
    assert client.tool_names == [["solve_code_agent", "submit_local_result"]]


def test_code_agent_starts_each_call_without_stale_private_context() -> None:
    class _Client:
        def __init__(self) -> None:
            self.calls = 0
            self.seen_message_texts: list[str] = []

        def chat(self, **kwargs):
            self.calls += 1
            self.seen_message_texts.append(
                "\n".join(str(message.get("content") or "") for message in kwargs["messages"])
            )
            if self.calls == 1:
                return _tool_response(
                    "run_python_code",
                    {"code": "print(7)", "purpose": "compute the requested integer"},
                )
            return _tool_response(
                "submit_code_result",
                {
                    "result": "7",
                    "status": "success",
                    "method": "exact_count",
                    "code_summary": "The program printed 7.",
                },
            )

    client = _Client()
    code_agent = CodeAgentLLM(client)
    code_agent.conversation_messages = [
        {"role": "assistant", "content": "STALE PRIOR FAILED MODEL"}
    ]

    result = code_agent.solve_code_agent(
        local_goal="Compute the integer value of 3+4.",
        expected_output="integer",
    )

    assert result["status"] == "success"
    assert result["protocol_version"] == CODE_RESULT_PROTOCOL_VERSION
    assert result["code_intent"]["protocol_version"] == CODE_INTENT_PROTOCOL_VERSION
    assert result["purpose"] == "Compute the integer value of 3+4."
    assert result["result_source"] == "submitted_result"
    assert "STALE PRIOR FAILED MODEL" not in client.seen_message_texts[0]
    assert code_agent.conversation_messages == []
    assert len(code_agent.calls) == 1


def test_code_intent_and_result_are_assembled_by_the_harness() -> None:
    intent = build_code_intent(
        local_goal="Count the even integers in 1 through 10.",
        context="The interval is inclusive.",
        expected_output="one integer count",
        constraints="exact arithmetic",
        request_id="request_7",
    )
    result = assemble_code_result(
        intent,
        {
            "status": "success",
            "stdout": '{"result": 5}\n',
            "stderr": "",
            "returncode": 0,
            "code": "print('{\"result\": 5}')",
        },
        {
            "status": "success",
            "result": "There are five values.",
            "method": "finite_enumeration",
            "code_summary": "Counted the valid integers.",
        },
    )

    assert intent["protocol_version"] == CODE_INTENT_PROTOCOL_VERSION
    assert intent["purpose"] == intent["local_goal"]
    assert intent["stop_condition"]
    assert result["protocol_version"] == CODE_RESULT_PROTOCOL_VERSION
    assert result["intent_id"] == intent["intent_id"]
    assert result["result"] == "5"
    assert result["result_source"] == "python_stdout"
    assert result["warning_code"] == "CODE_RESULT_ASSEMBLED_FROM_STDOUT"


def test_submitting_step_flushes_tool_agents_before_verification() -> None:
    class _ResettableAgent:
        def __init__(self) -> None:
            self.reset_calls = 0

        def reset_step_tool_contexts(self) -> None:
            self.reset_calls += 1

    agent = _ResettableAgent()
    state = _active_state()
    state["solve_state"]["working_memory"] = {
        "derivations": [{"result": "old temporary derivation"}],
        "temporary_conclusions": [{"id": "T1", "statement": "old temporary result"}],
        "last_update": {"result": "old temporary result"},
    }

    committed = commit_step_node(agent, state)

    assert agent.reset_calls == 1
    working_memory = committed["solve_state"]["working_memory"]
    assert "derivations" not in working_memory
    assert "temporary_conclusions" not in working_memory
    assert "last_update" not in working_memory


def test_rejected_candidate_stays_outside_fact_ledger_and_records_failure() -> None:
    state = _active_state()
    state["solve_state"]["action_request"]["step_result"]["status"] = "blocked"
    state["solve_state"]["action_request"]["step_result"]["result"] = "unverified guess I=9"

    result = verify_step_node(
        SimpleNamespace(config=SimpleNamespace(enable_step_verifier=False)),
        commit_step_node(None, state),
    )

    assert result["solve_state"]["fact_ledger"] == {}
    graph = result["solve_state"]["solution_graph"]
    assert graph["nodes"]["artifact:step_1_artifact_1"]["status"] == "rejected"
    assert any(node.get("node_type") == "failure" for node in graph["nodes"].values())
    assert any(
        node.get("node_type") == "attempt"
        and node.get("status") in {"rejected", "failed"}
        for node in graph["nodes"].values()
    )


def test_replanning_keeps_verified_facts_and_links_plan_versions() -> None:
    first = verify_step_node(
        SimpleNamespace(config=SimpleNamespace(enable_step_verifier=False)),
        commit_step_node(None, _active_state()),
    )
    first["solve_state"]["replan_requested"] = True
    response = (
        "Step 1: GOAL: Compute the exact target T from the verified invariant I | "
        "INPUT: I=7 from the verified fact ledger | "
        "EXPECTED_OUTPUT: a proof or exact mathematical expression | SUCCESS_CRITERIA: a justified exact value of T is established | DEPENDENCIES: none\n......."
    )

    replanned = plan_node(_PlannerAgent(response), first)
    solve_state = replanned["solve_state"]

    assert solve_state["plan_state"]["version"] == 2
    assert solve_state["plan_state"]["parent_plan_id"] == "plan_v1"
    assert solve_state["plan_state"]["created_from"] == "replan"
    assert solve_state["fact_ledger"]["step_1_artifact_1"]["result"] == "I=7"
    graph = solve_state["solution_graph"]
    assert graph["active_plan_id"] == "plan_v2"
    assert any(
        edge["source"] == "plan_v1"
        and edge["target"] == "plan_v2"
        and edge["relation"] == "replanned_as"
        for edge in graph["edges"]
    )
    assert any(
        edge["source"] == "fact:step_1_artifact_1"
        and edge["target"] == "plan_v2"
        and edge["relation"] == "inherited_by"
        for edge in graph["edges"]
    )


def test_new_plan_abandons_only_unfinished_steps_in_graph() -> None:
    graph = record_plan(
        None,
        plan_version=1,
        strategy="first",
        steps=[
            StepState(step_id="step_1", status="completed"),
            StepState(step_id="step_2", status="blocked"),
        ],
    )
    graph = record_plan(
        graph,
        plan_version=2,
        strategy="replacement",
        steps=[StepState(step_id="step_1", status="pending")],
        previous_plan_version=1,
        created_from="replan",
        creation_reason="step_2 route failed",
    )

    assert graph["nodes"]["plan_v1:step:step_1"]["status"] == "completed"
    assert graph["nodes"]["plan_v1:step:step_2"]["status"] == "abandoned"
    assert graph["nodes"]["plan_v2"]["parent_plan_id"] == "plan_v1"


def test_llm_context_projects_verified_facts_but_not_candidate_artifacts() -> None:
    verified = verify_step_node(
        SimpleNamespace(config=SimpleNamespace(enable_step_verifier=False)),
        commit_step_node(None, _active_state()),
    )
    solve_state = verified["solve_state"]
    solve_state["current_step_id"] = "step_2"
    solve_state["plan_state"]["current_step_id"] = "step_2"
    solve_state["plan_state"]["steps"]["step_2"]["status"] = "active"
    solve_state["plan_state"]["artifacts"]["guess"] = {
        "artifact_id": "guess",
        "artifact_type": "guess",
        "content": "unverified target=99",
        "source_step": "step_1",
        "status": "candidate",
        "evidence_ids": [],
        "depends_on_steps": [],
        "plan_version": 1,
        "verification": {},
    }
    state = {"problem": "Derive the target.", "solve_state": solve_state}

    executor = build_executor_context(state)
    planner = build_planner_context(state)

    assert executor["K_known_conditions"]["items"] == [
        {
                "condition_id": "K1",
                "statement": "I=7",
                "trust_status": "verified",
                "verification_strength": "deterministic_nonempty",
                "usable_as_premise": True,
                "assumptions": ["Original problem conditions"],
            "scope": {
                "quantifier": "for every case satisfying the stated conditions",
                "conditions": [],
                "variables": {},
            },
            "depends_on": [],
        }
    ]
    assert executor["P_current_step"]["input"] == "the verified value of I from step_1"
    assert executor["P_current_step"]["success_criteria"] == [
        "return the target conclusion"
    ]
    assert "completion_requirement" in executor["P_current_step"]
    assert "unverified target=99" not in str(executor)
    assert set(executor) == {
        "context_type",
        "Q_problem",
        "K_known_conditions",
        "P_current_step",
        "failure_feedback",
        "W_working_memory",
        "R_recent",
    }
    assert [item["fact_id"] for item in planner["K_verified_facts"]] == [
        "step_1_artifact_1"
    ]

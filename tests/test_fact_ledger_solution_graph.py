from __future__ import annotations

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
from math_agent.mathmcp.code_agent import CodeAgentLLM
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
        "W_working_memory",
        "R_recent",
    }
    assert [item["fact_id"] for item in planner["K_verified_facts"]] == [
        "step_1_artifact_1"
    ]

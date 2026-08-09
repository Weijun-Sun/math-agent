"""Harness stability acceptance tests.

These tests deliberately use predictable values and injected failures. They
verify runtime guarantees, not mathematical correctness.
"""

from __future__ import annotations

from copy import deepcopy
from types import SimpleNamespace

import pytest

from user_agent import ReasoningAgent
from math_agent.agent_algorithms.openai_math.nodes.execute import execute_node
from math_agent.agent_algorithms.openai_math.nodes.finalize import finalize_answer_node
from math_agent.agent_algorithms.openai_math.nodes.recover import recover_node
from math_agent.agent_algorithms.openai_math.reasoning.action_parser import parse_action_request
from math_agent.agent_algorithms.openai_math.reasoning.tool_transactions import (
    materialize_transaction,
    register_tool_intents,
    recover_step_submission_from_latest_artifact,
    remaining_tool_calls_for_state,
)
from math_agent.agent_algorithms.openai_math.runtime import (
    ContextBuilder,
    LocalCheckpointStore,
    LocalWorkflowRuntime,
    StaleStateError,
    StateReducerError,
    reduce_solve_state,
)
from math_agent.agent_algorithms.openai_math.solve_graph import SolveGraphManager
from math_agent.agent_algorithms.openai_math.state import initial_solve_state
from math_agent.tool_protocol import (
    LocalToolCallRequest,
    LocalToolDefinition,
    LocalToolRegistry,
    LocalToolRuntime,
    ToolProtocolError,
)


class _ExplodingClient:
    def chat(self, **kwargs):
        del kwargs
        raise RuntimeError("injected provider failure")


class _CountingDispatcher:
    def __init__(self, *, drop_result: bool = False) -> None:
        self.calls = 0
        self.drop_result = drop_result

    def execute_many(self, requests, *, active_tools):
        del active_tools
        self.calls += len(requests)
        if self.drop_result:
            return []
        return [
            {
                "request_id": request["id"],
                "tool_name": request["tool_name"],
                "status": "success",
                "result": {"value": 75},
                "result_type": "structured_result",
                "error_code": "",
            }
            for request in requests
        ]


def _agent(dispatcher: _CountingDispatcher):
    return SimpleNamespace(
        tool_dispatcher=dispatcher,
        config=SimpleNamespace(max_step_tool_calls=2, enable_fallback_reason=False),
    )


def _tool_state() -> dict:
    state = initial_solve_state({})
    state.update(
        {
            "current_step_id": "step_1",
            "active_tools": ["add_one"],
            "step_tool_call_counts": {"step_1": 0},
        }
    )
    state, requests, error = register_tool_intents(
        state,
        [{"id": "request_1", "tool_name": "add_one", "arguments": {"value": 1}}],
        problem_id="problem_1",
        step_id="step_1",
        attempt_id="attempt_1",
        allowed_tools=["add_one"],
        remaining_tool_calls=2,
    )
    assert error == {}
    state["pending_tool_requests"] = requests
    return state


def _local_runtime(calls: list[int]) -> LocalToolRuntime:
    def add_one(value: int) -> dict[str, int]:
        calls.append(value)
        return {"value": value + 1}

    return LocalToolRuntime(
        LocalToolRegistry(
            [
                LocalToolDefinition(
                    "add_one",
                    "Add one",
                    "Deterministic test tool.",
                    {
                        "type": "object",
                        "properties": {"value": {"type": "integer"}},
                        "required": ["value"],
                    },
                    executor=add_one,
                )
            ]
        )
    )


def test_startup_layer_is_fail_soft_for_empty_input_and_provider_failure() -> None:
    result = ReasoningAgent(_ExplodingClient()).solve("", None)
    assert result["final_response"] == "UNKNOWN"
    assert isinstance(result["trace"], list)


def test_llm_protocol_layer_rejects_malformed_output_without_math_replan() -> None:
    request, error = parse_action_request(
        {"parse_ok": False, "action_explicit": False},
        session_id="session_1",
        active_tools=["add_one"],
        available_tools=["add_one"],
        remaining_tool_calls=1,
        allowed_actions={"call_tools"},
        current_step_id="step_1",
    )
    assert request.action == ""
    assert error is not None
    assert error.error_code == "PROTOCOL_PARSE_ERROR"
    assert error.recoverable is True
    assert error.suggested_action == "repair_action_request"


def test_tool_layer_rejects_bad_arguments_before_executor() -> None:
    calls: list[int] = []
    runtime = _local_runtime(calls)
    with pytest.raises(ToolProtocolError) as exc_info:
        runtime.execute(
            {
                "request_id": "request_1",
                "tool_call_id": "call_1",
                "name": "add_one",
                "arguments": {"value": "1"},
                "meta": {"allowed_tools": ["add_one"]},
            }
        )
    assert exc_info.value.error_code == "INVALID_ARGUMENTS"
    assert calls == []


def test_result_layer_turns_missing_dispatcher_result_into_typed_failure() -> None:
    dispatcher = _CountingDispatcher(drop_result=True)
    result = execute_node(
        _agent(dispatcher),
        {"problem": "fixed input", "metadata": {"idx": 1}, "solve_state": _tool_state()},
    )
    solve_state = result["solve_state"]
    transaction = next(iter(solve_state["tool_transactions"].values()))
    assert transaction["status"] == "FAILED"
    assert transaction["error_code"] == "TOOL_RESULT_MISSING"
    assert solve_state["tool_artifacts"] == {}


def test_artifact_layer_recovers_latest_result_without_reexecuting_tool() -> None:
    state = _tool_state()
    transaction_id = state["pending_tool_requests"][0]["transaction_id"]
    state, artifact, error = materialize_transaction(
        state,
        transaction_id,
        {
            "request_id": "request_1",
            "tool_name": "add_one",
            "status": "success",
            "result": {"result": "fixed candidate", "status": "uncertain"},
        },
    )
    assert error == {}
    recovered, step_result = recover_step_submission_from_latest_artifact(
        state, step_id="step_1"
    )
    assert step_result["source_tool_artifact_id"] == artifact["artifact_id"]
    assert step_result["result"] == "fixed candidate"
    assert recovered["auto_submitted_tool_artifact_ids"] == [artifact["artifact_id"]]


@pytest.mark.parametrize("error_code", [
    "TIMEOUT",
    "PROTOCOL_PARSE_ERROR",
    "TOOL_EXECUTION_FAILED",
    "TOOL_RESULT_MISSING",
    "HARNESS_INVARIANT_VIOLATION",
])
def test_state_layer_runtime_failure_cannot_create_half_math_state(error_code: str) -> None:
    current = {
        "problem_id": "problem_1",
        "run_id": "run_1",
        "fact_ledger": {"fact_1": {"statement": "fixed fact"}},
        "solution_graph": {"nodes": {"fact_1": {"status": "verified"}}},
    }
    with pytest.raises(StateReducerError):
        reduce_solve_state(
            current,
            {
                "runtime_error": {"error_code": error_code},
                "fact_ledger": {},
                "solution_graph": {},
            },
        )


def test_checkpoint_layer_replays_pending_update_from_last_stable_snapshot() -> None:
    runtime = LocalWorkflowRuntime(checkpointer=LocalCheckpointStore())
    state = {"solve_state": {"problem_id": "problem_1", "run_id": "run_1", "graph_version": 1}}
    runtime.before_node(state, "fixed_node")
    pending = runtime.after_node(
        state,
        "fixed_node",
        {"solve_state": {"current_step_id": "step_2"}},
    )
    assert pending.pending_writes
    restored = runtime.restore_latest("run_1")
    assert restored["solve_state"]["current_step_id"] == "step_2"


def test_context_layer_keeps_current_step_and_active_fact_under_history_pressure() -> None:
    builder = ContextBuilder()
    state = {
        "solve_state": {
            "problem_id": "problem_1",
            "run_id": "run_1",
            "current_step_id": "step_2",
            "plan_state": {
                "steps": {
                    "step_2": {"step_id": "step_2", "goal": "fixed local goal", "status": "active"}
                }
            },
            "fact_ledger": {
                "fact_1": {"fact_id": "fact_1", "status": "verified", "statement": "fixed fact"}
            },
            "conversation_messages": [{"role": "user", "content": "history " * 10000}],
        },
        "problem": "fixed original problem",
    }
    view = builder.build("solver", state, max_chars=2000)
    serialized = str(view.to_dict())
    assert "step_2" in serialized
    assert "fixed fact" in serialized


def test_graph_layer_rejects_stale_node_result() -> None:
    runtime = LocalWorkflowRuntime(checkpointer=LocalCheckpointStore())
    state = {"solve_state": {"problem_id": "problem_1", "run_id": "run_1", "graph_version": 4}}
    with pytest.raises(StaleStateError):
        runtime.commit_node_result(
            state,
            "fixed_node",
            {"solve_state": {"base_graph_version": 3, "current_step_id": "old_step"}},
        )


def test_replan_layer_runtime_error_does_not_record_failed_math_strategy() -> None:
    state = initial_solve_state({})
    state.update(
        {
            "current_strategy": "fixed_strategy",
            "active_hypothesis": "fixed hypothesis",
            "action_request_error": {"error_code": "PROTOCOL_PARSE_ERROR"},
        }
    )
    recovered = recover_node(_agent(_CountingDispatcher()), {"solve_state": state})
    assert recovered["solve_state"]["failed_strategies"] == []
    assert recovered["solve_state"]["failed_strategy_ledger"] == []


def test_finalize_layer_preserves_best_candidate_when_no_verifier_is_available() -> None:
    state = initial_solve_state({})
    state["best_available_candidates"] = [
        {"candidate_id": "candidate_1", "answer": "fixed answer", "contradicted": False}
    ]
    result = finalize_answer_node(
        SimpleNamespace(config=SimpleNamespace(enable_answer_formatter=False, enable_verifier=False)),
        {"problem": "fixed problem", "solve_state": state},
    )
    assert result["final_response"] == "fixed answer"
    assert result["trace"][0]["event_type"] == "answer_finalized"


def test_loop_layer_same_graph_signature_is_detectable_as_no_progress() -> None:
    manager = SolveGraphManager(None, problem="fixed problem")
    before = manager.signature()
    after = SolveGraphManager(manager.snapshot()).signature()
    assert before == after


def test_budget_layer_reports_zero_remaining_tool_calls_without_running_tool() -> None:
    state = {"current_step_id": "step_1", "step_tool_call_counts": {"step_1": 2}}
    assert remaining_tool_calls_for_state(state, max_step_tool_calls=2) == 0


def test_trace_layer_keeps_stable_object_identifiers_on_tool_failure() -> None:
    dispatcher = _CountingDispatcher(drop_result=True)
    result = execute_node(
        _agent(dispatcher),
        {"problem": "fixed input", "metadata": {"idx": 17}, "solve_state": _tool_state()},
    )
    trace = result["trace"][0]["content"]
    failed = trace["results"][0]
    assert failed["request_id"] == "request_1"
    assert failed["tool_name"] == "add_one"
    assert failed["error_code"] == "TOOL_RESULT_MISSING"

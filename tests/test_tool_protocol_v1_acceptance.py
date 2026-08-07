from __future__ import annotations

from copy import deepcopy
from types import SimpleNamespace

import pytest

from math_agent.agent_algorithms.openai_math.nodes.execute import execute_node
from math_agent.agent_algorithms.openai_math.nodes.recover import recover_node
from math_agent.agent_algorithms.openai_math.reasoning.action_parser import (
    parse_action_request,
)
from math_agent.agent_algorithms.openai_math.reasoning.tool_transactions import (
    ToolTransactionInvariantError,
    enforce_tool_transaction_invariants,
    mark_transactions_consumed,
    materialize_transaction,
    register_tool_intents,
    unconsumed_transaction_context,
)
from math_agent.agent_algorithms.openai_math.state import initial_solve_state


class _CountingDispatcher:
    def __init__(self) -> None:
        self.real_calls = 0

    def execute_many(self, requests, *, active_tools):
        self.real_calls += len(requests)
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


def _agent(dispatcher):
    return SimpleNamespace(
        tool_dispatcher=dispatcher,
        config=SimpleNamespace(max_step_tool_calls=2, enable_fallback_reason=False),
    )


def _base_state() -> dict:
    state = initial_solve_state({})
    state.update(
        {
            "current_step_id": "step_1",
            "active_tools": ["determinant"],
            "step_tool_call_counts": {"step_1": 0},
        }
    )
    return state


def _register(state: dict, *, request_id: str = "request_1"):
    updated, requests, error = register_tool_intents(
        state,
        [
            {
                "id": request_id,
                "tool_name": "determinant",
                "arguments": {"matrix": [[1, 0], [0, 1]]},
            }
        ],
        problem_id="problem_1",
        step_id="step_1",
        attempt_id="attempt_1",
        allowed_tools=["determinant"],
        remaining_tool_calls=2,
    )
    assert error == {}
    updated["pending_tool_requests"] = requests
    return updated, requests


def _execute(state: dict, dispatcher: _CountingDispatcher) -> dict:
    return execute_node(
        _agent(dispatcher),
        {"problem": "p", "metadata": {"idx": 1}, "solve_state": state},
    )["solve_state"]


def test_invariant_1_illegal_tool_intent_never_executes() -> None:
    dispatcher = _CountingDispatcher()
    state, requests, error = register_tool_intents(
        _base_state(),
        [{"id": "bad", "tool_name": "determinant", "arguments": []}],
        problem_id="p",
        step_id="step_1",
        attempt_id="attempt_1",
        allowed_tools=["determinant"],
        remaining_tool_calls=1,
    )
    assert error["error_code"] == "INVALID_ARGUMENTS"
    state["pending_tool_requests"] = requests
    _execute(state, dispatcher)
    assert dispatcher.real_calls == 0


def test_invariant_2_unavailable_tool_never_executes() -> None:
    dispatcher = _CountingDispatcher()
    state, requests, error = register_tool_intents(
        _base_state(),
        [{"id": "blocked", "tool_name": "solve_code_agent", "arguments": {}}],
        problem_id="p",
        step_id="step_1",
        attempt_id="attempt_1",
        allowed_tools=["determinant"],
        remaining_tool_calls=1,
    )
    assert error["error_code"] == "ACTION_NOT_ALLOWED"
    state["pending_tool_requests"] = requests
    _execute(state, dispatcher)
    assert dispatcher.real_calls == 0


def test_invariant_3_succeeded_tool_result_is_never_lost() -> None:
    dispatcher = _CountingDispatcher()
    state, requests = _register(_base_state())
    transaction_id = requests[0]["transaction_id"]
    result = _execute(state, dispatcher)
    transaction = result["tool_transactions"][transaction_id]
    assert transaction["status"] == "MATERIALIZED"
    assert transaction["raw_result"] == {"value": 75}
    assert result["tool_transaction_metrics"]["successful_tool_result_loss"] == 0


def test_invariant_4_succeeded_tool_always_has_artifact_or_fails_fatally() -> None:
    dispatcher = _CountingDispatcher()
    state, requests = _register(_base_state())
    transaction_id = requests[0]["transaction_id"]
    result = _execute(state, dispatcher)
    artifact_id = result["tool_transactions"][transaction_id]["artifact_id"]
    assert artifact_id in result["tool_artifacts"]
    assert result["tool_transaction_metrics"]["successful_tool_without_artifact"] == 0

    broken = deepcopy(result)
    broken["tool_transactions"][transaction_id]["status"] = "SUCCEEDED"
    broken["tool_transactions"][transaction_id]["artifact_id"] = ""
    with pytest.raises(ToolTransactionInvariantError) as exc_info:
        enforce_tool_transaction_invariants(broken)
    assert exc_info.value.error_code == "HARNESS_INVARIANT_VIOLATION"
    assert exc_info.value.retryable is False


def test_invariant_5_identical_successful_call_is_not_reexecuted() -> None:
    dispatcher = _CountingDispatcher()
    first, _ = _register(_base_state())
    first = _execute(first, dispatcher)
    repeated, requests = _register(first, request_id="request_2")
    assert requests[0]["reuse_transaction_id"]
    repeated = _execute(repeated, dispatcher)
    assert dispatcher.real_calls == 1
    assert repeated["tool_transaction_metrics"]["reuse_count"] == 1


def test_invariant_6_runtime_error_does_not_modify_mathematical_state() -> None:
    state = _base_state()
    state.update(
        {
            "fact_ledger": {"fact_1": {"status": "verified", "statement": "n > 0"}},
            "verified_conclusions": {"claim_1": "n > 0"},
            "root_obligations": [{"obligation_id": "root_1", "status": "open"}],
            "solution_graph": {"nodes": {"fact_1": {"status": "verified"}}, "edges": []},
            "action_request_error": {"error_code": "PROTOCOL_PARSE_ERROR"},
        }
    )
    mathematical_keys = (
        "fact_ledger",
        "verified_conclusions",
        "root_obligations",
        "solution_graph",
    )
    before = {key: deepcopy(state[key]) for key in mathematical_keys}
    recovered = recover_node(_agent(_CountingDispatcher()), {"solve_state": state})[
        "solve_state"
    ]
    after = {key: recovered[key] for key in mathematical_keys}
    assert after == before
    assert recovered["failed_strategies"] == []
    assert recovered["failed_strategy_ledger"] == []


def test_invariant_7_tool_result_does_not_enter_fact_ledger_directly() -> None:
    dispatcher = _CountingDispatcher()
    state = _base_state()
    state["fact_ledger"] = {
        "fact_seed": {"status": "verified", "statement": "input condition"}
    }
    before = deepcopy(state["fact_ledger"])
    state, _ = _register(state)
    result = _execute(state, dispatcher)
    assert result["fact_ledger"] == before
    artifact = next(iter(result["tool_artifacts"].values()))
    assert artifact["status"] == "candidate"
    assert artifact["usable_as_premise"] is False


def test_invariant_8_successful_artifact_enters_next_round_context() -> None:
    state, requests = _register(_base_state())
    transaction_id = requests[0]["transaction_id"]
    state, artifact, error = materialize_transaction(
        state,
        transaction_id,
        {
            "request_id": "request_1",
            "tool_name": "determinant",
            "status": "success",
            "result": {"value": 75},
            "result_type": "structured_result",
        },
    )
    assert error == {}
    next_context = unconsumed_transaction_context(state)
    assert next_context == [
        {
            "transaction_id": transaction_id,
            "artifact_id": artifact["artifact_id"],
            "request_id": "request_1",
            "tool_name": "determinant",
            "raw_result": {"value": 75},
            "status": "candidate",
            "usable_as_premise": False,
        }
    ]
    consumed = mark_transactions_consumed(state, [transaction_id])
    assert consumed["tool_transactions"][transaction_id]["status"] == "CONSUMED"


def test_submit_step_result_is_bound_to_host_owned_active_step() -> None:
    request, error = parse_action_request(
        {
            "parse_ok": True,
            "action_explicit": True,
            "action": "submit_step_result",
            "step_result": {
                "step_id": "stale_step",
                "result": "complete local proof",
                "status": "success",
            },
        },
        session_id="session_1",
        active_tools=[],
        available_tools=[],
        remaining_tool_calls=0,
        allowed_actions={"submit_step_result"},
        current_step_id="step_2",
    )

    assert error is None
    assert request.step_result["step_id"] == "step_2"
    assert request.step_result["_original_step_id"] == "stale_step"


def test_protocol_repair_placeholder_cannot_become_step_result() -> None:
    request, error = parse_action_request(
        {
            "parse_ok": True,
            "action_explicit": True,
            "action": "submit_step_result",
            "step_result": {
                "step_id": "step_1",
                "result": "Protocol repair response submitted; no mathematical claim added.",
                "status": "success",
            },
        },
        session_id="session_1",
        active_tools=[],
        available_tools=[],
        remaining_tool_calls=0,
        allowed_actions={"submit_step_result"},
        current_step_id="step_1",
    )

    assert request.step_result["step_id"] == "step_1"
    assert error is not None
    assert error.error_code == "PROTOCOL_PARSE_ERROR"


def test_missing_task_context_placeholder_cannot_become_step_result() -> None:
    request, error = parse_action_request(
        {
            "parse_ok": True,
            "action_explicit": True,
            "action": "submit_step_result",
            "step_result": {
                "step_id": "1",
                "result": "Step 1 is complete; awaiting proper task context to produce specific conclusion.",
                "status": "success",
            },
        },
        session_id="session_1",
        active_tools=[],
        available_tools=[],
        remaining_tool_calls=0,
        allowed_actions={"submit_step_result"},
        current_step_id="step_3",
    )

    assert request.step_result["step_id"] == "step_3"
    assert request.step_result["_original_step_id"] == "1"
    assert error is not None
    assert error.error_code == "PROTOCOL_PARSE_ERROR"

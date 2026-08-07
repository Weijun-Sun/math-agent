from __future__ import annotations

from types import SimpleNamespace

import pytest

from math_agent.agent_algorithms.openai_math.nodes.execute import execute_node
from math_agent.agent_algorithms.openai_math.nodes.recover import recover_node
from math_agent.agent_algorithms.openai_math.reasoning.tool_transactions import (
    ToolTransactionInvariantError,
    allowed_tools_for_state,
    assert_tool_transaction_invariants,
    enforce_tool_transaction_invariants,
    idempotency_key,
    mark_transactions_consumed,
    materialize_transaction,
    remaining_tool_calls_for_state,
    recover_step_submission_from_latest_artifact,
    register_tool_intents,
    unconsumed_transaction_context,
)
from math_agent.agent_algorithms.openai_math.state import initial_solve_state
from math_agent.mathmcp.tool_dispatcher import MathToolDispatcher


class _Dispatcher:
    def __init__(self, *, drop_result: bool = False, status: str = "success") -> None:
        self.calls = 0
        self.drop_result = drop_result
        self.status = status

    def execute_many(self, requests, *, active_tools):
        self.calls += len(requests)
        if self.drop_result:
            return []
        return [
            {
                "request_id": request["id"],
                "tool_name": request["tool_name"],
                "status": self.status,
                "result": (
                    {"status": "success", "result": "candidate lemma"}
                    if self.status == "llm_returned"
                    else {"value": 75}
                ),
                "result_type": "structured_result",
                "error": "",
                "error_type": "",
                "retryable": False,
            }
            for request in requests
        ]


def _registered_state(*, request_id: str = "request_1"):
    solve_state = initial_solve_state({})
    solve_state.update(
        {
            "current_step_id": "step_1",
            "active_tools": ["determinant"],
            "step_tool_call_counts": {"step_1": 0},
        }
    )
    request = {
        "id": request_id,
        "tool_name": "determinant",
        "arguments": {"matrix": [[1, 0], [0, 1]]},
    }
    solve_state, requests, error = register_tool_intents(
        solve_state,
        [request],
        problem_id="problem_1",
        step_id="step_1",
        attempt_id="attempt_1",
        allowed_tools=["determinant"],
        remaining_tool_calls=2,
    )
    assert error == {}
    solve_state["pending_tool_requests"] = requests
    return solve_state, requests


def _agent(dispatcher):
    return SimpleNamespace(
        tool_dispatcher=dispatcher,
        config=SimpleNamespace(max_step_tool_calls=2),
    )


def test_allowed_tool_gate_removes_disabled_and_budget_exhausted_tools() -> None:
    state = {
        "current_step_id": "step_1",
        "disabled_tools": ["solve_code_agent"],
        "step_tool_call_counts": {"step_1": 2},
    }
    assert allowed_tools_for_state(
        ["solve_local_goal", "solve_code_agent"],
        state,
        available_tools=["solve_local_goal", "solve_code_agent"],
        max_step_tool_calls=2,
    ) == []


def test_tool_budget_is_scoped_to_the_active_step() -> None:
    state = {
        "current_step_id": "step_2",
        "step_tool_call_counts": {"step_1": 2, "step_2": 0},
    }

    assert allowed_tools_for_state(
        ["solve_local_goal"],
        state,
        available_tools=["solve_local_goal"],
        max_step_tool_calls=2,
    ) == ["solve_local_goal"]


def test_negative_step_tool_limit_disables_the_quota() -> None:
    state = {
        "current_step_id": "step_1",
        "step_tool_call_counts": {"step_1": 10_000},
    }

    assert allowed_tools_for_state(
        ["solve_local_goal"],
        state,
        available_tools=["solve_local_goal"],
        max_step_tool_calls=-1,
    ) == ["solve_local_goal"]
    assert remaining_tool_calls_for_state(
        state,
        max_step_tool_calls=-1,
    ) is None


def test_tool_intent_registers_validated_transaction_with_scoped_key() -> None:
    state, requests = _registered_state()
    request = requests[0]
    transaction = state["tool_transactions"][request["transaction_id"]]

    assert transaction["status"] == "VALIDATED"
    assert transaction["problem_id"] == "problem_1"
    assert transaction["step_id"] == "step_1"
    assert transaction["attempt_id"] == "attempt_1"
    assert transaction["idempotency_key"] == idempotency_key(
        problem_id="problem_1",
        step_id="step_1",
        attempt_id="attempt_1",
        tool_name="determinant",
        arguments={"matrix": [[1, 0], [0, 1]]},
    )
    assert state["tool_transaction_metrics"]["transaction_count"] == 1


def test_unavailable_tool_and_bad_fact_reference_never_register() -> None:
    state = initial_solve_state({})
    updated, requests, error = register_tool_intents(
        state,
        [{"id": "r1", "tool_name": "solve_code_agent", "arguments": {}}],
        problem_id="p",
        step_id="s",
        attempt_id="a",
        allowed_tools=["solve_local_goal"],
        remaining_tool_calls=1,
    )
    assert requests == []
    assert error["error_code"] == "ACTION_NOT_ALLOWED"
    assert error["increments_math_failure"] is False
    assert updated.get("tool_transactions", {}) == {}

    updated, requests, error = register_tool_intents(
        state,
        [
            {
                "id": "r3",
                "tool_name": "solve_local_goal",
                "arguments": {"expected_output": "The final answer is 75"},
            }
        ],
        problem_id="p",
        step_id="s",
        attempt_id="a",
        allowed_tools=["solve_local_goal"],
        remaining_tool_calls=1,
    )
    assert requests == []
    assert error["error_code"] == "TOOL_EVIDENCE_INVALID"
    assert updated.get("tool_transactions", {}) == {}

    updated, requests, error = register_tool_intents(
        state,
        [
            {
                "id": "r2",
                "tool_name": "solve_local_goal",
                "arguments": {"fact_ids": ["missing_fact"]},
            }
        ],
        problem_id="p",
        step_id="s",
        attempt_id="a",
        allowed_tools=["solve_local_goal"],
        remaining_tool_calls=1,
    )
    assert requests == []
    assert error["error_code"] == "DEPENDENCY_INVALID"
    assert updated.get("tool_transactions", {}) == {}


def test_successful_transaction_is_materialized_and_consumed() -> None:
    state, requests = _registered_state()
    transaction_id = requests[0]["transaction_id"]
    state, artifact, error = materialize_transaction(
        state,
        transaction_id,
        {
            "request_id": "request_1",
            "tool_name": "determinant",
            "status": "success",
            "result": 75,
            "result_type": "integer",
        },
    )
    assert error == {}
    assert artifact["status"] == "candidate"
    assert artifact["usable_as_premise"] is False
    assert state["tool_transactions"][transaction_id]["status"] == "MATERIALIZED"
    assert assert_tool_transaction_invariants(state) == []

    context = unconsumed_transaction_context(state)
    assert context[0]["artifact_id"] == artifact["artifact_id"]
    state = mark_transactions_consumed(state, [transaction_id])
    assert state["tool_transactions"][transaction_id]["status"] == "CONSUMED"
    assert state["tool_transaction_metrics"]["consumed_count"] == 1


def test_latest_tool_artifact_can_be_recovered_as_one_step_candidate() -> None:
    state, requests = _registered_state()
    transaction_id = requests[0]["transaction_id"]
    state, artifact, error = materialize_transaction(
        state,
        transaction_id,
        {
            "request_id": "request_1",
            "tool_name": "determinant",
            "status": "success",
            "result": {"result": "A complete local derivation.", "status": "uncertain"},
        },
    )
    assert error == {}

    recovered, step_result = recover_step_submission_from_latest_artifact(
        state,
        step_id="step_1",
    )

    assert step_result["result"] == "A complete local derivation."
    assert step_result["source_tool_artifact_id"] == artifact["artifact_id"]
    assert step_result["status"] == "success"
    _, repeated = recover_step_submission_from_latest_artifact(
        recovered,
        step_id="step_1",
    )
    assert repeated == {}


def test_recovery_never_replays_an_older_tool_artifact() -> None:
    state = {
        "tool_artifacts": {
            "old": {
                "artifact_id": "old",
                "step_id": "step_1",
                "status": "candidate",
                "raw_result": {"result": "old result"},
            },
            "new": {
                "artifact_id": "new",
                "step_id": "step_1",
                "status": "candidate",
                "raw_result": {"result": "new result"},
            },
        },
        "auto_submitted_tool_artifact_ids": ["new"],
    }

    _, step_result = recover_step_submission_from_latest_artifact(
        state,
        step_id="step_1",
    )

    assert step_result == {}


def test_request_id_cannot_be_reused_for_different_arguments() -> None:
    state, _ = _registered_state(request_id="same_request")
    updated, requests, error = register_tool_intents(
        state,
        [
            {
                "id": "same_request",
                "tool_name": "determinant",
                "arguments": {"matrix": [[2, 0], [0, 2]]},
            }
        ],
        problem_id="problem_1",
        step_id="step_1",
        attempt_id="attempt_1",
        allowed_tools=["determinant"],
        remaining_tool_calls=2,
    )
    assert requests == []
    assert error["error_code"] == "INVALID_ARGUMENTS"
    assert len(updated["tool_transactions"]) == 1


def test_execute_materializes_success_and_reuses_idempotent_request() -> None:
    dispatcher = _Dispatcher()
    state, _ = _registered_state()
    first = execute_node(
        _agent(dispatcher),
        {"problem": "p", "metadata": {"idx": 1}, "solve_state": state},
    )["solve_state"]
    assert dispatcher.calls == 1
    assert len(first["tool_artifacts"]) == 1
    assert first["tool_transaction_metrics"]["successful_tool_result_loss"] == 0
    assert first["tool_transaction_metrics"]["successful_tool_without_artifact"] == 0
    assert first["tool_transaction_metrics"]["unavailable_tool_execution"] == 0
    evidence = next(iter(first["tool_evidence"].values()))
    assert evidence["artifact_id"]
    assert evidence["transaction_id"]

    repeated, requests, error = register_tool_intents(
        first,
        [
            {
                "id": "request_2",
                "tool_name": "determinant",
                "arguments": {"matrix": [[1, 0], [0, 1]]},
            }
        ],
        problem_id="problem_1",
        step_id="step_1",
        attempt_id="attempt_1",
        allowed_tools=["determinant"],
        remaining_tool_calls=1,
    )
    assert error == {}
    assert requests[0]["reuse_transaction_id"]
    repeated["pending_tool_requests"] = requests
    second = execute_node(
        _agent(dispatcher),
        {"problem": "p", "metadata": {"idx": 1}, "solve_state": repeated},
    )["solve_state"]
    assert dispatcher.calls == 1
    assert len(second["tool_artifacts"]) == 1
    assert second["tool_transaction_metrics"]["reuse_count"] == 1


def test_missing_dispatcher_result_becomes_typed_failed_transaction() -> None:
    dispatcher = _Dispatcher(drop_result=True)
    state, requests = _registered_state()
    transaction_id = requests[0]["transaction_id"]
    result = execute_node(
        _agent(dispatcher),
        {"problem": "p", "metadata": {"idx": 1}, "solve_state": state},
    )
    transaction = result["solve_state"]["tool_transactions"][transaction_id]
    assert transaction["status"] == "FAILED"
    assert transaction["error_code"] == "TOOL_RESULT_MISSING"
    trace_result = result["trace"][0]["content"]["results"][0]
    assert trace_result["error_code"] == "TOOL_RESULT_MISSING"
    evidence = next(iter(result["solve_state"]["tool_evidence"].values()))
    assert evidence["error_code"] == "TOOL_RESULT_MISSING"
    assert result["solve_state"]["tool_artifacts"] == {}


def test_model_assisted_success_is_candidate_not_verified_evidence() -> None:
    dispatcher = _Dispatcher(status="llm_returned")
    state = initial_solve_state({})
    state.update(
        {
            "current_step_id": "step_1",
            "active_tools": ["solve_local_goal"],
            "step_tool_call_counts": {"step_1": 0},
        }
    )
    state, requests, error = register_tool_intents(
        state,
        [
            {
                "id": "helper_1",
                "tool_name": "solve_local_goal",
                "arguments": {"local_goal": "prove a lemma"},
            }
        ],
        problem_id="problem_1",
        step_id="step_1",
        attempt_id="attempt_1",
        allowed_tools=["solve_local_goal"],
        remaining_tool_calls=2,
    )
    assert error == {}
    state["pending_tool_requests"] = requests
    result = execute_node(
        _agent(dispatcher),
        {"problem": "p", "metadata": {"idx": 1}, "solve_state": state},
    )["solve_state"]
    evidence = next(iter(result["tool_evidence"].values()))
    artifact = next(iter(result["tool_artifacts"].values()))
    assert evidence["verified"] is False
    assert evidence["usable"] is False
    assert artifact["status"] == "candidate"
    assert artifact["usable_as_premise"] is False


def test_runtime_action_error_does_not_enter_failed_strategy_ledger() -> None:
    solve_state = initial_solve_state({})
    solve_state.update(
        {
            "current_strategy": "potential_function",
            "active_hypothesis": "Phi decreases",
            "action_request_error": {"error_code": "PROTOCOL_PARSE_ERROR"},
        }
    )
    agent = SimpleNamespace(config=SimpleNamespace(enable_fallback_reason=False))
    recovered = recover_node(agent, {"solve_state": solve_state})["solve_state"]
    assert recovered["failed_strategies"] == []
    assert recovered["failed_strategy_ledger"] == []


def test_dispatcher_failures_always_have_canonical_error_code() -> None:
    dispatcher = MathToolDispatcher()
    result = dispatcher.execute(
        {"id": "bad", "tool_name": "missing_tool", "arguments": {}},
        active_tools=[],
    ).to_dict()
    assert result["status"] == "failed"
    assert result["error_code"] == "TOOL_NOT_FOUND"


def test_invariant_detects_success_without_artifact() -> None:
    state = {
        "tool_transactions": {
            "tx_bad": {
                "transaction_id": "tx_bad",
                "status": "SUCCEEDED",
                "raw_result": 75,
                "artifact_id": "",
            }
        },
        "tool_artifacts": {},
    }
    errors = assert_tool_transaction_invariants(state)
    assert errors[0]["error_code"] == "HARNESS_INVARIANT_VIOLATION"
    assert errors[0]["increments_math_failure"] is False
    with pytest.raises(ToolTransactionInvariantError):
        enforce_tool_transaction_invariants(state)

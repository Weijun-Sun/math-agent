from __future__ import annotations

import pytest

from math_agent.tool_protocol import (
    LocalToolCallRequest,
    LocalToolDefinition,
    LocalToolRegistry,
    LocalToolRuntime,
    ToolProtocolError,
)
from math_agent.mathmcp.tool_dispatcher import MathToolDispatcher


def _runtime(counter: list[int] | None = None, *, output_schema=None) -> LocalToolRuntime:
    calls = counter if counter is not None else []

    def add(value: int) -> dict[str, int]:
        calls.append(1)
        return {"value": value + 1}

    return LocalToolRuntime(LocalToolRegistry([
        LocalToolDefinition(
            name="add_one",
            title="Add one",
            description="Add one to an integer.",
            input_schema={"type": "object", "properties": {"value": {"type": "integer"}}, "required": ["value"], "additionalProperties": False},
            output_schema=output_schema,
            executor=add,
        )
    ]))


def _request(value=1):
    return {"request_id": "r1", "tool_call_id": "c1", "name": "add_one", "arguments": {"value": value}, "meta": {"problem_id": "p", "step_id": "s", "attempt_id": "a"}}


def test_golden_path_creates_artifact_and_next_context() -> None:
    runtime = _runtime()
    result = runtime.execute(_request())
    assert result.is_error is False
    artifact_id = result.meta["artifact_id"]
    assert runtime.artifacts[artifact_id].raw_result == {"value": 2}
    assert runtime.context_for(problem_id="p", step_id="s")[0]["artifact_id"] == artifact_id
    assert {event.event_type for event in runtime.events} >= {
        "TOOL_CALL_RECEIVED", "TOOL_CALL_VALIDATED", "TOOL_EXECUTION_STARTED", "TOOL_ARTIFACT_CREATED"
    }


def test_unknown_tool_and_bad_arguments_never_execute() -> None:
    calls: list[int] = []
    runtime = _runtime(calls)
    with pytest.raises(ToolProtocolError) as unknown:
        runtime.execute({**_request(), "name": "missing"})
    assert unknown.value.error_code == "UNKNOWN_TOOL"
    with pytest.raises(ToolProtocolError) as invalid:
        runtime.execute({**_request(), "arguments": {"value": "1"}})
    assert invalid.value.error_code == "INVALID_ARGUMENTS"
    assert calls == []


def test_same_scoped_call_is_idempotent() -> None:
    calls: list[int] = []
    runtime = _runtime(calls)
    first = runtime.execute(_request())
    second = runtime.execute({**_request(), "request_id": "r2", "tool_call_id": "c2"})
    assert first.meta["artifact_id"] == second.meta["artifact_id"]
    assert second.meta["cached"] is True
    assert len(calls) == 1


def test_top_level_tool_choice_is_not_a_local_call_field() -> None:
    runtime = _runtime()
    with pytest.raises(ToolProtocolError) as error:
        runtime.execute({**_request(), "tool_choice": "required"})
    assert error.value.error_code == "INVALID_REQUEST"


def test_execution_error_is_result_and_not_math_error() -> None:
    def explode(value: int):
        raise RuntimeError("boom")

    runtime = LocalToolRuntime(LocalToolRegistry([LocalToolDefinition("explode", "Explode", "", {"type": "object", "properties": {"value": {"type": "integer"}}, "required": ["value"]}, executor=explode)]))
    result = runtime.execute(_request() | {"name": "explode"})
    assert result.is_error is True
    assert result.meta["error"]["affects_math_state"] is False
    assert runtime.artifacts == {}


def test_output_schema_failure_does_not_create_artifact() -> None:
    runtime = _runtime(output_schema={"type": "object", "required": ["answer"], "properties": {"answer": {"type": "integer"}}})
    result = runtime.execute(_request())
    assert result.is_error is True
    assert result.meta["error"]["error_code"] == "OUTPUT_SCHEMA_VIOLATION"
    assert runtime.artifacts == {}


def test_stale_graph_request_is_rejected_before_execution() -> None:
    runtime = _runtime()
    runtime.set_graph_version(4)
    with pytest.raises(ToolProtocolError) as error:
        runtime.execute({**_request(), "meta": {**_request()["meta"], "graph_version": 3}})
    assert error.value.error_code == "STALE_GRAPH_VERSION"


def test_allowed_tools_gate_rejects_without_calling_executor() -> None:
    calls: list[int] = []
    runtime = _runtime(calls)
    with pytest.raises(ToolProtocolError) as error:
        runtime.execute({**_request(), "meta": {**_request()["meta"], "allowed_tools": []}})
    assert error.value.error_code == "TOOL_NOT_ALLOWED"
    assert calls == []


def test_dispatcher_exports_same_registry_without_fake_output_schema() -> None:
    dispatcher = MathToolDispatcher()
    definitions = dispatcher.local_tool_definitions()
    determinant = next(item for item in definitions if item["name"] == "determinant")
    assert determinant["inputSchema"]["type"] == "object"
    assert "outputSchema" not in determinant
    assert "tool_choice" not in determinant

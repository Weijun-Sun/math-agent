from __future__ import annotations

import json

import pytest

from math_agent.agent_algorithms.openai_math.config import AgentConfig
from math_agent.agent_algorithms.openai_math.solver import OpenAIMathSolver
from math_agent.agent_algorithms.openai_math.runtime import (
    ContextBuilder,
    LocalCheckpointStore,
    LocalMemoryStore,
    LocalWorkflowRuntime,
    SolveStateSnapshot,
    StaleStateError,
    StateReducerError,
    reduce_solve_state,
)
from math_agent.agent_algorithms.openai_math.state import (
    reset_runtime_event_sink,
    set_runtime_event_sink,
)


def _state() -> dict:
    return {
        "problem": "original problem",
        "problem_id": "p1",
        "run_id": "r1",
        "graph_version": 1,
        "current_step_id": "step_1",
        "root_obligations": [{"id": "goal_1", "status": "open"}],
        "fact_ledger": {"f1": {"fact_id": "f1", "status": "verified", "statement": "x=1"}},
        "tool_artifacts": {},
        "plan_state": {"steps": {"step_1": {"id": "step_1", "goal": "derive x", "status": "active"}}},
        "conversation_messages": [{"role": "assistant", "content": "raw history"}],
    }


def test_reducer_preserves_identity_and_appends_history() -> None:
    state = reduce_solve_state(_state(), {"failed_strategy_ledger": [{"method": "m1"}]})
    state = reduce_solve_state(state, {"failed_strategy_ledger": [{"method": "m1"}, {"method": "m2"}]})
    assert state["problem_id"] == "p1"
    assert len(state["failed_strategy_ledger"]) == 2
    assert state["identity"]["run_id"] == "r1"
    with pytest.raises(StateReducerError):
        reduce_solve_state(state, {"problem_id": "other"})


def test_runtime_error_cannot_mutate_math_channels() -> None:
    with pytest.raises(StateReducerError):
        reduce_solve_state(
            _state(),
            {
                "runtime_error": {"error_code": "TIMEOUT"},
                "fact_ledger": {},
            },
        )


@pytest.mark.parametrize(
    "error_code",
    [
        "TOOL_EXECUTION_FAILED",
        "TOOL_RESULT_MISSING",
        "TOOL_NOT_ACTIVE",
        "BUDGET_EXHAUSTED",
        "HARNESS_INVARIANT_VIOLATION",
    ],
)
def test_tool_runtime_errors_cannot_mutate_math_channels(error_code: str) -> None:
    with pytest.raises(StateReducerError):
        reduce_solve_state(
            _state(),
            {
                "runtime_error": {"error_code": error_code},
                "fact_ledger": {},
                "solution_graph": {},
            },
        )


def test_checkpoint_round_trip_and_version_lookup(tmp_path) -> None:
    store = LocalCheckpointStore(tmp_path)
    first = SolveStateSnapshot.from_state(_state(), current_node="route")
    store.save(first)
    restored = LocalCheckpointStore(tmp_path).load_latest("r1")
    assert restored is not None
    assert restored.state["problem"] == "original problem"
    assert store.load_version("r1", 1).checkpoint_id == first.checkpoint_id
    assert json.loads((tmp_path / next(iter(tmp_path.iterdir())).name).read_text(encoding="utf-8").splitlines()[0])["run_id"] == "r1"


def test_pending_write_replays_without_rerunning_node() -> None:
    runtime = LocalWorkflowRuntime(checkpointer=LocalCheckpointStore())
    state = {"solve_state": _state(), "metadata": {"idx": "p1"}}
    runtime.before_node(state, "reason")
    pending = runtime.after_node(
        state,
        "reason",
        {"solve_state": {"current_step_id": "step_2", "graph_version": 2}},
    )
    restored = runtime.restore_latest("r1")
    assert restored is not None
    assert restored["solve_state"]["current_step_id"] == "step_2"
    assert pending.pending_writes


def test_new_node_boundary_supersedes_old_pending_write() -> None:
    runtime = LocalWorkflowRuntime(checkpointer=LocalCheckpointStore())
    state = {"solve_state": _state(), "metadata": {"idx": "p1"}}
    runtime.before_node(state, "reason")
    runtime.after_node(
        state,
        "reason",
        {"solve_state": {"current_step_id": "step_2", "graph_version": 2}},
    )
    committed = {
        "solve_state": {
            **_state(),
            "current_step_id": "step_2",
            "graph_version": 2,
        },
        "metadata": {"idx": "p1"},
    }
    runtime.before_node(committed, "verify_step")

    latest = runtime.latest("r1")
    assert latest is not None
    assert latest.current_node == "verify_step"
    assert latest.pending_writes == []
    assert runtime.restore_latest("r1")["solve_state"]["current_step_id"] == "step_2"


def test_stale_graph_checkpoint_cannot_replace_newer_state() -> None:
    store = LocalCheckpointStore()
    newer_state = {"solve_state": {**_state(), "graph_version": 4, "current_step_id": "step_4"}}
    older_state = {"solve_state": {**_state(), "graph_version": 2, "current_step_id": "old"}}
    store.save_state(newer_state, run_id="r1", problem_id="p1", current_node="new")
    store.save_state(older_state, run_id="r1", problem_id="p1", current_node="stale")
    latest = store.load_latest("r1")
    assert latest is not None
    assert latest.graph_version == 4
    assert latest.current_node == "new"


def test_context_views_are_role_specific_and_bounded() -> None:
    builder = ContextBuilder()
    state = {"solve_state": _state(), "problem": "original problem"}
    solver = builder.build("solver", state)
    planner = builder.build("planner", state)
    assert "original_problem" not in solver.payload
    assert planner.payload["original_problem"] == "original problem"
    assert "conversation_messages" not in solver.payload
    assert len(solver.messages) == 1


def test_memory_store_is_separate_and_persistent(tmp_path) -> None:
    store = LocalMemoryStore(tmp_path)
    store.put("skills", "finite-state", {"method": "BFS"}, metadata={"source": "test"})
    assert store.get("skills", "finite-state").value["method"] == "BFS"
    assert store.search("skills", "finite state BFS")[0].key == "finite-state"

    restored = LocalMemoryStore(tmp_path)
    record = restored.get("skills", "finite-state")
    assert record is not None
    assert record.metadata["source"] == "test"


def test_node_commit_is_reduced_versioned_and_checkpointed() -> None:
    runtime = LocalWorkflowRuntime(checkpointer=LocalCheckpointStore())
    state = {"solve_state": {**_state(), "graph_version": 4}}
    runtime.before_node(state, "reason")
    committed = runtime.commit_node_result(
        state,
        "reason",
        {
            "solve_state": {
                "current_step_id": "step_2",
                "graph_version": 1,
            },
            "event_log": [],
        },
    )
    runtime.after_node(state, "reason", committed)

    assert committed["solve_state"]["graph_version"] == 5
    assert committed["solve_state"]["current_step_id"] == "step_2"
    assert committed["event_log"][-1]["event_type"] == "state_committed"
    restored = runtime.restore_latest("r1")
    assert restored["solve_state"]["graph_version"] == 5
    assert restored["solve_state"]["current_step_id"] == "step_2"


def test_runtime_boundary_events_are_emitted_to_live_sink() -> None:
    events: list[tuple[str, dict]] = []

    def sink(event_type: str, **content):
        events.append((event_type, content))

    token = set_runtime_event_sink(sink)
    try:
        runtime = LocalWorkflowRuntime(checkpointer=LocalCheckpointStore())
        state = {"solve_state": {**_state(), "graph_version": 4}}
        runtime.before_node(state, "reason")
        committed = runtime.commit_node_result(
            state,
            "reason",
            {"solve_state": {"current_step_id": "step_2"}, "event_log": []},
        )
        runtime.after_node(state, "reason", committed)
        runtime.save_final(committed)
    finally:
        reset_runtime_event_sink(token)

    names = [name for name, _ in events]
    assert names.count("checkpoint_saved") == 2
    assert "state_committed" in names
    assert "pending_write" in names
    committed_event = next(content for name, content in events if name == "state_committed")
    assert committed_event["graph_version_before"] == 4
    assert committed_event["graph_version_after"] == 5


def test_stale_node_result_cannot_overwrite_committed_state() -> None:
    runtime = LocalWorkflowRuntime(checkpointer=LocalCheckpointStore())
    state = {"solve_state": {**_state(), "graph_version": 7}}
    try:
        runtime.commit_node_result(
            state,
            "reason",
            {"solve_state": {"base_graph_version": 6, "current_step_id": "old"}},
        )
    except StaleStateError:
        pass
    else:
        raise AssertionError("stale node output should be rejected")


def test_context_excludes_superseded_and_rejected_evidence() -> None:
    builder = ContextBuilder()
    state = {
        "solve_state": {
            **_state(),
            "current_step_id": "step_1",
            "plan_state": {"steps": {"step_1": {"step_id": "step_1"}}},
            "fact_ledger": {
                "good": {"fact_id": "good", "status": "verified", "result": "MAGIC_FACT_38172"},
                "old": {"fact_id": "old", "status": "superseded", "result": "OLD"},
            },
            "tool_artifacts": {
                "usable": {"artifact_id": "usable", "step_id": "step_1", "status": "usable", "content": "KEEP"},
                "bad": {"artifact_id": "bad", "step_id": "step_1", "status": "rejected", "content": "DROP"},
            },
        }
    }
    view = builder.build("solver", state)
    serialized = str(view.to_dict())
    assert "MAGIC_FACT_38172" in serialized
    assert "OLD" not in serialized
    assert "DROP" not in serialized


def test_solver_resumes_from_checkpointed_node_after_workflow_failure(tmp_path) -> None:
    class _NoopClient:
        def chat(self, **kwargs):
            del kwargs
            return {"choices": [{"message": {"content": "ok", "tool_calls": []}}]}

    class _FailOnceWorkflow:
        def __init__(self) -> None:
            self.calls = 0

        def invoke(self, state, config=None):
            del config
            self.calls += 1
            if self.calls == 1:
                raise RuntimeError("injected node failure")
            assert state["resume_node"] == "reason"
            return {
                **state,
                "final_response": "recovered",
                "structured_result": {"answer": "recovered"},
            }

    solver = OpenAIMathSolver(
        _NoopClient(),
        AgentConfig(max_checkpoint_recovery_attempts=1),
    )
    workflow = _FailOnceWorkflow()
    solver._workflow = workflow
    metadata = {
        "idx": "resume-test",
        "run_id": "resume-run",
        "checkpoint_dir": str(tmp_path),
    }
    seed = solver._initial_graph_state("seed problem", metadata)
    LocalCheckpointStore(tmp_path).save_state(
        seed,
        run_id="resume-run",
        problem_id="resume-test",
        current_node="reason",
        source="node_boundary",
    )

    result = solver.solve("seed problem", metadata)

    assert workflow.calls == 2
    assert result["final_response"] == "recovered"
    assert any(
        event.get("event_type") == "checkpoint_restored"
        for event in result["event_log"]
    )

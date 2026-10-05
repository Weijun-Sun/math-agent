from __future__ import annotations

from main import (
    _PERSISTED_RUNTIME_EVENTS,
    _RESULT_EVENT_STAGES,
    _RESULT_TRACE_EVENTS,
    load_progress_trace,
    write_event,
)
from math_agent.agent_algorithms.state import (
    normalize_node_result,
    reset_runtime_event_sink,
    render_trace,
    set_runtime_event_sink,
)


def test_result_event_catalog_has_one_source_of_truth() -> None:
    assert _RESULT_TRACE_EVENTS == frozenset(_RESULT_EVENT_STAGES)


def test_result_event_catalog_contains_current_pipeline_events() -> None:
    expected = {
        "initial_reason_started",
        "initial_reason_finished",
        "reason_started",
        "reason_finished",
        "reasoner_tool_call_requested",
        "reasoner_tool_request_rejected",
        "reasoner_tool_execution_started",
        "reasoner_tool_execution_completed",
        "reasoner_tool_result_attached",
        "reasoner_interaction_started",
        "reasoner_interaction_completed",
        "reasoner_empty_response_retry",
        "reasoner_repeated_response_retry",
        "coverage_check_started",
        "coverage_check_completed",
        "macro_control_started",
        "macro_control_updated",
        "macro_control_failed",
        "compute_completed",
        "compute_tool_started",
        "compute_tool_completed",
        "answer_formatted",
        "answer_format_blocked",
        "answer_finalized",
        "final_submission_blocked",
        "finalization_blocked",
    }
    assert expected <= _RESULT_TRACE_EVENTS
    assert "request_started" not in _RESULT_TRACE_EVENTS
    assert "request_started" in _PERSISTED_RUNTIME_EVENTS


def test_result_event_catalog_excludes_removed_pipeline_events() -> None:
    removed = {
        "reason_request_started",
        "reason_request_returned",
        "reason_round_completed",
        "reasoning_artifact_submitted",
        "reasoning_context_assembled",
        "reasoning_coverage_checked",
        "reasoning_compaction_started",
        "reasoning_compressor_completed",
        "reasoning_compaction_completed",
        "coverage_checked",
        "coverage_check_unavailable",
        "compute_tool_reused",
        "compute_tool_skipped",
        "compute_tool_stale_after_deadline",
        "answer_unavailable",
    }
    assert removed.isdisjoint(_RESULT_TRACE_EVENTS)


def test_trace_keeps_current_reason_event_and_filters_removed_event(tmp_path) -> None:
    item = {"idx": 7}
    write_event(tmp_path, item, "reason_finished", round=2)
    write_event(tmp_path, item, "reasoning_compaction_completed", round=2)

    trace = load_progress_trace(tmp_path, item)

    assert [entry["event_type"] for entry in trace] == ["reason_finished"]
    assert trace[0]["step"] == "推理者"


def test_transport_diagnostics_are_persisted_but_not_repeated_in_result_trace(tmp_path) -> None:
    item = {"idx": 8}
    write_event(tmp_path, item, "request_started", request_number=1)
    write_event(tmp_path, item, "reason_started", round=1)

    persisted = (tmp_path / "8.events.jsonl").read_text(encoding="utf-8")
    trace = load_progress_trace(tmp_path, item)

    assert "request_started" in persisted
    assert [entry["event_type"] for entry in trace] == ["reason_started"]


def test_readable_trace_references_reasoning_messages_instead_of_copying_output() -> None:
    trace = render_trace([{
        "stage": "reason",
        "event_type": "reason_finished",
        "content": {"round": 2, "output": "a long mathematical response"},
    }])

    assert "output" not in trace[0]["content"]
    assert trace[0]["content"]["assistant_message_ref"] == "reasoning_round_0002"
    assert trace[0]["content"]["output_chars"] == 28


def test_formal_trace_keeps_live_event_without_emitting_it_twice() -> None:
    observed: list[str] = []
    token = set_runtime_event_sink(lambda event_type, **content: observed.append(event_type))
    try:
        result = normalize_node_result(
            {
                "trace": [
                    {
                        "stage": "reason",
                        "event_type": "reason_started",
                        "content": {"round": 2},
                        "runtime_emitted": True,
                    }
                ]
            },
            {"event_log": []},
            node="reason",
        )
    finally:
        reset_runtime_event_sink(token)

    assert observed == []
    assert result["event_log"][0]["event_type"] == "reason_started"
    assert "runtime_emitted" not in result["event_log"][0]

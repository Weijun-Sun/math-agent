import json

from experiment.math_heuristic_process_audit import audit


def test_compressed_history_does_not_hide_recovered_calls_or_count_model_mentions_as_persistence(tmp_path):
    result = {
        "idx": 0,
        "final_response": "We need count the remaining cases.",
        "reasoning_messages": [{"role": "assistant", "content": "I saw a <math_heuristic_hint> earlier."}],
        "compute_integrity": {"tool_trace": [
            {"call_id": "native_1", "name": "compute_agent", "result": {"status": "success"}},
            {"call_id": "native_2", "name": "compute_agent", "result": {"status": "error", "rejection_reason": "timeout"}},
            {"call_id": "recovered_compute_call_1", "name": "compute_agent", "result": {"status": "success"}},
        ]},
    }
    (tmp_path / "0.json").write_text(json.dumps(result), encoding="utf-8")
    report = audit(tmp_path)
    assert report["native_call_count"] == 2
    assert report["content_recovered_call_count"] == 1
    assert report["persisted_hint_messages"] == 0
    assert report["assistant_hint_mentions"] == 1
    assert report["unfinished_submissions"] == 1
    assert report["records"][0]["compute_failures"] == {"timeout": 1}

from __future__ import annotations

from llm_client import _response_summary, classify_error


def test_response_summary_distinguishes_empty_content_from_other_message_fields() -> None:
    summary = _response_summary(
        {
            "id": "response-123",
            "model": "test-model",
            "system_fingerprint": "fingerprint",
            "choices": [
                {
                    "finish_reason": "stop",
                    "message": {
                        "role": "assistant",
                        "content": "",
                        "reasoning_content": "internal reasoning text",
                        "refusal": None,
                        "tool_calls": [],
                    },
                }
            ],
            "usage": {
                "prompt_tokens": 100,
                "completion_tokens": 0,
                "total_tokens": 100,
                "completion_tokens_details": {"reasoning_tokens": 0},
            },
        }
    )

    assert summary["response_id"] == "response-123"
    assert summary["finish_reason"] == "stop"
    assert summary["content_chars"] == 0
    assert summary["reasoning_content_chars"] == len("internal reasoning text")
    assert summary["tool_call_count"] == 0
    assert summary["response_state"] == "empty_stop_zero_completion"
    assert summary["usage"]["completion_tokens"] == 0
    assert "reasoning_content" in summary["message_fields"]


def test_context_quota_failures_have_a_distinct_category() -> None:
    assert classify_error(RuntimeError("Error code: -20080 input tokens quota exceeded")) == "context_limit"


def test_provider_frequency_code_is_classified_for_retry() -> None:
    error = RuntimeError(
        "Error code: 400 - {'error': {'type': 'invalid_request_error', "
        "'code': '-20048', 'message': 'request too frequent'}}"
    )
    assert classify_error(error) == "rate_limit"

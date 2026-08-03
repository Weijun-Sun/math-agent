from math_agent.agent_algorithms.openai_math.reasoning.conversation import assistant_message
from math_agent.schemas.model_response_adapter import ModelResponse, ModelToolCall


def test_malformed_native_arguments_are_not_replayed():
    response = ModelResponse(
        content="tool arguments were malformed",
        tool_calls=[
            ModelToolCall(
                call_id="bad",
                name="solve_local_goal",
                raw_arguments='{"expected_output": "bad"}',
                argument_parse_error="invalid control character",
            )
        ],
    )

    message = assistant_message(response)

    assert message["role"] == "assistant"
    assert "tool_calls" not in message
    assert message["content"] == "tool arguments were malformed"

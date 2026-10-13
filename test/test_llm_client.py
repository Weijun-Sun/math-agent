"""Local SDK transport contract, replacing obsolete requests.post tests."""
from unittest.mock import patch
from llm_client import InternChatClient


def test_forwards_options_and_preserves_native_tool_message():
    response = {"choices": [{"finish_reason": "tool_calls", "message": {
        "role": "assistant", "content": "", "tool_calls": [{"id": "c1", "type": "function",
            "function": {"name": "calculate", "arguments": '{"x":2}'}}]}}]}
    messages = [{"role": "user", "content": "Compute."}]
    tool = {"type": "function", "function": {"name": "calculate", "parameters": {"type": "object"}}}
    with patch("llm_client.InternSDKClient") as sdk:
        sdk.return_value.with_options.return_value = sdk.return_value
        sdk.return_value.chat.completions.create.return_value = response
        client = InternChatClient(api_key="test-key", model="test-model", max_retries=0)
        try:
            result = client.chat(messages, max_tokens=128, temperature=0.1, top_p=0.8,
                                 thinking_mode=False, tools=[tool], tool_choice="auto",
                                 state={"bottleneck": "count"})
            payload = sdk.return_value.chat.completions.create.call_args.kwargs
            assert result is response
            assert payload["messages"] == messages
            assert payload["tools"] == [tool]
            assert payload["max_tokens"] == 128
            assert payload["temperature"] == 0.1
            assert payload["top_p"] == 0.8
            assert payload["extra_body"] == {"thinking_mode": False, "state": {"bottleneck": "count"}}
            assert payload["model"] == "test-model"
        finally:
            sdk.call_args.kwargs["http_client"].close()


def test_keeps_native_tool_result_ids_on_continuation():
    messages = [
        {"role": "user", "content": "Compute."},
        {"role": "assistant", "content": "", "tool_calls": [{"id": "c1", "type": "function",
         "function": {"name": "calculate", "arguments": "{}"}}]},
        {"role": "tool", "tool_call_id": "c1", "content": "2"},
    ]
    with patch("llm_client.InternSDKClient") as sdk:
        sdk.return_value.with_options.return_value = sdk.return_value
        sdk.return_value.chat.completions.create.return_value = {
            "choices": [{"message": {"content": "2"}, "finish_reason": "stop"}]}
        client = InternChatClient(api_key="test-key", max_retries=0)
        try:
            client.chat(messages)
            assert sdk.return_value.chat.completions.create.call_args.kwargs["messages"] == messages
        finally:
            sdk.call_args.kwargs["http_client"].close()

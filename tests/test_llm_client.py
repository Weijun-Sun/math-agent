from __future__ import annotations

from types import SimpleNamespace

import llm_client
from llm_client import DEFAULT_MODEL, InternChatClient


def test_client_defaults_to_latest_397b_model(monkeypatch) -> None:
    monkeypatch.setenv("INTERN_API_KEY", "test-key")
    monkeypatch.delenv("INTERN_MODEL", raising=False)
    monkeypatch.delenv("INTERN_OPENAI_MODEL", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    monkeypatch.setattr(llm_client, "_load_dotenv", lambda: None)

    client = InternChatClient(timeout=1, max_retries=0)

    assert DEFAULT_MODEL == "Intern-S2-Preview-397B"
    assert client.model == "Intern-S2-Preview-397B"


def test_397b_request_omits_unsupported_tool_choice(monkeypatch) -> None:
    monkeypatch.setenv("INTERN_API_KEY", "test-key")
    monkeypatch.setenv("INTERN_MODEL", "Intern-S2-Preview-397B")
    client = InternChatClient(timeout=1, max_retries=0)
    captured = {}

    class _Transport:
        def post(self, path, *, cast_to, body):
            captured.update({"path": path, "cast_to": cast_to, "body": body})
            return SimpleNamespace(choices=[], usage=None)

    client.client = _Transport()
    client.chat(
        [{"role": "user", "content": "Call the test tool."}],
        tools=[
            {
                "type": "function",
                "function": {
                    "name": "test_tool",
                    "description": "Return a test value.",
                    "parameters": {"type": "object", "properties": {}},
                },
            }
        ],
        thinking_mode=False,
    )

    body = captured["body"]
    assert captured["path"] == "/chat/completions"
    assert body["model"] == "Intern-S2-Preview-397B"
    assert body["tools"][0]["function"]["name"] == "test_tool"
    assert "tool_choice" not in body
    assert "extra_body" not in body


def test_client_honors_intern_model_environment_field(monkeypatch) -> None:
    monkeypatch.setenv("INTERN_API_KEY", "test-key")
    monkeypatch.setenv("INTERN_MODEL", "intern-s2-preview")
    monkeypatch.delenv("INTERN_OPENAI_MODEL", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)

    client = InternChatClient(timeout=1, max_retries=0)

    assert client.model == "intern-s2-preview"

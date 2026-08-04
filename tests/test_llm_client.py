from __future__ import annotations

from llm_client import InternChatClient


def test_client_honors_intern_model_environment_field(monkeypatch) -> None:
    monkeypatch.setenv("INTERN_API_KEY", "test-key")
    monkeypatch.setenv("INTERN_MODEL", "intern-s2-preview")
    monkeypatch.delenv("INTERN_OPENAI_MODEL", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)

    client = InternChatClient(timeout=1, max_retries=0)

    assert client.model == "intern-s2-preview"

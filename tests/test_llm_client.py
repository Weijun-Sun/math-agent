from __future__ import annotations

import json

import pytest
import requests

import llm_client
from llm_client import InternChatClient


class FakeResponse:
    def __init__(self, status_code: int, body=None, headers=None, reason: str = "Error") -> None:
        self.status_code = status_code
        self._body = body
        self.headers = headers or {}
        self.reason = reason

    def json(self):
        if isinstance(self._body, Exception):
            raise self._body
        return self._body


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> InternChatClient:
    monkeypatch.setenv("INTERN_API_KEY", "test-key")
    return InternChatClient(retry=2, rate_limit_retry=2, rate_limit_base_delay=10)


def _success(content: str = "ok") -> FakeResponse:
    return FakeResponse(200, {"choices": [{"message": {"content": content}}]})


def test_nested_minus_20048_uses_long_backoff(client, monkeypatch) -> None:
    responses = iter(
        [
            FakeResponse(400, {"error": {"code": "-20048", "message": "busy"}}),
            _success(),
        ]
    )
    sleeps = []
    monkeypatch.setattr(llm_client.requests, "post", lambda *args, **kwargs: next(responses))
    monkeypatch.setattr(llm_client.time, "sleep", sleeps.append)
    monkeypatch.setattr(llm_client.random, "uniform", lambda *_: 1.0)

    assert client.chat([{"role": "user", "content": "x"}]) == "ok"
    assert sleeps == [10]


def test_retry_after_header_takes_precedence(client, monkeypatch) -> None:
    responses = iter([FakeResponse(429, {}, {"Retry-After": "7"}), _success()])
    sleeps = []
    monkeypatch.setattr(llm_client.requests, "post", lambda *args, **kwargs: next(responses))
    monkeypatch.setattr(llm_client.time, "sleep", sleeps.append)

    client.chat([{"role": "user", "content": "x"}])
    assert sleeps == [7]


def test_response_format_falls_back_after_normal_error(client, monkeypatch) -> None:
    payloads = []
    responses = iter([FakeResponse(400, {"error": {"code": "bad_format"}}), _success()])

    def post(*args, **kwargs):
        payloads.append(json.loads(kwargs["data"]))
        return next(responses)

    client.retry = 1
    monkeypatch.setattr(llm_client.requests, "post", post)

    result = client.chat(
        [{"role": "user", "content": "x"}],
        response_format={"type": "json_object"},
    )
    assert result == "ok"
    assert "response_format" in payloads[0]
    assert "response_format" not in payloads[1]


def test_tls_error_uses_short_retry_path(client, monkeypatch) -> None:
    calls = []
    sleeps = []

    def post(*args, **kwargs):
        calls.append(1)
        raise requests.exceptions.SSLError("certificate verify failed")

    monkeypatch.setattr(llm_client.requests, "post", post)
    monkeypatch.setattr(llm_client.time, "sleep", sleeps.append)

    with pytest.raises(RuntimeError, match="certificate verify failed"):
        client.chat([{"role": "user", "content": "x"}])
    assert len(calls) == 2
    assert sleeps == [1]


def test_5xx_uses_rate_limit_retry_budget(client, monkeypatch) -> None:
    responses = iter([FakeResponse(503, {}), _success()])
    sleeps = []
    monkeypatch.setattr(llm_client.requests, "post", lambda *args, **kwargs: next(responses))
    monkeypatch.setattr(llm_client.time, "sleep", sleeps.append)
    monkeypatch.setattr(llm_client.random, "uniform", lambda *_: 1.0)

    assert client.chat([{"role": "user", "content": "x"}]) == "ok"
    assert sleeps == [10]

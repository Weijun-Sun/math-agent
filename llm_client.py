"""OpenAI-compatible client for the Intern Chat API.

The competition runner imports only :class:`InternChatClient` from this file.
The client deliberately follows the documented OpenAI SDK contract:

    response = client.chat.completions.create(...)

``chat`` returns that response unchanged.  Callers that need text can use
``chat_text``; callers that need native tool calls can inspect the response
message directly or use the small accessors provided by this class.
"""

from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any, Iterable, Mapping, Optional, Sequence

try:
    from openai import OpenAI
except ImportError:  # pragma: no cover - dependency is installed in production.
    OpenAI = None  # type: ignore[assignment,misc]


DEFAULT_BASE_URL = "https://chat.intern-ai.org.cn/api/v1/"
DEFAULT_MODEL = "intern-latest"


def _load_dotenv(path: Optional[Path] = None) -> None:
    """Load simple KEY=VALUE entries without overriding the environment."""

    env_path = path or Path(__file__).resolve().parent / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


class InternChatClient:
    """One project-facing client backed by the official OpenAI Python SDK."""

    SUPPORTED_PARAMETERS = frozenset(
        {
            "model",
            "messages",
            "n",
            "temperature",
            "top_p",
            "stream",
            "max_tokens",
            "tools",
        }
    )

    def __init__(
        self,
        timeout: float = 120.0,
        retry: int = 3,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        sdk_client: Any = None,
    ) -> None:
        _load_dotenv()
        self.api_key = (
            api_key
            or os.environ.get("INTERN_API_KEY")
            or os.environ.get("OPENAI_API_KEY")
        )
        self.base_url = (
            base_url
            or os.environ.get("INTERN_OPENAI_BASE_URL")
            or os.environ.get("OPENAI_BASE_URL")
            or DEFAULT_BASE_URL
        )
        self.model = (
            model
            or os.environ.get("INTERN_OPENAI_MODEL")
            or os.environ.get("OPENAI_MODEL")
            or DEFAULT_MODEL
        )
        self.timeout = float(timeout)
        self.retry = max(1, int(retry))
        self.last_response: Any = None

        if sdk_client is not None:
            self.client = sdk_client
            return
        if OpenAI is None:
            raise RuntimeError("The openai package is required for InternChatClient.")
        if not self.api_key:
            raise RuntimeError("Missing API key. Set INTERN_API_KEY or OPENAI_API_KEY.")

        # The SDK expects the raw token. Do not add the HTTP Bearer prefix here.
        self.client = OpenAI(
            api_key=self.api_key,
            base_url=self.base_url,
            timeout=self.timeout,
            max_retries=0,
        )

    def chat(
        self,
        messages: Sequence[Mapping[str, Any]],
        temperature: Optional[float] = 0.2,
        max_tokens: Optional[int] = 4096,
        *,
        model: Optional[str] = None,
        n: Optional[int] = None,
        top_p: Optional[float] = None,
        stream: bool = False,
        tools: Optional[Sequence[Mapping[str, Any]]] = None,
    ) -> Any:
        """Call ``chat.completions.create`` and return its native response.

        Only parameters documented by the Intern Chat API are sent. The API
        documents tool calls as non-streaming, so combining ``tools`` and
        ``stream=True`` is rejected before a request is made.
        """

        if stream and tools:
            raise ValueError("The Intern Chat API does not support tools with stream=True.")

        request: dict[str, Any] = {
            "model": model or self.model,
            "messages": [dict(message) for message in messages],
        }
        optional_values = {
            "n": n,
            "temperature": temperature,
            "top_p": top_p,
            "stream": stream,
            "max_tokens": max_tokens,
            "tools": list(tools) if tools else None,
        }
        request.update(
            {key: value for key, value in optional_values.items() if value is not None}
        )

        last_error: Optional[Exception] = None
        for attempt in range(self.retry):
            try:
                response = self.client.chat.completions.create(**request)
                self.last_response = response
                return response
            except Exception as exc:  # noqa: BLE001 - preserve retry behavior for API errors.
                last_error = exc
                if attempt + 1 < self.retry:
                    time.sleep(2**attempt)

        raise RuntimeError(
            f"Chat completion failed after {self.retry} attempts: {last_error}"
        ) from last_error

    def chat_text(self, messages: Sequence[Mapping[str, Any]], **kwargs: Any) -> str:
        """Call ``chat`` and extract the first non-streaming content string."""

        response = self.chat(messages, **kwargs)
        if kwargs.get("stream"):
            return self.collect_stream_text(response)
        return self.message_content(response)

    @staticmethod
    def first_choice(response: Any) -> Any:
        choices = getattr(response, "choices", None)
        if not choices:
            raise RuntimeError("Chat completion returned no choices.")
        return choices[0]

    @classmethod
    def first_message(cls, response: Any) -> Any:
        message = getattr(cls.first_choice(response), "message", None)
        if message is None:
            raise RuntimeError("Chat completion returned no assistant message.")
        return message

    @classmethod
    def message_content(cls, response: Any) -> str:
        """Return ``choices[0].message.content`` without altering tool calls."""

        content = getattr(cls.first_message(response), "content", None)
        return content if isinstance(content, str) else ""

    @classmethod
    def message_tool_calls(cls, response: Any) -> list[Any]:
        """Return native ``choices[0].message.tool_calls`` objects."""

        calls = getattr(cls.first_message(response), "tool_calls", None)
        return list(calls or [])

    @classmethod
    def finish_reason(cls, response: Any) -> Optional[str]:
        return getattr(cls.first_choice(response), "finish_reason", None)

    @staticmethod
    def collect_stream_text(chunks: Iterable[Any]) -> str:
        """Collect text deltas from a documented streaming response."""

        parts: list[str] = []
        for chunk in chunks:
            choices = getattr(chunk, "choices", None) or []
            if not choices:
                continue
            delta = getattr(choices[0], "delta", None)
            content = getattr(delta, "content", None) if delta is not None else None
            if isinstance(content, str):
                parts.append(content)
        return "".join(parts)


__all__ = ["InternChatClient"]

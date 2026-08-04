"""Intern OpenAI SDK compatible client.

This module is responsible only for constructing requests and returning the
native OpenAI SDK response. Response parsing, tool execution, conversation
state, and answer extraction belong to the upper layers.
"""

from __future__ import annotations

import os
from pathlib import Path
import time
from typing import Any

from openai import OpenAI
from openai.types.chat import ChatCompletion

from math_agent.request_contract import build_chat_request, request_summary, validate_chat_request


DEFAULT_BASE_URL = "https://chat.intern-ai.org.cn/api/v1/"
DEFAULT_MODEL = "intern-latest"


def _is_transient_provider_error(exc: Exception) -> bool:
    """Identify provider overload responses that are safe to retry."""

    text = str(exc).lower()
    return "-20014" in text or "过于火爆" in text or "too busy" in text


def _is_transient_provider_error(exc: Exception) -> bool:
    """Identify overload and rate-limit responses that are safe to retry."""

    text = str(exc).lower()
    return (
        "-20014" in text
        or "-20048" in text
        or "too busy" in text
        or "request too frequent" in text
    )


def _load_dotenv(path: Path | None = None) -> None:
    """Load simple project-level environment settings without overriding them."""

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
    """Intern OpenAI SDK client responsible only for model communication."""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float = 120.0,
        max_retries: int = 4,
    ) -> None:
        _load_dotenv()

        resolved_api_key = (
            api_key
            or os.environ.get("INTERN_API_KEY")
            or os.environ.get("OPENAI_API_KEY")
        )
        if not resolved_api_key:
            raise RuntimeError("Missing API key. Set INTERN_API_KEY or OPENAI_API_KEY.")

        self.model = (
            model
            or os.environ.get("INTERN_MODEL")
            or os.environ.get("INTERN_OPENAI_MODEL")
            or os.environ.get("OPENAI_MODEL")
            or DEFAULT_MODEL
        )
        resolved_base_url = (
            base_url
            or os.environ.get("INTERN_OPENAI_BASE_URL")
            or os.environ.get("OPENAI_BASE_URL")
            or DEFAULT_BASE_URL
        )

        self.client = OpenAI(
            api_key=resolved_api_key,
            base_url=resolved_base_url,
            timeout=timeout,
            max_retries=max_retries,
        )
        self.max_retries = max(0, int(max_retries))
        self.last_request_summary: dict[str, Any] = {}
        self.request_history: list[dict[str, Any]] = []

    def chat(
        self,
        messages: list[dict[str, Any]],
        *,
        model: str | None = None,
        n: int | None = None,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: Any = None,
        temperature: float | None = None,
        top_p: float | None = None,
        max_tokens: int | None = None,
        stream: bool = False,
        thinking_mode: bool | None = None,
    ) -> ChatCompletion:
        """Send one Intern-compatible request with documented top-level fields.

        Native tools are sent as a top-level field. The Intern-specific
        thinking_mode field is also sent at the top level.
        """

        if stream:
            raise ValueError(
                "InternChatClient uses non-streaming ChatCompletion responses; "
                "stream=True is not supported by this solver path."
            )
        request = build_chat_request(
            messages,
            model=model or self.model,
            n=n,
            tools=tools,
            tool_choice=tool_choice,
            temperature=temperature,
            top_p=top_p,
            max_tokens=max_tokens,
            stream=False,
            thinking_mode=thinking_mode,
        )
        validate_chat_request(request)

        # ``thinking_mode`` is an Intern-specific top-level request field.
        # Use the SDK's low-level POST method so it is sent directly in the
        # JSON body instead of being nested under ``extra_body``.
        self.last_request_summary = request_summary(request)
        self.request_history.append(dict(self.last_request_summary))
        for attempt in range(self.max_retries + 1):
            try:
                return self.client.post(
                    "/chat/completions",
                    cast_to=ChatCompletion,
                    body=request,
                )
            except Exception as exc:
                if attempt >= self.max_retries or not _is_transient_provider_error(exc):
                    raise
                time.sleep(min(2.0 ** attempt, 16.0))

        raise RuntimeError("unreachable request retry state")


__all__ = ["InternChatClient"]

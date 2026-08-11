"""Intern OpenAI SDK compatible client.

This module is responsible only for constructing requests and returning the
native OpenAI SDK response. Response parsing, tool execution, conversation
state, and answer extraction belong to the upper layers.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from openai import OpenAI
from openai.types.chat import ChatCompletion


DEFAULT_BASE_URL = "https://chat.intern-ai.org.cn/api/v1/"
DEFAULT_MODEL = "intern-latest"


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
        max_retries: int = 2,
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

    def chat(
        self,
        messages: list[dict[str, Any]],
        *,
        model: str | None = None,
        n: int | None = None,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str | dict[str, Any] | None = None,
        temperature: float | None = None,
        top_p: float | None = None,
        top_k: int | None = None,
        min_p: float | None = None,
        max_tokens: int | None = None,
        stream: bool = False,
        extra_body: dict[str, Any] | None = None,
    ) -> ChatCompletion:
        """Send one Intern-compatible chat request and return the SDK response."""

<<<<<<< HEAD
        Native tools and the optional ``thinking_mode`` switch are sent as
        top-level fields. They are never embedded in messages or tool calls.
        """
=======
        if tools and stream:
            raise ValueError("Intern does not support stream=True when tools are used.")
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)

        request: dict[str, Any] = {
            "model": model or self.model,
            "messages": messages,
            "stream": False,
        }

<<<<<<< HEAD
        self.last_request_summary = request_summary(request)
        self.request_history.append(dict(self.last_request_summary))
        request_number = len(self.request_history)
        started = time.monotonic()
        self._emit_event(
            "request_started",
            {
                "request_number": request_number,
                "request_label": str(request_label or ""),
                **self.last_request_summary,
            },
        )
        for attempt in range(self.max_retries + 1):
            with self.request_controller.slot():
                remaining = self._remaining_runtime()
                cooldown = self.request_controller.wait_for_cooldown()
                if cooldown:
                    self._emit_event(
                        "request_cooldown_wait",
                        {
                            "request_number": request_number,
                            "request_label": str(request_label or ""),
                            "wait_seconds": round(cooldown, 3),
                            **self.request_controller.snapshot(),
                        },
                    )
                remaining = self._remaining_runtime()
                try:
                    request_client = self.client
                    with_options = getattr(request_client, "with_options", None)
                    if callable(with_options):
                        request_client = with_options(
                            timeout=(
                                min(self.timeout, remaining)
                                if remaining is not None
                                else self.timeout
                            ),
                            max_retries=0,
                        )
                    response = request_client.post(
                        "/chat/completions",
                        cast_to=ChatCompletion,
                        body=request,
                    )
                    self.request_controller.record_success()
                    self._emit_event(
                        "request_finished",
                        {
                            "request_number": request_number,
                            "request_label": str(request_label or ""),
                            "attempt": attempt + 1,
                            "elapsed_seconds": round(time.monotonic() - started, 3),
                            "error_category": "",
                            **self.request_controller.snapshot(),
                            "response": _response_summary(response),
                        },
                    )
                    return response
                except Exception as exc:
                    category = classify_error(exc)
                    retryable = (
                        bool(getattr(exc, "retryable"))
                        if isinstance(exc, ClassifiedRequestError)
                        else category in {"rate_limit", "transport_error", "timeout"}
                    )
                    backoff = self.request_controller.record_failure(category, attempt)
                    will_retry = bool(attempt < self.max_retries and retryable)
                    self._emit_event(
                        "request_failed",
                        {
                            "request_number": request_number,
                            "request_label": str(request_label or ""),
                            "attempt": attempt + 1,
                            "elapsed_seconds": round(time.monotonic() - started, 3),
                            "error_type": type(exc).__name__,
                            "error": str(exc),
                            "error_category": category,
                            "retryable": will_retry,
                            "backoff_seconds": round(backoff, 3),
                            **self.request_controller.snapshot(),
                        },
                    )
                    if not will_retry:
                        raise ClassifiedRequestError(
                            category,
                            str(exc),
                            retryable=retryable,
                        ) from exc
                    if backoff:
                        time.sleep(backoff)
=======
        if tools is not None:
            request["tools"] = tools
        if tool_choice is not None:
            request["tool_choice"] = tool_choice
        if n is not None:
            request["n"] = n
        if temperature is not None:
            request["temperature"] = temperature
        if top_p is not None:
            request["top_p"] = top_p
        if top_k is not None or min_p is not None:
            extra_body = dict(extra_body or {})
            if top_k is not None:
                extra_body["top_k"] = int(top_k)
            if min_p is not None:
                extra_body["min_p"] = float(min_p)
        if max_tokens is not None:
            request["max_tokens"] = max_tokens
        if extra_body:
            request["extra_body"] = dict(extra_body)
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)

        return self.client.chat.completions.create(**request)


__all__ = ["InternChatClient"]

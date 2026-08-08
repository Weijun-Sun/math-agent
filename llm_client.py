"""Intern OpenAI SDK compatible client.

This module is responsible only for constructing requests and returning the
native OpenAI SDK response. Response parsing, tool execution, conversation
state, and answer extraction belong to the upper layers.
"""

from __future__ import annotations

import os
from pathlib import Path
import random
import threading
import time
from contextlib import contextmanager
from typing import Any, Callable

from openai import OpenAI
from openai.types.chat import ChatCompletion

from math_agent.request_contract import build_chat_request, request_summary, validate_chat_request


DEFAULT_BASE_URL = "https://chat.intern-ai.org.cn/api/v1/"
DEFAULT_MODEL = "Intern-S2-Preview-397B"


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


ERROR_CATEGORIES = {"protocol_error", "rate_limit", "transport_error", "timeout", "math_error"}


def classify_error(exc: Exception) -> str:
    """Map provider and host failures to the stable recovery taxonomy."""

    explicit = str(getattr(exc, "error_category", "") or "").strip().lower()
    if explicit in ERROR_CATEGORIES:
        return explicit
    text = str(exc).lower()
    if any(token in text for token in ("-20048", "request too frequent", "rate limit", "ratelimit")):
        return "rate_limit"
    if any(token in text for token in ("timeout", "timed out", "read timed out")):
        return "timeout"
    if any(
        token in text
        for token in (
            "-20133",
            "tool_calls.function.arguments",
            "function.arguments",
            "strict json",
            "protocol",
            "invalid response",
            "malformed",
        )
    ):
        return "protocol_error"
    return "transport_error"


class ClassifiedRequestError(RuntimeError):
    """A request failure that callers can recover without treating as math."""

    def __init__(self, category: str, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.error_category = category if category in ERROR_CATEGORIES else "transport_error"
        self.retryable = bool(retryable)


class RequestController:
    """Process-wide request gate shared by every model role and API client."""

    def __init__(self) -> None:
        self.max_concurrency = max(1, int(os.environ.get("LLM_MAX_CONCURRENCY", "1")))
        self._semaphore = threading.BoundedSemaphore(self.max_concurrency)
        self._lock = threading.Lock()
        self._cooldown_until = 0.0
        self._circuit_open_until = 0.0
        self._consecutive_rate_limits = 0
        self._breaker_threshold = max(1, int(os.environ.get("LLM_RATE_LIMIT_BREAKER", "3")))
        self._base_delay = max(0.0, float(os.environ.get("LLM_RATE_LIMIT_BASE_DELAY", "2")))

    @contextmanager
    def slot(self):
        self._semaphore.acquire()
        try:
            yield
        finally:
            self._semaphore.release()

    def wait_for_cooldown(self) -> float:
        with self._lock:
            until = max(self._cooldown_until, self._circuit_open_until)
        delay = max(0.0, until - time.monotonic())
        if delay:
            time.sleep(delay)
        return delay

    def record_success(self) -> None:
        with self._lock:
            self._consecutive_rate_limits = 0
            self._circuit_open_until = 0.0

    def record_failure(self, category: str, attempt: int) -> float:
        if category != "rate_limit":
            return 0.0
        with self._lock:
            self._consecutive_rate_limits += 1
            delay = min(self._base_delay * (2 ** max(0, attempt)), 16.0)
            delay += random.uniform(0.0, min(0.5, delay * 0.1))
            self._cooldown_until = max(self._cooldown_until, time.monotonic() + delay)
            if self._consecutive_rate_limits >= self._breaker_threshold:
                self._circuit_open_until = max(self._circuit_open_until, time.monotonic() + min(16.0, delay))
            return delay

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            now = time.monotonic()
            return {
                "max_concurrency": self.max_concurrency,
                "cooldown_seconds": round(max(0.0, self._cooldown_until - now), 3),
                "circuit_open": self._circuit_open_until > now,
                "consecutive_rate_limits": self._consecutive_rate_limits,
            }


_GLOBAL_REQUEST_CONTROLLER = RequestController()


def get_request_controller() -> RequestController:
    return _GLOBAL_REQUEST_CONTROLLER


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
        event_callback: Callable[[str, dict[str, Any]], None] | None = None,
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
        resolved_timeout = max(
            0.1,
            min(20 * 60, float(os.environ.get("INTERN_TIMEOUT", timeout))),
        )
        resolved_max_retries = max(
            0,
            min(4, int(os.environ.get("INTERN_MAX_RETRIES", max_retries))),
        )

        self.client = OpenAI(
            api_key=resolved_api_key,
            base_url=resolved_base_url,
            timeout=resolved_timeout,
            # The outer loop below owns the retry count. Disable SDK retries
            # so max_retries is a real total cap rather than a multiplier.
            max_retries=0,
        )
        self.max_retries = resolved_max_retries
        self.timeout = resolved_timeout
        self.last_request_summary: dict[str, Any] = {}
        self.request_history: list[dict[str, Any]] = []
        self.event_callback = event_callback
        self.request_controller = get_request_controller()
        self._runtime_guard = threading.local()

    def set_runtime_guard(
        self,
        cancel_event: threading.Event | None = None,
        deadline: float | None = None,
    ) -> None:
        """Attach the current problem's cancellation/deadline to this thread."""

        self._runtime_guard.cancel_event = cancel_event
        self._runtime_guard.deadline = deadline

    def clear_runtime_guard(self) -> None:
        self._runtime_guard.cancel_event = None
        self._runtime_guard.deadline = None

    def _remaining_runtime(self) -> float | None:
        cancel_event = getattr(self._runtime_guard, "cancel_event", None)
        deadline = getattr(self._runtime_guard, "deadline", None)
        if cancel_event is not None and cancel_event.is_set():
            raise ClassifiedRequestError(
                "timeout",
                "The current problem was cancelled by its watchdog.",
                retryable=False,
            )
        if deadline is None:
            return None
        remaining = float(deadline) - time.monotonic()
        if remaining <= 0:
            raise ClassifiedRequestError(
                "timeout",
                "The current problem exceeded its runtime deadline.",
                retryable=False,
            )
        return remaining

    def chat(
        self,
        messages: list[dict[str, Any]],
        *,
        model: str | None = None,
        n: int | None = None,
        tools: list[dict[str, Any]] | None = None,
        temperature: float | None = None,
        top_p: float | None = None,
        max_tokens: int | None = None,
        stream: bool = False,
        thinking_mode: bool | None = None,
        request_label: str = "",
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
            temperature=temperature,
            top_p=top_p,
            max_tokens=max_tokens,
            stream=False,
            thinking_mode=thinking_mode,
        )
        validate_chat_request(request)
        self._remaining_runtime()

        # ``thinking_mode`` is an Intern-specific top-level request field.
        # Use the SDK's low-level POST method so it is sent directly in the
        # JSON body instead of being nested under ``extra_body``.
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

        raise RuntimeError("unreachable request retry state")

    def _emit_event(self, event_type: str, content: dict[str, Any]) -> None:
        callback = self.event_callback
        if not callable(callback):
            return
        try:
            callback(event_type, content)
        except Exception:
            return


def _response_summary(response: Any) -> dict[str, Any]:
    """Return useful local diagnostics without serializing the SDK object."""

    choices = getattr(response, "choices", None) or []
    choice = choices[0] if choices else None
    message = getattr(choice, "message", None) if choice else None
    content = getattr(message, "content", "") if message else ""
    tool_calls = getattr(message, "tool_calls", None) or [] if message else []
    usage = getattr(response, "usage", None)
    return {
        "finish_reason": getattr(choice, "finish_reason", "") if choice else "",
        "content": str(content or "")[:4000],
        "tool_calls": [
            str(getattr(getattr(call, "function", None), "name", "") or "")
            for call in tool_calls
        ],
        "usage": {
            "prompt_tokens": int(getattr(usage, "prompt_tokens", 0) or 0),
            "completion_tokens": int(getattr(usage, "completion_tokens", 0) or 0),
            "total_tokens": int(getattr(usage, "total_tokens", 0) or 0),
        },
    }


__all__ = [
    "ClassifiedRequestError",
    "ERROR_CATEGORIES",
    "InternChatClient",
    "RequestController",
    "classify_error",
    "get_request_controller",
]

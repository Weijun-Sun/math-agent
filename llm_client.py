"""本地调试用 Intern Client。

正式评测时平台会把官方 client 注入 ``ReasoningAgent``；这个文件只服务本地
``main.py`` 跑题、批测和调试。它只认 Intern 配置，不再保留第三方环境变量别名。
"""

from __future__ import annotations

import os
from pathlib import Path
import random
import threading
import time
from contextlib import contextmanager
from typing import Any, Callable, Iterator

try:
    from openai import OpenAI as InternSDKClient
    from openai.types.chat import ChatCompletion
except ImportError:  # 本地调试壳可选，正式平台使用注入的 client
    InternSDKClient = None
    ChatCompletion = Any

DEFAULT_BASE_URL = "https://chat.intern-ai.org.cn/api/v1/"
DEFAULT_MODEL = "Intern-S2-Preview-397B"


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
        self.max_concurrency = max(1, int(os.environ.get("INTERN_MAX_CONCURRENCY", "1")))
        self._semaphore = threading.BoundedSemaphore(self.max_concurrency)
        self._lock = threading.Lock()
        self._cooldown_until = 0.0
        self._circuit_open_until = 0.0
        self._consecutive_rate_limits = 0
        self._breaker_threshold = max(1, int(os.environ.get("INTERN_RATE_LIMIT_BREAKER", "3")))
        self._base_delay = max(0.0, float(os.environ.get("INTERN_RATE_LIMIT_BASE_DELAY", "2")))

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
    """只负责本地 Intern 模型通信的 Client。"""

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float = 120.0,
        max_retries: int = 4,
        event_callback: Callable[[str, dict[str, Any]], None] | None = None,
    ) -> None:
        if InternSDKClient is None:
            raise RuntimeError(
                "本地 InternChatClient 需要额外安装 openai；正式评测请直接使用平台注入的 client。"
            )
        _load_dotenv()

        resolved_api_key = (
            api_key
            or os.environ.get("INTERN_API_KEY")
        )
        if not resolved_api_key:
            raise RuntimeError("Missing API key. Set INTERN_API_KEY.")

        self.model = (
            model
            or os.environ.get("INTERN_MODEL")
            or DEFAULT_MODEL
        )
        resolved_base_url = (
            base_url
            or os.environ.get("INTERN_BASE_URL")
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

        self.client = InternSDKClient(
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
    ) -> ChatCompletion | Iterator[Any]:
        """Send one Intern-compatible request with documented top-level fields.

        Native tools and the optional ``thinking_mode`` switch are sent as
        top-level fields. They are never embedded in messages or tool calls.
        """

        request = _build_chat_request(
            messages,
            model=model or self.model,
            n=n,
            tools=tools,
            temperature=temperature,
            top_p=top_p,
            max_tokens=max_tokens,
            stream=stream,
            thinking_mode=thinking_mode,
        )
        self._remaining_runtime()

        self.last_request_summary = _request_summary(request)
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
                    response = request_client.chat.completions.create(
                        **_sdk_chat_request(request)
                    )
                    if stream:
                        return self._wrap_stream_response(
                            response,
                            request_number=request_number,
                            request_label=str(request_label or ""),
                            started=started,
                            attempt=attempt + 1,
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

    def _wrap_stream_response(
        self,
        stream_response: Any,
        *,
        request_number: int,
        request_label: str,
        started: float,
        attempt: int,
    ):
        def iterator():
            collected: list[str] = []
            finish_reason = ""
            try:
                for chunk in stream_response:
                    choices = getattr(chunk, "choices", None) or []
                    choice = choices[0] if choices else None
                    if choice is not None:
                        delta = getattr(choice, "delta", None)
                        if delta is not None:
                            piece = _value_from_obj(delta, "content")
                            if piece:
                                collected.append(str(piece))
                            reasoning_piece = _value_from_obj(delta, "reasoning_content")
                            if reasoning_piece:
                                collected.append(str(reasoning_piece))
                        chunk_reason = getattr(choice, "finish_reason", None)
                        if chunk_reason:
                            finish_reason = str(chunk_reason)
                    yield chunk
            finally:
                close = getattr(stream_response, "close", None)
                if callable(close):
                    close()
                self.request_controller.record_success()
                self._emit_event(
                    "request_finished",
                    {
                        "request_number": request_number,
                        "request_label": request_label,
                        "attempt": attempt,
                        "elapsed_seconds": round(time.monotonic() - started, 3),
                        "error_category": "",
                        **self.request_controller.snapshot(),
                        "response": {
                            "finish_reason": finish_reason or "stop",
                            "content": "".join(collected)[:4000],
                            "tool_calls": [],
                            "usage": {
                                "prompt_tokens": 0,
                                "completion_tokens": 0,
                                "total_tokens": 0,
                            },
                        },
                    },
                )

        return iterator()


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


def _value_from_obj(value: Any, key: str) -> Any:
    if isinstance(value, dict):
        return value.get(key)
    return getattr(value, key, None)


def _sdk_chat_request(request: dict[str, Any]) -> dict[str, Any]:
    payload = dict(request)
    extra_body: dict[str, Any] = {}
    thinking_mode = payload.pop("thinking_mode", None)
    if thinking_mode is not None:
        extra_body["thinking_mode"] = bool(thinking_mode)
    if extra_body:
        payload["extra_body"] = extra_body
    return payload


def _build_chat_request(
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
) -> dict[str, Any]:
    request: dict[str, Any] = {
        "messages": messages,
        "stream": bool(stream),
    }
    optional_values = {
        "model": model,
        "n": n,
        "tools": tools,
        "temperature": temperature,
        "top_p": top_p,
        "max_tokens": max_tokens,
        "thinking_mode": None if thinking_mode is None else bool(thinking_mode),
    }
    request.update(
        {key: value for key, value in optional_values.items() if value is not None}
    )
    return _validate_chat_request(request)


def _validate_chat_request(request: dict[str, Any]) -> dict[str, Any]:
    allowed_fields = {
        "model",
        "messages",
        "tools",
        "temperature",
        "top_p",
        "max_tokens",
        "thinking_mode",
        "n",
        "stream",
    }
    unknown = sorted(set(request).difference(allowed_fields))
    if unknown:
        raise ValueError(f"unsupported chat request fields: {unknown}")
    if not isinstance(request.get("messages"), list) or not request["messages"]:
        raise ValueError("chat request requires a non-empty messages list")
    if not isinstance(request.get("stream"), bool):
        raise ValueError("chat request stream must be a boolean when provided")
    return request


def _request_summary(request: dict[str, Any]) -> dict[str, Any]:
    messages = request.get("messages")
    tools = request.get("tools")
    return {
        "fields": sorted(str(key) for key in request if key != "messages"),
        "model": request.get("model", ""),
        "message_count": len(messages) if isinstance(messages, list) else 0,
        "message_roles": [
            str(message.get("role") or "")
            for message in messages
            if isinstance(message, dict)
        ] if isinstance(messages, list) else [],
        "tool_names": [
            str(item.get("function", {}).get("name") or "")
            for item in tools
            if isinstance(item, dict) and isinstance(item.get("function"), dict)
        ] if isinstance(tools, list) else [],
        "temperature": request.get("temperature"),
        "top_p": request.get("top_p"),
        "max_tokens": request.get("max_tokens"),
        "stream": request.get("stream"),
        "thinking_mode": request.get("thinking_mode"),
    }


__all__ = ["InternChatClient"]

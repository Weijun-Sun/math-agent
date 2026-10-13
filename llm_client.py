"""本地调试用 Intern Client。

正式评测时平台会把官方 client 注入 ``ReasoningAgent``；这个文件只服务本地
``main.py`` 跑题、批测和调试。它只认 Intern 配置，不再保留第三方环境变量别名。
"""

from __future__ import annotations

import math
import queue
import threading
import time
from contextlib import contextmanager, nullcontext
from typing import Any, Callable

from math_agent.agent_algorithms.generation_guard import inspect_generation
from request_budget import current_request_budget

try:
    from openai import DefaultHttpxClient
    from openai import OpenAI as InternSDKClient
    from openai.types.chat import ChatCompletion
except ImportError:  # 本地调试壳可选，正式平台使用注入的 client
    DefaultHttpxClient = None
    InternSDKClient = None
    ChatCompletion = Any

from math_agent.agent_algorithms.config import DEFAULT_CONFIG


ERROR_CATEGORIES = {
    "protocol_error",
    "context_limit",
    "rate_limit",
    "transport_error",
    "timeout",
    "math_error",
    "request_budget_exhausted",
}


def classify_error(exc: Exception) -> str:
    """Map provider and host failures to the stable recovery taxonomy."""

    explicit = str(getattr(exc, "error_category", "") or "").strip().lower()
    if explicit in ERROR_CATEGORIES:
        return explicit
    text = str(exc).lower()
    if any(token in text for token in ("-20048", "request too frequent", "rate limit", "ratelimit")):
        return "rate_limit"
    if any(
        token in text
        for token in (
            "-20080",
            "input tokens quota",
            "input token quota",
            "context length",
            "maximum context",
            "context window",
            "上下文 tokens 配额",
            "输入 tokens 配额",
        )
    ):
        return "context_limit"
    if any(token in text for token in ("timeout", "timed out", "read timed out")):
        return "timeout"
    if any(
        token in text
        for token in (
            "connection reset",
            "server disconnected",
            "temporarily unavailable",
            "service unavailable",
            "bad gateway",
            "gateway timeout",
            "connecterror",
        )
    ):
        return "transport_error"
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

    def __init__(
        self,
        category: str,
        message: str,
        *,
        retryable: bool = False,
        pending_request: bool = False,
    ) -> None:
        """创建带稳定错误分类和重试标记的异常。"""

        super().__init__(message)
        self.error_category = category if category in ERROR_CATEGORIES else "transport_error"
        self.retryable = bool(retryable)
        self.pending_request = bool(pending_request)


def _call_with_hard_timeout(
    callback: Callable[[], Any],
    timeout: float,
    *,
    on_timeout: Callable[[], None] | None = None,
    on_complete: Callable[[], None] | None = None,
) -> Any:
    """Bound an SDK call even when its own transport timeout is ineffective."""

    replies: queue.Queue[tuple[bool, Any]] = queue.Queue(maxsize=1)

    def run() -> None:
        try:
            replies.put((True, callback()))
        except BaseException as exc:  # noqa: BLE001 - preserve SDK failures.
            replies.put((False, exc))
        finally:
            if callable(on_complete):
                on_complete()

    threading.Thread(
        target=run,
        daemon=True,
        name="intern-provider-request",
    ).start()
    try:
        ok, value = replies.get(timeout=max(0.001, float(timeout)))
    except queue.Empty as exc:
        if callable(on_timeout):
            on_timeout()
        raise ClassifiedRequestError(
            "timeout",
            f"Provider request exceeded the hard {float(timeout):.3f}s timeout; late reply discarded.",
            retryable=False,
            pending_request=True,
        ) from exc
    if not ok:
        raise value
    return value


class RequestController:
    """Process-wide request gate shared by every model role and API client."""

    def __init__(self) -> None:
        """初始化进程级请求并发、冷却和熔断状态。"""

        self.max_concurrency = max(1, int(DEFAULT_CONFIG.intern_max_concurrency))
        self._semaphore = threading.BoundedSemaphore(self.max_concurrency)
        self._lock = threading.Lock()
        self._pending_condition = threading.Condition(self._lock)
        self._pending_requests = 0
        self._cooldown_until = 0.0
        self._circuit_open_until = 0.0
        self._consecutive_rate_limits = 0
        self._breaker_threshold = max(1, int(DEFAULT_CONFIG.intern_rate_limit_breaker))
        self._base_delay = max(0.0, float(DEFAULT_CONFIG.intern_rate_limit_base_delay))

    def configure(
        self,
        *,
        max_concurrency: int | None = None,
        breaker_threshold: int | None = None,
        base_delay: float | None = None,
    ) -> None:
        """Override controller settings at runtime."""

        with self._lock:
            if max_concurrency is not None:
                self.max_concurrency = max(1, int(max_concurrency))
                self._semaphore = threading.BoundedSemaphore(self.max_concurrency)
            if breaker_threshold is not None:
                self._breaker_threshold = max(1, int(breaker_threshold))
            if base_delay is not None:
                self._base_delay = max(0.0, float(base_delay))

    @contextmanager
    def slot(self, max_wait: float | None = None):
        """占用一个全局模型请求并发槽位，支持按任务截止时间放弃等待。"""

        started = time.monotonic()
        acquired = self._semaphore.acquire(
            timeout=max(0.0, float(max_wait)) if max_wait is not None else None
        )
        if not acquired:
            raise ClassifiedRequestError(
                "timeout",
                "No request slot became available before the task deadline.",
                retryable=False,
            )
        try:
            remaining = (
                max(0.0, float(max_wait) - (time.monotonic() - started))
                if max_wait is not None
                else None
            )
            with self._pending_condition:
                while self._pending_requests >= self.max_concurrency:
                    if remaining is not None and remaining <= 0:
                        raise ClassifiedRequestError(
                            "timeout",
                            "All request capacity is held by timed-out provider calls.",
                            retryable=False,
                        )
                    wait_started = time.monotonic()
                    self._pending_condition.wait(timeout=remaining)
                    if remaining is not None:
                        remaining -= time.monotonic() - wait_started
            yield
        finally:
            self._semaphore.release()

    def mark_pending(self) -> None:
        with self._pending_condition:
            self._pending_requests += 1

    def mark_pending_complete(self) -> None:
        with self._pending_condition:
            self._pending_requests = max(0, self._pending_requests - 1)
            self._pending_condition.notify_all()

    def wait_for_cooldown(self, max_wait: float | None = None) -> float:
        """等待当前限流冷却期结束并返回等待秒数。"""

        with self._lock:
            until = max(self._cooldown_until, self._circuit_open_until)
        delay = max(0.0, until - time.monotonic())
        if max_wait is not None:
            delay = min(delay, max(0.0, float(max_wait)))
        if delay:
            time.sleep(delay)
        return delay

    def record_success(self) -> None:
        """记录成功请求并重置连续限流状态。"""

        with self._lock:
            self._consecutive_rate_limits = 0
            self._circuit_open_until = 0.0

    def record_failure(self, category: str, attempt: int) -> float:
        """记录请求失败并计算限流退避时间。"""

        if category != "rate_limit":
            return 0.0
        with self._lock:
            self._consecutive_rate_limits += 1
            delay = self._base_delay
            self._cooldown_until = max(self._cooldown_until, time.monotonic() + delay)
            if self._consecutive_rate_limits >= self._breaker_threshold:
                self._circuit_open_until = max(
                    self._circuit_open_until,
                    time.monotonic() + delay,
                )
            return delay

    def snapshot(self) -> dict[str, Any]:
        """返回当前请求控制器的可序列化状态。"""

        with self._lock:
            now = time.monotonic()
            return {
                "max_concurrency": self.max_concurrency,
                "pending_requests": self._pending_requests,
                "cooldown_seconds": round(max(0.0, self._cooldown_until - now), 3),
                "circuit_open": self._circuit_open_until > now,
                "consecutive_rate_limits": self._consecutive_rate_limits,
            }


def get_request_controller() -> RequestController:
    """返回进程共享的请求控制器。"""

    return _GLOBAL_REQUEST_CONTROLLER


def configure_request_controller(
    *,
    max_concurrency: int | None = None,
    breaker_threshold: int | None = None,
    base_delay: float | None = None,
) -> None:
    """Override the shared request controller from the runner."""

    _GLOBAL_REQUEST_CONTROLLER.configure(
        max_concurrency=max_concurrency,
        breaker_threshold=breaker_threshold,
        base_delay=base_delay,
    )


_GLOBAL_REQUEST_CONTROLLER = RequestController()


class InternChatClient:
    """只负责本地 Intern 模型通信的 Client。"""

    _counts_problem_requests = True

    def __init__(
        self,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float = 120.0,
        max_retries: int = 4,
        timeout_retries: int | None = None,
        event_callback: Callable[[str, dict[str, Any]], None] | None = None,
    ) -> None:
        """根据本地配置创建 Intern SDK Client。"""

        if InternSDKClient is None:
            raise RuntimeError(
                "本地 InternChatClient 需要额外安装 openai；正式评测请直接使用平台注入的 client。"
            )

        resolved_api_key = (
            api_key
            or DEFAULT_CONFIG.intern_api_key
        )
        if not resolved_api_key:
            raise RuntimeError("Missing API key. Set INTERN_API_KEY.")

        self.model = (
            model
            or DEFAULT_CONFIG.intern_model
        )
        resolved_base_url = (
            base_url
            or DEFAULT_CONFIG.intern_base_url
        )
        resolved_timeout = max(
            0.1,
            min(20 * 60, float(timeout or DEFAULT_CONFIG.intern_timeout_seconds)),
        )
        resolved_max_retries = max(
            0,
            min(4, int(max_retries if max_retries is not None else DEFAULT_CONFIG.intern_max_retries)),
        )

        self._sdk_api_key = resolved_api_key
        self._sdk_base_url = resolved_base_url
        self._sdk_timeout = resolved_timeout
        self._client_lock = threading.Lock()
        self.client = self._new_sdk_client()
        self.max_retries = resolved_max_retries
        configured_timeout_retries = (
            DEFAULT_CONFIG.intern_timeout_retries
            if timeout_retries is None
            else timeout_retries
        )
        self.timeout_retries = max(
            0, min(self.max_retries, int(configured_timeout_retries))
        )
        self.timeout = resolved_timeout
        self.last_request_summary: dict[str, Any] = {}
        self.request_history: list[dict[str, Any]] = []
        self.event_callback = event_callback
        self.request_controller = get_request_controller()
        self._runtime_guard = threading.local()

    def _new_sdk_client(self) -> Any:
        return InternSDKClient(
            api_key=self._sdk_api_key,
            base_url=self._sdk_base_url,
            timeout=self._sdk_timeout,
            # The outer loop below owns the retry count. Disable SDK retries
            # so max_retries is a real total cap rather than a multiplier.
            max_retries=0,
            # Local/system proxies can break TLS to the competition API.
            http_client=DefaultHttpxClient(trust_env=False),
        )

    def _replace_failed_sdk_client(self, failed_client: Any) -> None:
        """Detach a timed-out/failed connection pool before the next item."""

        if not all(
            hasattr(self, name)
            for name in (
                "_client_lock",
                "_sdk_api_key",
                "_sdk_base_url",
                "_sdk_timeout",
            )
        ):
            return
        with self._client_lock:
            if self.client is failed_client:
                self.client = self._new_sdk_client()

    def set_runtime_guard(
        self,
        cancel_event: threading.Event | None = None,
        deadline: float | None = None,
    ) -> None:
        """Attach the current problem's cancellation/deadline to this thread."""

        self._runtime_guard.cancel_event = cancel_event
        self._runtime_guard.deadline = deadline

    def clear_runtime_guard(self) -> None:
        """清除当前线程绑定的题目运行限制。"""

        self._runtime_guard.cancel_event = None
        self._runtime_guard.deadline = None
        self._runtime_guard.request_timeout_seconds = None

    def runtime_scope(self, *, deadline: float, request_timeout_seconds: float | None = None):
        """Capture the caller's guard, including for a bounded worker request."""

        parent_deadline = getattr(self._runtime_guard, "deadline", None)
        cancel_event = getattr(self._runtime_guard, "cancel_event", None)
        parent_timeout = getattr(self._runtime_guard, "request_timeout_seconds", None)
        effective = min(float(deadline), float(parent_deadline)) if parent_deadline is not None else float(deadline)
        effective_timeout = (min(request_timeout_seconds, parent_timeout)
            if request_timeout_seconds is not None and parent_timeout is not None
            else parent_timeout if request_timeout_seconds is None else request_timeout_seconds)
        @contextmanager
        def scope():
            previous_deadline = getattr(self._runtime_guard, "deadline", None)
            previous_cancel = getattr(self._runtime_guard, "cancel_event", None)
            previous_timeout = getattr(self._runtime_guard, "request_timeout_seconds", None)
            self.set_runtime_guard(cancel_event=cancel_event, deadline=effective)
            self._runtime_guard.request_timeout_seconds = effective_timeout
            try:
                yield
            finally:
                self.set_runtime_guard(cancel_event=previous_cancel, deadline=previous_deadline)
                self._runtime_guard.request_timeout_seconds = previous_timeout

        return scope()

    def request_scope(self, *, deadline: float, timeout_seconds: float):
        """Bound queueing by the task deadline and provider calls by their own cap."""

        timeout_seconds = float(timeout_seconds)
        if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
            raise ValueError("Request timeout must be finite and positive")
        return self.runtime_scope(deadline=deadline, request_timeout_seconds=timeout_seconds)

    def isolated_request_scope(self, *, deadline: float, timeout_seconds: float):
        """Run an already-admitted subtask on its own deadline.

        The normal request scope inherits the caller's deadline. CodeAgent is
        different: once the host admits its task, that task must finish before
        the host evaluates whether it crossed the caller's soft deadline.
        Preserve cancellation, but replace the inherited deadline.
        """

        timeout_seconds = float(timeout_seconds)
        if not math.isfinite(timeout_seconds) or timeout_seconds <= 0:
            raise ValueError("Request timeout must be finite and positive")
        cancel_event = getattr(self._runtime_guard, "cancel_event", None)
        previous_deadline = getattr(self._runtime_guard, "deadline", None)
        previous_cancel = getattr(self._runtime_guard, "cancel_event", None)
        previous_timeout = getattr(self._runtime_guard, "request_timeout_seconds", None)

        @contextmanager
        def scope():
            self.set_runtime_guard(cancel_event=cancel_event, deadline=float(deadline))
            self._runtime_guard.request_timeout_seconds = timeout_seconds
            try:
                yield
            finally:
                self.set_runtime_guard(
                    cancel_event=previous_cancel,
                    deadline=previous_deadline,
                )
                self._runtime_guard.request_timeout_seconds = previous_timeout

        return scope()

    def _remaining_runtime(self) -> float | None:
        """检查取消状态并返回题目剩余运行秒数。"""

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
        tool_choice: str | dict[str, Any] | None = None,
        temperature: float | None = None,
        top_p: float | None = None,
        max_tokens: int | None = None,
        thinking_mode: bool | None = None,
        state: dict[str, Any] | None = None,
        request_label: str = "",
    ) -> ChatCompletion:
        """Send one Intern-compatible request with documented top-level fields.

        Native tools and the optional ``thinking_mode`` switch are sent as
        top-level fields. They are never embedded in messages or tool calls.
        """

        request = _build_chat_request(
            messages,
            model=model or self.model,
            n=n,
            tools=tools,
            tool_choice=tool_choice,
            temperature=temperature,
            top_p=top_p,
            max_tokens=max_tokens,
            thinking_mode=thinking_mode,
            state=state,
        )
        self._remaining_runtime()

        request_summary = _request_summary(request)
        with self._client_lock:
            self.last_request_summary = request_summary
            self.request_history.append(dict(request_summary))
            request_number = len(self.request_history)
        started = time.monotonic()
        self._emit_event(
            "request_started",
            {
                "request_number": request_number,
                "request_label": str(request_label or ""),
                **request_summary,
            },
        )
        for attempt in range(self.max_retries + 1):
            slot_wait_started = time.monotonic()
            self._emit_event(
                "request_slot_wait_started",
                {
                    "request_number": request_number,
                    "request_label": str(request_label or ""),
                    "attempt": attempt + 1,
                    "elapsed_seconds": round(slot_wait_started - started, 3),
                    **self.request_controller.snapshot(),
                },
            )
            slot_budget = self._remaining_runtime()
            with self.request_controller.slot(max_wait=slot_budget):
                slot_acquired_at = time.monotonic()
                self._emit_event(
                    "request_slot_acquired",
                    {
                        "request_number": request_number,
                        "request_label": str(request_label or ""),
                        "attempt": attempt + 1,
                        "wait_seconds": round(slot_acquired_at - slot_wait_started, 3),
                        "elapsed_seconds": round(slot_acquired_at - started, 3),
                        **self.request_controller.snapshot(),
                    },
                )
                try:
                    remaining = self._remaining_runtime()
                except ClassifiedRequestError as exc:
                    self._emit_event(
                        "request_attempt_skipped",
                        {
                            "request_number": request_number,
                            "request_label": str(request_label or ""),
                            "attempt": attempt + 1,
                            "phase": "before_cooldown",
                            "elapsed_seconds": round(time.monotonic() - started, 3),
                            "reason": str(exc),
                            "error_category": exc.error_category,
                            **self.request_controller.snapshot(),
                        },
                    )
                    raise
                cooldown_snapshot = self.request_controller.snapshot()
                pending_cooldown = float(cooldown_snapshot.get("cooldown_seconds", 0.0) or 0.0)
                cooldown_started_at = time.monotonic()
                if pending_cooldown > 0:
                    self._emit_event(
                        "request_cooldown_started",
                        {
                            "request_number": request_number,
                            "request_label": str(request_label or ""),
                            "attempt": attempt + 1,
                            "wait_seconds": round(pending_cooldown, 3),
                            "elapsed_seconds": round(cooldown_started_at - started, 3),
                            **cooldown_snapshot,
                        },
                    )
                cooldown = self.request_controller.wait_for_cooldown(max_wait=remaining)
                if cooldown:
                    cooldown_finished_at = time.monotonic()
                    self._emit_event(
                        "request_cooldown_wait",
                        {
                            "request_number": request_number,
                            "request_label": str(request_label or ""),
                            "wait_seconds": round(cooldown, 3),
                            "started_elapsed_seconds": round(cooldown_started_at - started, 3),
                            "finished_elapsed_seconds": round(cooldown_finished_at - started, 3),
                            **self.request_controller.snapshot(),
                        },
                    )
                try:
                    remaining = self._remaining_runtime()
                except ClassifiedRequestError as exc:
                    self._emit_event(
                        "request_attempt_skipped",
                        {
                            "request_number": request_number,
                            "request_label": str(request_label or ""),
                            "attempt": attempt + 1,
                            "phase": "after_cooldown",
                            "elapsed_seconds": round(time.monotonic() - started, 3),
                            "reason": str(exc),
                            "error_category": exc.error_category,
                            **self.request_controller.snapshot(),
                        },
                    )
                    raise
                attempt_started_at = time.monotonic()
                request_timeout = min(self.timeout,
                    getattr(self._runtime_guard, "request_timeout_seconds", None) or self.timeout,
                    remaining if remaining is not None else self.timeout)
                # Persist each physical provider attempt.  A single logical
                # request can span several SDK calls after timeout/transport
                # failures; without this event the event log looks idle while
                # the retry loop is actively issuing another request.
                self._emit_event(
                    "request_attempt_started",
                    {
                        "request_number": request_number,
                        "request_label": str(request_label or ""),
                        "attempt": attempt + 1,
                        "elapsed_seconds": round(time.monotonic() - started, 3),
                        "attempt_started_after_slot_seconds": round(
                            attempt_started_at - slot_acquired_at, 3
                        ),
                        "remaining_runtime_seconds": (
                            round(remaining, 3) if remaining is not None else None
                        ),
                        "timeout_seconds": round(request_timeout, 3),
                        **self.request_controller.snapshot(),
                    },
                )
                budget = current_request_budget()
                if budget is not None:
                    budget.admit(str(request_label or "model_request"))
                pending_state = {"marked": False}
                pending_lock = threading.Lock()

                def mark_pending() -> None:
                    with pending_lock:
                        if pending_state["marked"]:
                            return
                        pending_state["marked"] = True
                    self.request_controller.mark_pending()

                def mark_complete() -> None:
                    with pending_lock:
                        if not pending_state["marked"]:
                            return
                        pending_state["marked"] = False
                    self.request_controller.mark_pending_complete()
                try:
                    with self._client_lock if hasattr(self, "_client_lock") else nullcontext():
                        request_client = self.client
                    with_options = getattr(request_client, "with_options", None)
                    if callable(with_options):
                        request_client = with_options(
                            timeout=request_timeout,
                            max_retries=0,
                        )
                    response = _call_with_hard_timeout(
                        lambda: request_client.chat.completions.create(
                            **_sdk_chat_request(request)
                        ),
                        request_timeout,
                        on_timeout=mark_pending,
                        on_complete=mark_complete,
                    )
                    self.request_controller.record_success()
                    self._emit_event(
                        "request_finished",
                        {
                            "request_number": request_number,
                            "request_label": str(request_label or ""),
                            "attempt": attempt + 1,
                            "elapsed_seconds": round(time.monotonic() - started, 3),
                            "attempt_elapsed_seconds": round(
                                time.monotonic() - attempt_started_at, 3
                            ),
                            "error_category": "",
                            **self.request_controller.snapshot(),
                            "response": _response_summary(response),
                        },
                    )
                    return response
                except Exception as exc:
                    category = classify_error(exc)
                    if category in {"timeout", "transport_error"}:
                        self._replace_failed_sdk_client(request_client)
                    retryable = (
                        bool(getattr(exc, "retryable"))
                        if isinstance(exc, ClassifiedRequestError)
                        else category in {"rate_limit", "transport_error", "timeout"}
                    )
                    backoff = self.request_controller.record_failure(category, attempt)
                    retry_limit = (
                        self.timeout_retries
                        if category == "timeout"
                        else self.max_retries
                    )
                    will_retry = bool(attempt < retry_limit and retryable)
                    self._emit_event(
                        "request_failed",
                        {
                            "request_number": request_number,
                            "request_label": str(request_label or ""),
                            "attempt": attempt + 1,
                            "elapsed_seconds": round(time.monotonic() - started, 3),
                            "attempt_elapsed_seconds": round(
                                time.monotonic() - attempt_started_at, 3
                            ),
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
                            pending_request=bool(
                                getattr(exc, "pending_request", False)
                            ),
                        ) from exc

        raise RuntimeError("unreachable request retry state")

    def _emit_event(self, event_type: str, content: dict[str, Any]) -> None:
        """向本地回调发送模型请求事件。"""

        callback = self.event_callback
        if not callable(callback):
            return
        try:
            callback(event_type, content)
        except Exception:
            return

def _response_summary(response: Any) -> dict[str, Any]:
    """Return useful local diagnostics without serializing the SDK object."""

    choices = _value_from_obj(response, "choices") or []
    choice = choices[0] if choices else None
    message = _value_from_obj(choice, "message") if choice else None
    content = _value_from_obj(message, "content") if message else ""
    reasoning_content = _value_from_obj(message, "reasoning_content") if message else ""
    refusal = _value_from_obj(message, "refusal") if message else ""
    finish_reason = _value_from_obj(choice, "finish_reason") if choice else ""
    tool_calls = _value_from_obj(message, "tool_calls") or [] if message else []
    usage = _value_from_obj(response, "usage")
    completion_details = _value_from_obj(usage, "completion_tokens_details")
    generation = inspect_generation(content, finish_reason=finish_reason)
    prompt_tokens = int(_value_from_obj(usage, "prompt_tokens") or 0)
    completion_tokens = int(_value_from_obj(usage, "completion_tokens") or 0)
    if tool_calls:
        response_state = "native_tool_calls"
    elif str(content or "").strip():
        response_state = "text_content"
    elif str(finish_reason or "").lower() in {"length", "token_limit"}:
        response_state = "empty_after_output_limit"
    elif str(finish_reason or "").lower() == "stop" and completion_tokens == 0:
        response_state = "empty_stop_zero_completion"
    elif str(finish_reason or "").lower() == "stop":
        response_state = "empty_stop"
    else:
        response_state = "empty_unknown"
    return {
        "response_id": str(_value_from_obj(response, "id") or ""),
        "response_model": str(_value_from_obj(response, "model") or ""),
        "system_fingerprint": str(_value_from_obj(response, "system_fingerprint") or ""),
        "finish_reason": finish_reason,
        "response_state": response_state,
        "content": str(content or "")[:4000],
        "content_chars": len(str(content or "")),
        "reasoning_content_chars": len(str(reasoning_content or "")),
        "refusal_chars": len(str(refusal or "")),
        "message_fields": _response_field_names(message),
        "choice_fields": _response_field_names(choice),
        "generation_status": generation["generation_status"],
        "generation_degenerated": generation["generation_degenerated"],
        "repeat_fragment": generation["repeat_fragment"],
        "repeat_count": generation["repeat_count"],
        "clean_prefix_chars": generation["clean_prefix_chars"],
        "usable_as_history": generation["usable_as_history"],
        "tool_calls": [
            str(_value_from_obj(_value_from_obj(call, "function"), "name") or "")
            for call in tool_calls
        ],
        "tool_call_count": len(tool_calls),
        "usage": {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": int(_value_from_obj(usage, "total_tokens") or 0),
            "reasoning_tokens": int(
                _value_from_obj(completion_details, "reasoning_tokens") or 0
            ),
        },
    }


def _response_field_names(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, dict):
        return sorted(str(key) for key in value)
    for attribute in ("model_fields_set", "__fields_set__"):
        names = getattr(value, attribute, None)
        if names:
            return sorted(str(name) for name in names)
    try:
        return sorted(str(name) for name in vars(value))
    except TypeError:
        return []


def _value_from_obj(value: Any, key: str) -> Any:
    """从字典或对象中读取指定字段。"""

    if isinstance(value, dict):
        return value.get(key)
    return getattr(value, key, None)


def _sdk_chat_request(request: dict[str, Any]) -> dict[str, Any]:
    """把通用请求转换为 OpenAI SDK 接受的参数。"""

    payload = dict(request)
    extra_body: dict[str, Any] = {}
    thinking_mode = payload.pop("thinking_mode", None)
    solve_state = payload.pop("state", None)
    if thinking_mode is not None:
        extra_body["thinking_mode"] = bool(thinking_mode)
    if solve_state is not None:
        extra_body["state"] = solve_state
    if extra_body:
        payload["extra_body"] = extra_body
    return payload


def _build_chat_request(
    messages: list[dict[str, Any]],
    *,
    model: str | None = None,
    n: int | None = None,
    tools: list[dict[str, Any]] | None = None,
    tool_choice: str | dict[str, Any] | None = None,
    temperature: float | None = None,
    top_p: float | None = None,
    max_tokens: int | None = None,
    thinking_mode: bool | None = None,
    state: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """组装并校验一次非流式单候选请求。"""

    request: dict[str, Any] = {"messages": messages}
    optional_values = {
        "model": model,
        "n": n,
        "tools": tools,
        "tool_choice": tool_choice,
        "temperature": temperature,
        "top_p": top_p,
        "max_tokens": max_tokens,
        "thinking_mode": None if thinking_mode is None else bool(thinking_mode),
        "state": state,
    }
    request.update(
        {key: value for key, value in optional_values.items() if value is not None}
    )
    return _validate_chat_request(request)


def _validate_chat_request(request: dict[str, Any]) -> dict[str, Any]:
    """检查请求字段及非流式单候选约束。"""

    allowed_fields = {
        "model",
        "messages",
        "tools",
        "tool_choice",
        "temperature",
        "top_p",
        "max_tokens",
        "thinking_mode",
        "state",
        "n",
    }
    unknown = sorted(set(request).difference(allowed_fields))
    if unknown:
        raise ValueError(f"unsupported chat request fields: {unknown}")
    if not isinstance(request.get("messages"), list) or not request["messages"]:
        raise ValueError("chat request requires a non-empty messages list")
    return request


def _request_summary(request: dict[str, Any]) -> dict[str, Any]:
    """提取不包含消息正文的请求摘要。"""

    messages = request.get("messages")
    tools = request.get("tools")
    message_chars = 0
    estimated_input_tokens = 0
    if isinstance(messages, list):
        for message in messages:
            if not isinstance(message, dict):
                continue
            content = str(message.get("content") or "")
            message_chars += len(content)
            non_ascii = sum(1 for char in content if ord(char) > 127)
            estimated_input_tokens += non_ascii + max(
                0, (len(content) - non_ascii + 3) // 4
            ) + 4
    return {
        "fields": sorted(str(key) for key in request if key != "messages"),
        "model": request.get("model", ""),
        "message_count": len(messages) if isinstance(messages, list) else 0,
        "message_chars": message_chars,
        "estimated_input_tokens": estimated_input_tokens,
        "message_roles": [
            str(message.get("role") or "")
            for message in messages
            if isinstance(message, dict)
        ] if isinstance(messages, list) else [],
        "state": dict(request.get("state") or {})
        if isinstance(request.get("state"), dict)
        else {},
        "tool_names": [
            str(item.get("function", {}).get("name") or "")
            for item in tools
            if isinstance(item, dict) and isinstance(item.get("function"), dict)
        ] if isinstance(tools, list) else [],
        "temperature": request.get("temperature"),
        "top_p": request.get("top_p"),
        "max_tokens": request.get("max_tokens"),
        "thinking_mode": request.get("thinking_mode"),
    }


__all__ = ["InternChatClient", "configure_request_controller", "get_request_controller"]

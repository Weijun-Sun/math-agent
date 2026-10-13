"""Per-problem provider request budget shared by workflow components."""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar, Token
import threading
from typing import Any, Iterator


class RequestBudgetExceeded(RuntimeError):
    """Raised before a provider request would exceed the problem budget."""

    error_category = "request_budget_exhausted"
    retryable = False
    pending_request = False


class ProblemRequestBudget:
    """Count admitted physical provider requests for one solve call."""

    def __init__(self, limit: int = 100, finalize_threshold: int = 95) -> None:
        self.limit = max(1, int(limit))
        self.finalize_threshold = max(1, min(self.limit, int(finalize_threshold)))
        self._count = 0
        self._lock = threading.Lock()
        self._by_label: dict[str, int] = {}

    def admit(self, label: str = "") -> int:
        normalized = str(label or "unknown")
        with self._lock:
            if self._count >= self.limit:
                raise RequestBudgetExceeded(
                    f"Per-problem provider request limit reached ({self.limit})."
                )
            if self._count >= self.finalize_threshold and not self.is_finalization_label(normalized):
                raise RequestBudgetExceeded(
                    f"Per-problem normal request threshold reached ({self.finalize_threshold})."
                )
            self._count += 1
            self._by_label[normalized] = self._by_label.get(normalized, 0) + 1
            return self._count

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            return {
                "limit": self.limit,
                "finalize_threshold": self.finalize_threshold,
                "used": self._count,
                "remaining": max(0, self.limit - self._count),
                "by_label": dict(sorted(self._by_label.items())),
            }

    @staticmethod
    def is_finalization_label(label: str) -> bool:
        return str(label or "").strip().lower() in {
            "answer_formatter",
            "answer_finalizer",
            "ensemble_arbitration",
        }

    def should_force_finalization(self) -> bool:
        with self._lock:
            return self._count >= self.finalize_threshold


_ACTIVE_BUDGET: ContextVar[ProblemRequestBudget | None] = ContextVar(
    "active_problem_request_budget", default=None
)


def current_request_budget() -> ProblemRequestBudget | None:
    return _ACTIVE_BUDGET.get()


@contextmanager
def request_budget_scope(budget: ProblemRequestBudget) -> Iterator[None]:
    token: Token[ProblemRequestBudget | None] = _ACTIVE_BUDGET.set(budget)
    try:
        yield
    finally:
        _ACTIVE_BUDGET.reset(token)


class BudgetedChatClient:
    """Proxy applying the active problem budget to ``client.chat``."""

    def __init__(self, client: Any) -> None:
        self._client = client

    def chat(self, *args: Any, **kwargs: Any) -> Any:
        budget = current_request_budget()
        if budget is None:
            return self._client.chat(*args, **kwargs)
        if getattr(self._client, "_counts_problem_requests", False):
            with request_budget_scope(budget):
                return self._client.chat(*args, **kwargs)
        budget.admit(str(kwargs.get("request_label") or "model_request"))
        return self._client.chat(*args, **kwargs)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._client, name)


__all__ = [
    "BudgetedChatClient",
    "ProblemRequestBudget",
    "RequestBudgetExceeded",
    "current_request_budget",
    "request_budget_scope",
]

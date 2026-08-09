"""Errors for the local Tool Protocol boundary."""

from __future__ import annotations

from typing import Any, Mapping


class ToolProtocolError(ValueError):
    """A request/result protocol error detected by the harness.

    Protocol errors happen before a callable is allowed to run, or while
    validating a returned structured result.  They are not mathematical
    contradictions and therefore carry explicit state-isolation flags.
    """

    def __init__(
        self,
        error_code: str,
        message: str,
        *,
        retryable: bool = False,
        details: Mapping[str, Any] | None = None,
    ) -> None:
        self.error_code = str(error_code or "INVALID_REQUEST").strip().upper()
        self.message = str(message or "tool protocol error").strip()
        self.retryable = bool(retryable)
        self.details = dict(details or {})
        super().__init__(f"{self.error_code}: {self.message}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "error_code": self.error_code,
            "message": self.message,
            "retryable": self.retryable,
            "details": dict(self.details),
            "affects_math_state": False,
            "replan_allowed": False,
        }


class ToolInvariantError(ToolProtocolError):
    """Fatal local harness failure; successful output was not materialized."""

    def __init__(self, message: str, *, details: Mapping[str, Any] | None = None) -> None:
        super().__init__(
            "HARNESS_INVARIANT_VIOLATION",
            message,
            retryable=False,
            details=details,
        )


def protocol_error(
    code: str,
    message: str,
    *,
    details: Mapping[str, Any] | None = None,
) -> ToolProtocolError:
    return ToolProtocolError(code, message, details=details)

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict


ERROR_CODES: tuple[str, ...] = (
    "PROTOCOL_PARSE_ERROR",
    "UNSUPPORTED_PROTOCOL_VERSION",
    "INVALID_MESSAGE_TYPE",
    "INVALID_ACTION",
    "ACTION_NOT_ALLOWED",
    "RESOURCE_NOT_FOUND",
    "TOOL_NOT_FOUND",
    "TOOL_NOT_ACTIVE",
    "INVALID_ARGUMENTS",
    "TOOL_EXECUTION_FAILED",
    "TOOL_RESULT_MISSING",
    "TOOL_DUPLICATE_FAILED_REQUEST",
    "TOOL_EVIDENCE_INVALID",
    "EVIDENCE_NOT_COMMITTED",
    "MISSING_REQUIRED_EVIDENCE",
    "CONCLUSION_DEPENDENCY_FAILED",
    "CONCLUSION_VERIFICATION_FAILED",
    "BUDGET_EXHAUSTED",
    "REROUTE_REQUIRED",
    "FINALIZATION_REJECTED",
    "HARNESS_INVARIANT_VIOLATION",
)


@dataclass
class MathMCPError:
    error_code: str
    message: str
    recoverable: bool = True
    suggested_action: str = ""
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "error_code": self.error_code,
            "message": self.message,
            "recoverable": self.recoverable,
            "suggested_action": self.suggested_action,
            "details": dict(self.details),
        }


def build_error(error_code: str, message: str, *, recoverable: bool = True, suggested_action: str = "", **details: Any) -> MathMCPError:
    return MathMCPError(
        error_code=error_code,
        message=message,
        recoverable=recoverable,
        suggested_action=suggested_action,
        details=dict(details),
    )


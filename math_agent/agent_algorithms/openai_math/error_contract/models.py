"""Typed models for the OpenAI-Math error contract."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any, Mapping


ERROR_CONTRACT_SCHEMA_VERSION = "1.0"


class ErrorCategory(str, Enum):
    STARTUP = "startup_error"
    PROTOCOL = "protocol_error"
    RATE_LIMIT = "rate_limit"
    TIMEOUT = "timeout"
    TRANSPORT = "transport_error"
    TOOL = "tool_error"
    PLAN = "plan_error"
    MATH = "math_error"
    VERIFICATION = "verification_error"
    DEPENDENCY = "dependency_error"
    STATE = "state_error"
    FINALIZATION = "finalization_error"
    BUDGET = "budget_exhausted"
    INTERNAL = "internal_error"


class ErrorSeverity(str, Enum):
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class RetryScope(str, Enum):
    NONE = "none"
    SAME_REQUEST = "same_request"
    SAME_REVIEWER = "same_reviewer"
    SAME_NODE = "same_node"
    SAME_ATTEMPT = "same_attempt"
    SAME_STEP = "same_step"
    PLAN_SUFFIX = "plan_suffix"
    WHOLE_PROBLEM = "whole_problem"


@dataclass(frozen=True)
class ErrorDefinition:
    """One canonical error code and its deterministic recovery semantics."""

    code: str
    category: ErrorCategory
    phase: str
    summary: str
    likely_causes: tuple[str, ...]
    recoverable: bool
    default_recovery: str
    retry_scope: RetryScope = RetryScope.NONE
    severity: ErrorSeverity = ErrorSeverity.ERROR
    increments_math_failure: bool = False
    affects_math_state: bool = False
    replan_allowed: bool = False
    required_context: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        value = asdict(self)
        value["category"] = self.category.value
        value["retry_scope"] = self.retry_scope.value
        value["severity"] = self.severity.value
        value["likely_causes"] = list(self.likely_causes)
        value["required_context"] = list(self.required_context)
        return value


@dataclass
class ErrorEvent:
    """A concrete runtime failure bound to a canonical definition."""

    error_id: str
    timestamp: str
    error_code: str
    category: str
    message: str
    cause: str
    node: str
    phase: str
    severity: str
    retryable: bool
    retry_scope: str
    recovery_action: str
    increments_math_failure: bool
    affects_math_state: bool
    replan_allowed: bool
    schema_version: str = ERROR_CONTRACT_SCHEMA_VERSION
    run_id: str = ""
    problem_id: str = ""
    plan_id: str = ""
    step_id: str = ""
    attempt_id: str = ""
    artifact_id: str = ""
    fact_id: str = ""
    request_id: str = ""
    reviewer_role: str = ""
    evidence_refs: list[str] = field(default_factory=list)
    secondary_causes: list[str] = field(default_factory=list)
    state_before_hash: str = ""
    state_after_hash: str = ""
    retry_count: int = 0
    backoff_seconds: float = 0.0
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ContractViolation:
    """A deterministic explanation of why an ErrorEvent is invalid."""

    field: str
    code: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


def event_to_dict(value: ErrorEvent | Mapping[str, Any]) -> dict[str, Any]:
    if isinstance(value, ErrorEvent):
        return value.to_dict()
    return dict(value)


__all__ = [
    "ContractViolation",
    "ERROR_CONTRACT_SCHEMA_VERSION",
    "ErrorCategory",
    "ErrorDefinition",
    "ErrorEvent",
    "ErrorSeverity",
    "RetryScope",
    "event_to_dict",
]

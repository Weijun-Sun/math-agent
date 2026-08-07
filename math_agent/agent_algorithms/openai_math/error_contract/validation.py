"""Construction and deterministic validation for canonical error events."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Mapping
from uuid import uuid4

from .catalog import ERROR_CATALOG, get_error_definition
from .models import (
    ERROR_CONTRACT_SCHEMA_VERSION,
    ContractViolation,
    ErrorCategory,
    ErrorEvent,
    event_to_dict,
)


def build_error_event(
    error_code: str,
    *,
    message: str = "",
    cause: str = "",
    node: str = "",
    phase: str = "",
    run_id: str = "",
    problem_id: str = "",
    plan_id: str = "",
    step_id: str = "",
    attempt_id: str = "",
    artifact_id: str = "",
    fact_id: str = "",
    request_id: str = "",
    reviewer_role: str = "",
    evidence_refs: list[str] | tuple[str, ...] | None = None,
    secondary_causes: list[str] | tuple[str, ...] | None = None,
    state_before_hash: str = "",
    state_after_hash: str = "",
    retry_count: int = 0,
    backoff_seconds: float = 0.0,
    details: Mapping[str, Any] | None = None,
    error_id: str = "",
    timestamp: str = "",
) -> ErrorEvent:
    definition = get_error_definition(error_code)
    rendered_message = str(message or definition.summary).strip()
    rendered_cause = str(cause or rendered_message).strip()
    return ErrorEvent(
        error_id=str(error_id or f"err_{uuid4().hex}"),
        timestamp=str(timestamp or datetime.now(timezone.utc).isoformat()),
        error_code=definition.code,
        category=definition.category.value,
        message=rendered_message,
        cause=rendered_cause,
        node=str(node or definition.phase),
        phase=str(phase or definition.phase),
        severity=definition.severity.value,
        retryable=definition.recoverable,
        retry_scope=definition.retry_scope.value,
        recovery_action=definition.default_recovery,
        increments_math_failure=definition.increments_math_failure,
        affects_math_state=definition.affects_math_state,
        replan_allowed=definition.replan_allowed,
        run_id=str(run_id or ""),
        problem_id=str(problem_id or ""),
        plan_id=str(plan_id or ""),
        step_id=str(step_id or ""),
        attempt_id=str(attempt_id or ""),
        artifact_id=str(artifact_id or ""),
        fact_id=str(fact_id or ""),
        request_id=str(request_id or ""),
        reviewer_role=str(reviewer_role or ""),
        evidence_refs=[str(item) for item in (evidence_refs or []) if str(item)],
        secondary_causes=[str(item) for item in (secondary_causes or []) if str(item)],
        state_before_hash=str(state_before_hash or ""),
        state_after_hash=str(state_after_hash or ""),
        retry_count=max(0, int(retry_count or 0)),
        backoff_seconds=max(0.0, float(backoff_seconds or 0.0)),
        details=dict(details or {}),
    )


def validate_error_event(value: ErrorEvent | Mapping[str, Any]) -> list[ContractViolation]:
    event = event_to_dict(value)
    violations: list[ContractViolation] = []

    def add(field: str, code: str, message: str) -> None:
        violations.append(ContractViolation(field=field, code=code, message=message))

    error_code = str(event.get("error_code") or "").strip().upper()
    definition = ERROR_CATALOG.get(error_code)
    if definition is None:
        add("error_code", "UNKNOWN_ERROR_CODE", "error_code must exist in ERROR_CATALOG")
        return violations

    required_text = ("error_id", "timestamp", "message", "cause", "node", "phase")
    for field in required_text:
        if not str(event.get(field) or "").strip():
            add(field, "MISSING_REQUIRED_FIELD", f"{field} must be non-empty")

    if str(event.get("schema_version") or "") != ERROR_CONTRACT_SCHEMA_VERSION:
        add("schema_version", "UNSUPPORTED_SCHEMA_VERSION", f"expected {ERROR_CONTRACT_SCHEMA_VERSION}")

    expected_values = {
        "category": definition.category.value,
        "severity": definition.severity.value,
        "retryable": definition.recoverable,
        "retry_scope": definition.retry_scope.value,
        "recovery_action": definition.default_recovery,
        "increments_math_failure": definition.increments_math_failure,
        "affects_math_state": definition.affects_math_state,
        "replan_allowed": definition.replan_allowed,
    }
    for field, expected in expected_values.items():
        if event.get(field) != expected:
            add(field, "DEFINITION_MISMATCH", f"{field} must be {expected!r} for {error_code}")

    for field in definition.required_context:
        if not str(event.get(field) or "").strip():
            add(field, "MISSING_ERROR_CONTEXT", f"{error_code} requires {field}")

    if bool(event.get("increments_math_failure")) and definition.category is not ErrorCategory.MATH:
        add("increments_math_failure", "NON_MATH_FAILURE_POLLUTION", "only math_error may increment math failure counters")

    if definition.category in {
        ErrorCategory.PROTOCOL,
        ErrorCategory.RATE_LIMIT,
        ErrorCategory.TIMEOUT,
        ErrorCategory.TRANSPORT,
        ErrorCategory.BUDGET,
    }:
        if bool(event.get("affects_math_state")):
            add("affects_math_state", "NON_MATH_STATE_POLLUTION", "operational errors cannot invalidate mathematical Facts")
        if bool(event.get("replan_allowed")):
            add("replan_allowed", "OPERATIONAL_REPLAN_FORBIDDEN", "operational errors must recover on the existing plan")

    if definition.affects_math_state and not str(event.get("state_before_hash") or ""):
        add("state_before_hash", "MISSING_STATE_SNAPSHOT", "state-changing errors must identify the pre-error state")

    for field in ("evidence_refs", "secondary_causes"):
        if not isinstance(event.get(field, []), list):
            add(field, "INVALID_FIELD_TYPE", f"{field} must be a list")
    if not isinstance(event.get("details", {}), dict):
        add("details", "INVALID_FIELD_TYPE", "details must be an object")
    try:
        if int(event.get("retry_count", 0)) < 0:
            add("retry_count", "INVALID_COUNTER", "retry_count cannot be negative")
    except (TypeError, ValueError):
        add("retry_count", "INVALID_FIELD_TYPE", "retry_count must be an integer")
    try:
        if float(event.get("backoff_seconds", 0.0)) < 0:
            add("backoff_seconds", "INVALID_COUNTER", "backoff_seconds cannot be negative")
    except (TypeError, ValueError):
        add("backoff_seconds", "INVALID_FIELD_TYPE", "backoff_seconds must be numeric")
    return violations


def assert_valid_error_event(value: ErrorEvent | Mapping[str, Any]) -> None:
    violations = validate_error_event(value)
    if violations:
        detail = "; ".join(f"{item.field}:{item.code}" for item in violations)
        raise ValueError(f"Invalid OpenAI-Math error event: {detail}")


def validate_state_invariants(snapshot: Mapping[str, Any]) -> list[ContractViolation]:
    """Check cross-field state combinations implicated by error handling."""

    violations: list[ContractViolation] = []

    def add(field: str, code: str, message: str) -> None:
        violations.append(ContractViolation(field=field, code=code, message=message))

    verification = snapshot.get("verification_report", {})
    if not isinstance(verification, Mapping):
        verification = {}
    status = str(verification.get("status") or "").strip().lower()
    recovery = str(verification.get("recovery_action") or "").strip().lower()
    reason = str(verification.get("reason_type") or "").strip()
    failure_count = _safe_int(snapshot.get("failure_count", verification.get("failure_count", 0)))
    step_status = str(snapshot.get("step_status") or verification.get("step_status") or "").lower()

    if status == "passed":
        if recovery and recovery != "advance":
            add("recovery_action", "PASSED_WITH_RECOVERY", "passed verification must use recovery_action=advance")
        if reason:
            add("reason_type", "PASSED_WITH_FAILURE_REASON", "passed verification cannot carry a failure reason")
        if failure_count != 0:
            add("failure_count", "PASSED_WITH_FAILURE_COUNT", "passed verification must reset failure_count to zero")
        if step_status and step_status != "completed":
            add("step_status", "PASSED_WITH_INCOMPLETE_STEP", "passed verification must complete the Step")

    if step_status == "completed" and failure_count > 0:
        add("failure_count", "COMPLETED_WITH_FAILURE_COUNT", "completed Step cannot retain a positive failure count")

    root_closed = bool(snapshot.get("root_obligation_closed", False))
    open_obligations = snapshot.get("open_obligations", []) or snapshot.get("proof_obligations", [])
    if root_closed and isinstance(open_obligations, (list, tuple, set)) and len(open_obligations) > 0:
        add("root_obligation_closed", "ROOT_CLOSED_WITH_OPEN_OBLIGATIONS", "root goal cannot close while required obligations remain open")

    current_verified = str(snapshot.get("current_verified_artifact_id") or "")
    current = str(snapshot.get("current_artifact_id") or "")
    if current_verified and current and current_verified != current:
        add("current_verified_artifact_id", "CURRENT_ARTIFACT_POINTER_CONFLICT", "current verified Artifact must be the current Artifact")
    return violations


def _safe_int(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


__all__ = [
    "assert_valid_error_event",
    "build_error_event",
    "validate_error_event",
    "validate_state_invariants",
]

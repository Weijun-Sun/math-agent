"""Compatibility mapping for legacy error fields.

The current solver still emits several historical vocabularies.  This module
maps them to canonical error codes without silently changing their meaning.
"""

from __future__ import annotations

from typing import Any

from .catalog import ERROR_CATALOG


CATEGORY_DEFAULT_CODES = {
    "startup_error": "AGENT_INITIALIZATION_FAILED",
    "protocol_error": "PROTOCOL_PARSE_ERROR",
    "rate_limit": "RATE_LIMITED",
    "timeout": "REQUEST_TIMEOUT",
    "transport_error": "TRANSPORT_ERROR",
    "tool_error": "TOOL_EXECUTION_FAILED",
    "plan_error": "PLAN_CONTRACT_INVALID",
    "math_error": "MATH_WRONG_CLAIM",
    "verification_error": "CONCLUSION_VERIFICATION_FAILED",
    "dependency_error": "DEPENDENCY_INVALID",
    "state_error": "STATE_INVARIANT_VIOLATION",
    "finalization_error": "FINALIZATION_REJECTED",
    "budget_exhausted": "BUDGET_EXHAUSTED",
    "internal_error": "INTERNAL_RESULT_MISMATCH",
}

LEGACY_ERROR_ALIASES = {
    # error_type values from tools and helper agents.
    "invalid_arguments": "INVALID_ARGUMENTS",
    "tool_failed_or_timed_out": "TOOL_EXECUTION_FAILED",
    "duplicate_failed_request": "TOOL_DUPLICATE_FAILED_REQUEST",
    "internal_result_mismatch": "INTERNAL_RESULT_MISMATCH",
    "code_agent_no_submission": "CODE_AGENT_NO_SUBMISSION",
    # verification reason_type values.
    "wrong_claim": "MATH_WRONG_CLAIM",
    "missing_justification": "MATH_MISSING_JUSTIFICATION",
    "invalid_dependency": "DEPENDENCY_INVALID",
    "method_failed": "MATH_METHOD_FAILED",
    "plan_invalid": "PLAN_CONTRACT_INVALID",
    "insufficient_information": "MATH_INSUFFICIENT_INFORMATION",
    # final answer failure_type values.
    "answer_formatting_failed": "ANSWER_FORMATTING_FAILED",
    "integration_failed": "INTEGRATION_FAILED",
    "invalid_final_answer": "INVALID_FINAL_ANSWER",
    "recovery_budget_exhausted_or_unverified": "BUDGET_EXHAUSTED",
    # common trace/audit labels.
    "review_protocol_error": "REVIEW_PROTOCOL_ERROR",
    "request_timeout": "REQUEST_TIMEOUT",
    "readtimeout": "REQUEST_TIMEOUT",
    "http_error": "HTTP_ERROR",
    "tool_result_dropped": "TOOL_RESULT_MISSING",
    "root_closure_conflict": "ROOT_CLOSURE_CONFLICT",
    "correct_but_not_finalized": "CORRECT_BUT_NOT_FINALIZED",
}


def canonical_error_code(value: Any, *, field: str = "") -> str:
    """Map one legacy category/code/type/reason to a canonical code.

    Unknown values are deliberately returned as an empty string.  Callers must
    emit a contract violation instead of inventing a new error at runtime.
    """

    raw = str(value or "").strip()
    if not raw:
        return ""
    upper = raw.upper()
    if upper in ERROR_CATALOG:
        return upper
    normalized = raw.casefold().replace("-", "_").replace(" ", "_")
    if normalized in LEGACY_ERROR_ALIASES:
        return LEGACY_ERROR_ALIASES[normalized]
    if field in {"category", "error_category"}:
        return CATEGORY_DEFAULT_CODES.get(normalized, "")
    return CATEGORY_DEFAULT_CODES.get(normalized, "")


def canonical_code_from_payload(payload: Any) -> str:
    """Resolve the most specific error field in a historical payload."""

    if not isinstance(payload, dict):
        return canonical_error_code(payload)
    for field in (
        "error_code",
        "error_type",
        "reason_type",
        "failure_type",
        "error_category",
        "category",
    ):
        code = canonical_error_code(payload.get(field), field=field)
        if code:
            return code
    return ""


def classify_exception(exc: Exception) -> str:
    """Classify host/provider exceptions into canonical request error codes."""

    explicit_code = canonical_error_code(getattr(exc, "error_code", ""))
    if explicit_code:
        return explicit_code
    explicit_category = canonical_error_code(
        getattr(exc, "error_category", ""), field="error_category"
    )
    if explicit_category:
        return explicit_category
    text = str(exc).casefold()
    if any(token in text for token in ("-20048", "request too frequent", "rate limit", "ratelimit")):
        return "RATE_LIMITED"
    if any(token in text for token in ("-20014", "too busy", "overloaded")):
        return "PROVIDER_OVERLOADED"
    if any(token in text for token in ("timeout", "timed out", "read timed out")):
        return "REQUEST_TIMEOUT"
    if any(token in text for token in ("protocol", "malformed", "invalid response")):
        return "PROTOCOL_PARSE_ERROR"
    if any(token in text for token in ("http", "status code", "response status")):
        return "HTTP_ERROR"
    return "TRANSPORT_ERROR"


__all__ = [
    "CATEGORY_DEFAULT_CODES",
    "LEGACY_ERROR_ALIASES",
    "canonical_code_from_payload",
    "canonical_error_code",
    "classify_exception",
]

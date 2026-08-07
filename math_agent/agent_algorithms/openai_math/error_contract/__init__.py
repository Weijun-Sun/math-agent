"""Public API for the OpenAI-Math error contract."""

from .catalog import ERROR_CATALOG, definitions_by_category, get_error_definition
from .compatibility import (
    CATEGORY_DEFAULT_CODES,
    LEGACY_ERROR_ALIASES,
    canonical_code_from_payload,
    canonical_error_code,
    classify_exception,
)
from .models import (
    ERROR_CONTRACT_SCHEMA_VERSION,
    ContractViolation,
    ErrorCategory,
    ErrorDefinition,
    ErrorEvent,
    ErrorSeverity,
    RetryScope,
)
from .validation import (
    assert_valid_error_event,
    build_error_event,
    validate_error_event,
    validate_state_invariants,
)


__all__ = [
    "CATEGORY_DEFAULT_CODES",
    "ERROR_CATALOG",
    "ERROR_CONTRACT_SCHEMA_VERSION",
    "LEGACY_ERROR_ALIASES",
    "ContractViolation",
    "ErrorCategory",
    "ErrorDefinition",
    "ErrorEvent",
    "ErrorSeverity",
    "RetryScope",
    "assert_valid_error_event",
    "build_error_event",
    "canonical_code_from_payload",
    "canonical_error_code",
    "classify_exception",
    "definitions_by_category",
    "get_error_definition",
    "validate_error_event",
    "validate_state_invariants",
]

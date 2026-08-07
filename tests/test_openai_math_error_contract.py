from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from math_agent.agent_algorithms.openai_math.error_contract import (
    ERROR_CATALOG,
    ErrorCategory,
    assert_valid_error_event,
    build_error_event,
    canonical_code_from_payload,
    canonical_error_code,
    classify_exception,
    validate_error_event,
    validate_state_invariants,
)
from math_agent.mathmcp.error_codes import ERROR_CODES as MATHMCP_ERROR_CODES


def test_catalog_has_unique_well_formed_definitions() -> None:
    assert len(ERROR_CATALOG) >= 80
    for code, definition in ERROR_CATALOG.items():
        assert code == definition.code
        assert code == code.upper()
        assert definition.summary
        assert definition.likely_causes
        assert definition.default_recovery
        if definition.increments_math_failure:
            assert definition.category is ErrorCategory.MATH


def test_all_mathmcp_error_codes_are_in_canonical_catalog() -> None:
    assert set(MATHMCP_ERROR_CODES) <= set(ERROR_CATALOG)


def test_chinese_error_catalog_matches_canonical_catalog() -> None:
    catalog_path = (
        Path(__file__).parents[1]
        / "math_agent"
        / "agent_algorithms"
        / "openai_math"
        / "error_contract"
        / "error_catalog.zh-CN.json"
    )
    document = json.loads(catalog_path.read_text(encoding="utf-8"))
    assert document["schema_version"] == "1.0"
    assert document["locale"] == "zh-CN"
    assert set(document["errors"]) == set(ERROR_CATALOG)
    for code, item in document["errors"].items():
        assert item["category"] == ERROR_CATALOG[code].category.value
        assert item["name_zh"].strip()
        assert item["meaning_zh"].strip()
        assert item["common_causes_zh"]
        assert all(cause.strip() for cause in item["common_causes_zh"])
        assert item["default_handling_zh"].strip()


def test_operational_errors_cannot_pollute_math_state_or_trigger_replan() -> None:
    operational = {
        ErrorCategory.PROTOCOL,
        ErrorCategory.RATE_LIMIT,
        ErrorCategory.TIMEOUT,
        ErrorCategory.TRANSPORT,
        ErrorCategory.BUDGET,
    }
    for definition in ERROR_CATALOG.values():
        if definition.category in operational:
            assert definition.increments_math_failure is False
            assert definition.affects_math_state is False
            assert definition.replan_allowed is False


def test_build_and_validate_protocol_error_event() -> None:
    event = build_error_event(
        "PROTOCOL_PARSE_ERROR",
        problem_id="problem_17",
        request_id="request_3",
        node="reason",
        message="Tool Call JSON was truncated",
        cause="finish_reason=length",
        details={"finish_reason": "length"},
    )
    assert event.category == "protocol_error"
    assert event.retry_scope == "same_request"
    assert event.increments_math_failure is False
    assert event.replan_allowed is False
    assert validate_error_event(event) == []
    assert_valid_error_event(event)


def test_state_changing_math_error_requires_location_and_snapshot() -> None:
    event = build_error_event(
        "MATH_WRONG_CLAIM",
        problem_id="problem_2",
        step_id="step_3",
        artifact_id="artifact_7",
        message="A counterexample disproves the monotonicity claim",
        cause="configuration HTH increases the proposed potential",
    )
    violations = validate_error_event(event)
    assert any(item.code == "MISSING_STATE_SNAPSHOT" for item in violations)

    event.state_before_hash = "state_before_123"
    assert validate_error_event(event) == []


def test_definition_drift_is_rejected() -> None:
    event = build_error_event(
        "RATE_LIMITED",
        problem_id="problem_4",
        request_id="request_9",
    ).to_dict()
    event["increments_math_failure"] = True
    event["replan_allowed"] = True
    codes = {item.code for item in validate_error_event(event)}
    assert "DEFINITION_MISMATCH" in codes
    assert "NON_MATH_FAILURE_POLLUTION" in codes
    assert "OPERATIONAL_REPLAN_FORBIDDEN" in codes


def test_legacy_fields_map_to_specific_canonical_codes() -> None:
    assert canonical_code_from_payload({"reason_type": "missing_justification"}) == "MATH_MISSING_JUSTIFICATION"
    assert canonical_code_from_payload({"failure_type": "answer_formatting_failed"}) == "ANSWER_FORMATTING_FAILED"
    assert canonical_code_from_payload({"error_type": "duplicate_failed_request"}) == "TOOL_DUPLICATE_FAILED_REQUEST"
    assert canonical_error_code("protocol_error", field="error_category") == "PROTOCOL_PARSE_ERROR"
    assert canonical_error_code("unknown_dynamic_label") == ""


def test_provider_exceptions_map_without_becoming_math_errors() -> None:
    assert classify_exception(RuntimeError("provider -20048 request too frequent")) == "RATE_LIMITED"
    assert classify_exception(RuntimeError("read timed out")) == "REQUEST_TIMEOUT"
    assert classify_exception(RuntimeError("malformed protocol response")) == "PROTOCOL_PARSE_ERROR"
    assert classify_exception(RuntimeError("connection reset")) == "TRANSPORT_ERROR"


def test_passed_verification_state_invariants() -> None:
    invalid = {
        "verification_report": {
            "status": "passed",
            "reason_type": "invalid_dependency",
            "recovery_action": "retry_current_step",
        },
        "step_status": "verifying",
        "failure_count": 2,
    }
    codes = {item.code for item in validate_state_invariants(invalid)}
    assert codes == {
        "PASSED_WITH_FAILURE_COUNT",
        "PASSED_WITH_FAILURE_REASON",
        "PASSED_WITH_INCOMPLETE_STEP",
        "PASSED_WITH_RECOVERY",
    }


def test_root_cannot_close_with_open_obligations() -> None:
    violations = validate_state_invariants(
        {
            "root_obligation_closed": True,
            "open_obligations": ["prove_sufficiency"],
        }
    )
    assert [item.code for item in violations] == ["ROOT_CLOSED_WITH_OPEN_OBLIGATIONS"]


def test_error_event_matches_json_schema() -> None:
    schema_path = (
        Path(__file__).parents[1]
        / "math_agent"
        / "agent_algorithms"
        / "openai_math"
        / "error_contract"
        / "error_event.schema.json"
    )
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    event = build_error_event(
        "TOOL_RESULT_MISSING",
        problem_id="problem_0",
        step_id="step_1",
        request_id="tool_1",
        message="Dispatcher returned no result",
        cause="results list was empty",
    ).to_dict()
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(event)

"""字段校验：ProblemRecord / ErrorCase / RuleCandidate。"""

from __future__ import annotations

from typing import Any

from tools.problem_pipeline.schemas import (
    CONFIRMED_ERROR_TYPES,
    FAILURE_STAGES,
    RULE_STATUS,
    SUSPECTED_ERROR_TYPE,
)


def validate_problem_record(record: dict[str, Any]) -> tuple[bool, list[str]]:
    """校验 ProblemRecord 必填字段。

    返回 (is_valid, error_messages)。
    """
    errors: list[str] = []

    if not record.get("id"):
        errors.append("缺少必填字段: id")
    if not record.get("problem"):
        errors.append("缺少必填字段: problem")
    if not record.get("answer"):
        errors.append("缺少必填字段: answer（答案缺失的题将标记为 unverified）")
    if not record.get("source"):
        errors.append("缺少必填字段: source")
    elif not isinstance(record.get("source"), dict):
        errors.append("source 必须是字典类型")

    difficulty = record.get("difficulty", "medium")
    if difficulty not in ("easy", "medium", "hard"):
        errors.append(f"difficulty 值不合法: {difficulty}（应为 easy/medium/hard）")

    verification_status = record.get("verification_status", "unverified")
    if verification_status not in ("verified", "unverified"):
        errors.append(f"verification_status 值不合法: {verification_status}")

    return len(errors) == 0, errors


def validate_error_case(record: dict[str, Any]) -> tuple[bool, list[str]]:
    """校验 ErrorCase 必填字段和枚举值合法性。

    返回 (is_valid, error_messages)。
    """
    errors: list[str] = []

    if not record.get("problem_id"):
        errors.append("缺少必填字段: problem_id")
    if not record.get("failure_type"):
        errors.append("缺少必填字段: failure_type")
    elif record["failure_type"] not in CONFIRMED_ERROR_TYPES + [SUSPECTED_ERROR_TYPE]:
        errors.append(f"failure_type 值不合法: {record['failure_type']}")

    failure_stage = record.get("failure_stage", "")
    if failure_stage and failure_stage not in FAILURE_STAGES:
        errors.append(f"failure_stage 值不合法: {failure_stage}")

    confidence = record.get("confidence", 0.0)
    if not isinstance(confidence, (int, float)):
        errors.append("confidence 必须是数值类型")
    elif confidence < 0.0 or confidence > 1.0:
        errors.append(f"confidence 超出范围 [0, 1]: {confidence}")

    return len(errors) == 0, errors


def validate_rule_candidate(record: dict[str, Any]) -> tuple[bool, list[str]]:
    """校验 RuleCandidate 必填字段和门槛条件。

    返回 (is_valid, error_messages)。
    """
    errors: list[str] = []

    if not record.get("rule_id"):
        errors.append("缺少必填字段: rule_id")
    if not record.get("scope"):
        errors.append("缺少必填字段: scope")
    if not record.get("failure_type"):
        errors.append("缺少必填字段: failure_type")
    if not record.get("trigger"):
        errors.append("缺少必填字段: trigger")

    proposed_action = record.get("proposed_action", {})
    if not isinstance(proposed_action, dict):
        errors.append("proposed_action 必须是字典类型")
    elif not proposed_action.get("target_file"):
        errors.append("proposed_action 缺少 target_file")
    elif not proposed_action.get("target_component"):
        errors.append("proposed_action 缺少 target_component")

    support = record.get("support", 0)
    if not isinstance(support, int) or support < 0:
        errors.append("support 必须是非负整数")

    status = record.get("status", RULE_STATUS)
    if status != RULE_STATUS:
        errors.append(f"status 必须为 '{RULE_STATUS}'，实际为 '{status}'")

    confidence = record.get("confidence", 0.0)
    if not isinstance(confidence, (int, float)):
        errors.append("confidence 必须是数值类型")
    elif confidence < 0.0 or confidence > 0.95:
        errors.append(f"confidence 超出范围 [0, 0.95]: {confidence}")

    return len(errors) == 0, errors

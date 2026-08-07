"""Deterministic Tool Intent validation and transaction lifecycle support.

The controller LLM proposes intents.  This module is the harness boundary that
decides whether an intent may become an executable tool request.  It owns no
mathematical truth decisions and never writes to the Fact Ledger.
"""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
import re
from typing import Any, Iterable, Mapping


TOOL_TRANSACTION_STATES = frozenset(
    {
        "CREATED",
        "VALIDATED",
        "EXECUTING",
        "SUCCEEDED",
        "MATERIALIZED",
        "CONSUMED",
        "FAILED",
    }
)

_SUCCESS_STATES = frozenset({"SUCCEEDED", "MATERIALIZED", "CONSUMED"})
_FINAL_ANSWER_ANCHORS = (
    re.compile(r"\b(?:known|correct|final)\s+answer\s+(?:is|equals)\b", re.IGNORECASE),
    re.compile(r"(?:已知|正确|最终)答案(?:是|为|等于)"),
)


class ToolTransactionInvariantError(RuntimeError):
    """Fatal harness error raised when a tool transaction loses integrity."""

    error_code = "HARNESS_INVARIANT_VIOLATION"
    error_category = "protocol_error"
    retryable = False

    def __init__(self, error: Mapping[str, Any]) -> None:
        self.error = deepcopy(dict(error or {}))
        details = self.error.get("details", {}) or {}
        transaction_id = str(details.get("transaction_id") or "unknown")
        message = str(self.error.get("message") or "tool transaction invariant violated")
        super().__init__(
            f"{self.error_code}: transaction_id={transaction_id}: {message}"
        )


def allowed_tools_for_state(
    candidate_tools: Iterable[str],
    solve_state: Mapping[str, Any],
    *,
    available_tools: Iterable[str],
    max_step_tool_calls: int,
) -> list[str]:
    """Return the exact whitelist that may be exposed in the current turn."""

    available = {str(item).strip() for item in available_tools if str(item).strip()}
    disabled = {
        str(item).strip()
        for item in solve_state.get("disabled_tools", []) or []
        if str(item).strip()
    }
    allowed = [
        name
        for name in dict.fromkeys(str(item).strip() for item in candidate_tools)
        if name and name in available and name not in disabled
    ]
    step_id = str(solve_state.get("current_step_id") or "").strip()
    if not step_id:
        return allowed
    counts = solve_state.get("step_tool_call_counts", {}) or {}
    used = _safe_int(counts.get(step_id), 0) if isinstance(counts, Mapping) else 0
    exhausted = max_step_tool_calls >= 0 and used >= max_step_tool_calls
    return [] if exhausted else allowed


def remaining_tool_calls_for_state(
    solve_state: Mapping[str, Any],
    *,
    max_step_tool_calls: int,
) -> int | None:
    if max_step_tool_calls < 0:
        return None
    step_id = str(solve_state.get("current_step_id") or "").strip()
    if not step_id:
        return None
    counts = solve_state.get("step_tool_call_counts", {}) or {}
    used = _safe_int(counts.get(step_id), 0) if isinstance(counts, Mapping) else 0
    return max(0, max_step_tool_calls - used)


def register_tool_intents(
    solve_state: Mapping[str, Any],
    requests: Iterable[Mapping[str, Any]],
    *,
    problem_id: str,
    step_id: str,
    attempt_id: str,
    allowed_tools: Iterable[str],
    remaining_tool_calls: int | None,
) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any]]:
    """Validate LLM Tool Intents and register executable transactions.

    Validation is intentionally layered: schema, current state, then a narrow
    semantic precheck.  The first failure rejects the complete action so a
    partially valid batch can never execute by accident.
    """

    updated = dict(solve_state or {})
    transactions = deepcopy(dict(updated.get("tool_transactions", {}) or {}))
    index = dict(updated.get("tool_transaction_index", {}) or {})
    normalized_requests: list[dict[str, Any]] = []
    allowed = {str(item).strip() for item in allowed_tools if str(item).strip()}
    request_list = list(requests or [])

    if remaining_tool_calls is not None and len(request_list) > max(0, remaining_tool_calls):
        return updated, [], _error(
            "BUDGET_EXHAUSTED",
            f"requested {len(request_list)} tools with only {remaining_tool_calls} calls remaining",
            layer="state",
        )

    for position, value in enumerate(request_list, start=1):
        schema_error = _schema_validate(value, position)
        if schema_error:
            return updated, [], schema_error
        request = dict(value)
        request_id = str(
            request.get("id") or request.get("request_id") or f"tool_intent_{position}"
        ).strip()
        tool_name = str(request.get("tool_name") or "").strip()
        arguments = dict(request.get("arguments") or {})
        request["id"] = request_id
        request["request_id"] = request_id
        request["tool_call_id"] = str(request.get("tool_call_id") or request_id)
        request["tool_name"] = tool_name
        request["arguments"] = arguments

        if tool_name not in allowed:
            return updated, [], _error(
                "ACTION_NOT_ALLOWED",
                f"tool '{tool_name}' is not allowed in the current SolveState",
                layer="state",
                tool_name=tool_name,
                request_id=request_id,
            )
        semantic_error = _semantic_precheck(
            arguments,
            solve_state=updated,
            request_id=request_id,
            tool_name=tool_name,
        )
        if semantic_error:
            return updated, [], semantic_error

        key = idempotency_key(
            problem_id=problem_id,
            step_id=step_id,
            attempt_id=attempt_id,
            tool_name=tool_name,
            arguments=arguments,
        )
        conflicting_request = next(
            (
                item
                for item in transactions.values()
                if isinstance(item, Mapping)
                and request_id in list(item.get("request_ids", []) or [])
                and str(item.get("idempotency_key") or "") != key
            ),
            None,
        )
        if conflicting_request is not None:
            return updated, [], _error(
                "INVALID_ARGUMENTS",
                "request_id was reused for a different Tool Intent",
                layer="state",
                request_id=request_id,
                previous_transaction_id=str(
                    conflicting_request.get("transaction_id") or ""
                ),
            )
        transaction_id = str(index.get(key) or f"tx_{key[:24]}")
        existing = transactions.get(transaction_id)
        if isinstance(existing, dict) and str(existing.get("status") or "") in _SUCCESS_STATES:
            if not _has_result(existing.get("raw_result")) or not str(existing.get("artifact_id") or ""):
                return updated, [], _error(
                    "HARNESS_INVARIANT_VIOLATION",
                    "a successful transaction has no raw_result or artifact_id",
                    layer="state",
                    transaction_id=transaction_id,
                    request_id=request_id,
                )
            reused = dict(request)
            reused["transaction_id"] = transaction_id
            reused["idempotency_key"] = key
            reused["reuse_transaction_id"] = transaction_id
            normalized_requests.append(reused)
            existing = deepcopy(existing)
            existing["reuse_count"] = _safe_int(existing.get("reuse_count"), 0) + 1
            existing["request_ids"] = list(
                dict.fromkeys([*list(existing.get("request_ids", []) or []), request_id])
            )
            transactions[transaction_id] = existing
            continue

        if isinstance(existing, dict) and str(existing.get("status") or "") in {
            "VALIDATED",
            "EXECUTING",
        }:
            return updated, [], _error(
                "ACTION_NOT_ALLOWED",
                "an equivalent tool transaction is already in flight",
                layer="state",
                transaction_id=transaction_id,
                request_id=request_id,
            )

        transaction = _new_transaction(
            transaction_id=transaction_id,
            idempotency_key_value=key,
            problem_id=problem_id,
            step_id=step_id,
            attempt_id=attempt_id,
            request_id=request_id,
            tool_call_id=request["tool_call_id"],
            tool_name=tool_name,
            arguments=arguments,
        )
        transaction = transition_transaction(transaction, "VALIDATED")
        transactions[transaction_id] = transaction
        index[key] = transaction_id
        request["transaction_id"] = transaction_id
        request["idempotency_key"] = key
        normalized_requests.append(request)

    updated["tool_transactions"] = transactions
    updated["tool_transaction_index"] = index
    updated["tool_transaction_errors"] = []
    updated["tool_transaction_metrics"] = transaction_metrics(updated)
    return updated, normalized_requests, {}


def transition_transaction(
    transaction: Mapping[str, Any],
    status: str,
    **updates: Any,
) -> dict[str, Any]:
    normalized = str(status or "").strip().upper()
    if normalized not in TOOL_TRANSACTION_STATES:
        raise ValueError(f"unsupported tool transaction status: {status}")
    value = deepcopy(dict(transaction or {}))
    value.update(updates)
    value["status"] = normalized
    value["updated_at"] = _now()
    history = list(value.get("status_history", []) or [])
    if not history or str(history[-1].get("status") or "") != normalized:
        history.append({"status": normalized, "timestamp": value["updated_at"]})
    value["status_history"] = history
    return value


def transaction_result_for_reuse(
    transaction: Mapping[str, Any],
    *,
    request_id: str,
) -> dict[str, Any]:
    """Rebuild a dispatcher-shaped result without performing real execution."""

    return {
        "request_id": str(request_id or ""),
        "tool_name": str(transaction.get("tool_name") or ""),
        "status": str(transaction.get("execution_status") or "success"),
        "result": deepcopy(transaction.get("raw_result")),
        "error": "",
        "result_type": str(transaction.get("result_type") or ""),
        "evidence": f"reused_transaction:{transaction.get('transaction_id', '')}",
        "retryable": False,
        "error_type": "",
        "error_code": "",
        "message": "",
        "cached": True,
        "cache_key": str(transaction.get("idempotency_key") or ""),
        "executed": False,
        "transaction_id": str(transaction.get("transaction_id") or ""),
        "artifact_id": str(transaction.get("artifact_id") or ""),
    }


def materialize_transaction(
    solve_state: Mapping[str, Any],
    transaction_id: str,
    result: Mapping[str, Any],
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Persist one dispatcher result and enforce success materialization."""

    updated = dict(solve_state or {})
    transactions = deepcopy(dict(updated.get("tool_transactions", {}) or {}))
    transaction = deepcopy(dict(transactions.get(transaction_id, {}) or {}))
    if not transaction:
        return updated, {}, _error(
            "HARNESS_INVARIANT_VIOLATION",
            "dispatcher result does not reference a registered transaction",
            layer="state",
            transaction_id=transaction_id,
        )

    execution_status = str(result.get("status") or "failed").strip().lower()
    raw_result = deepcopy(result.get("result"))
    inner_status = (
        str(raw_result.get("status") or "").strip().lower()
        if isinstance(raw_result, Mapping)
        else ""
    )
    execution_succeeded = (
        execution_status in {"success", "llm_returned"}
        and _has_result(raw_result)
        and inner_status not in {"failed", "blocked"}
    )
    if not execution_succeeded:
        error_code = _execution_error_code(result)
        transaction = transition_transaction(
            transaction,
            "FAILED",
            execution_status=execution_status,
            raw_result=raw_result,
            error_code=error_code,
            error=str(result.get("error") or result.get("message") or "tool execution failed"),
            retryable=bool(result.get("retryable", False)),
        )
        transactions[transaction_id] = transaction
        updated["tool_transactions"] = transactions
        return updated, {}, {}

    transaction = transition_transaction(
        transaction,
        "SUCCEEDED",
        execution_status=execution_status,
        raw_result=raw_result,
        result_type=str(result.get("result_type") or ""),
        error_code="",
        error="",
        retryable=False,
    )
    artifact_id = str(transaction.get("artifact_id") or f"tool_artifact_{transaction_id[3:]}")
    artifact = {
        "artifact_id": artifact_id,
        "transaction_id": transaction_id,
        "idempotency_key": str(transaction.get("idempotency_key") or ""),
        "problem_id": str(transaction.get("problem_id") or ""),
        "step_id": str(transaction.get("step_id") or ""),
        "attempt_id": str(transaction.get("attempt_id") or ""),
        "request_id": str(transaction.get("request_id") or ""),
        "tool_call_id": str(transaction.get("tool_call_id") or ""),
        "tool_name": str(transaction.get("tool_name") or ""),
        "arguments": deepcopy(transaction.get("arguments", {})),
        "raw_result": raw_result,
        "status": "candidate",
        "verification_status": "pending",
        "usable_as_premise": False,
        "error_code": "",
        "created_at": _now(),
    }
    artifacts = deepcopy(dict(updated.get("tool_artifacts", {}) or {}))
    artifacts[artifact_id] = artifact
    transaction = transition_transaction(transaction, "MATERIALIZED", artifact_id=artifact_id)
    transactions[transaction_id] = transaction
    updated["tool_transactions"] = transactions
    updated["tool_artifacts"] = artifacts
    return updated, artifact, {}


def assert_tool_transaction_invariants(solve_state: Mapping[str, Any]) -> list[dict[str, Any]]:
    transactions = solve_state.get("tool_transactions", {}) or {}
    artifacts = solve_state.get("tool_artifacts", {}) or {}
    errors: list[dict[str, Any]] = []
    if not isinstance(transactions, Mapping) or not isinstance(artifacts, Mapping):
        return [_error("HARNESS_INVARIANT_VIOLATION", "tool transaction stores must be objects", layer="state")]
    for transaction_id, value in transactions.items():
        if not isinstance(value, Mapping):
            errors.append(_error("HARNESS_INVARIANT_VIOLATION", "transaction must be an object", layer="state", transaction_id=transaction_id))
            continue
        status = str(value.get("status") or "")
        if status not in TOOL_TRANSACTION_STATES:
            errors.append(_error("HARNESS_INVARIANT_VIOLATION", "transaction has an invalid status", layer="state", transaction_id=transaction_id))
            continue
        if status in _SUCCESS_STATES:
            artifact_id = str(value.get("artifact_id") or "")
            if not _has_result(value.get("raw_result")) or not artifact_id or artifact_id not in artifacts:
                errors.append(_error("HARNESS_INVARIANT_VIOLATION", "successful transaction is not materialized", layer="state", transaction_id=transaction_id))
    return errors


def enforce_tool_transaction_invariants(
    solve_state: Mapping[str, Any],
    *,
    additional_errors: Iterable[Mapping[str, Any]] = (),
) -> None:
    """Stop execution immediately when any harness invariant is violated."""

    errors = [
        dict(item)
        for item in additional_errors
        if isinstance(item, Mapping)
        and str(item.get("error_code") or "") == "HARNESS_INVARIANT_VIOLATION"
    ]
    errors.extend(assert_tool_transaction_invariants(solve_state))
    if errors:
        raise ToolTransactionInvariantError(errors[0])


def transaction_metrics(solve_state: Mapping[str, Any]) -> dict[str, int]:
    transactions = solve_state.get("tool_transactions", {}) or {}
    artifacts = solve_state.get("tool_artifacts", {}) or {}
    values = [item for item in transactions.values() if isinstance(item, Mapping)] if isinstance(transactions, Mapping) else []
    successful = [item for item in values if str(item.get("status") or "") in _SUCCESS_STATES]
    return {
        "transaction_count": len(values),
        "successful_count": len(successful),
        "failed_count": sum(str(item.get("status") or "") == "FAILED" for item in values),
        "materialized_count": sum(str(item.get("status") or "") in {"MATERIALIZED", "CONSUMED"} for item in values),
        "consumed_count": sum(str(item.get("status") or "") == "CONSUMED" for item in values),
        "reuse_count": sum(_safe_int(item.get("reuse_count"), 0) for item in values),
        "real_execution_count": sum(
            any(str(entry.get("status") or "") == "EXECUTING" for entry in item.get("status_history", []) or [])
            for item in values
        ),
        "successful_tool_result_loss": sum(not _has_result(item.get("raw_result")) for item in successful),
        "successful_tool_without_artifact": sum(
            not str(item.get("artifact_id") or "")
            or str(item.get("artifact_id") or "") not in artifacts
            for item in successful
        ),
        "unavailable_tool_execution": sum(
            str(item.get("error_code") or "") in {"TOOL_NOT_FOUND", "TOOL_NOT_ACTIVE"}
            and any(str(entry.get("status") or "") == "EXECUTING" for entry in item.get("status_history", []) or [])
            for item in values
        ),
    }


def unconsumed_transaction_context(solve_state: Mapping[str, Any]) -> list[dict[str, Any]]:
    transactions = solve_state.get("tool_transactions", {}) or {}
    artifacts = solve_state.get("tool_artifacts", {}) or {}
    context: list[dict[str, Any]] = []
    if not isinstance(transactions, Mapping) or not isinstance(artifacts, Mapping):
        return context
    for transaction in transactions.values():
        if not isinstance(transaction, Mapping) or str(transaction.get("status") or "") != "MATERIALIZED":
            continue
        artifact = artifacts.get(str(transaction.get("artifact_id") or ""))
        if not isinstance(artifact, Mapping):
            continue
        context.append(
            {
                "transaction_id": transaction.get("transaction_id", ""),
                "artifact_id": artifact.get("artifact_id", ""),
                "request_id": transaction.get("request_id", ""),
                "tool_name": artifact.get("tool_name", ""),
                "raw_result": artifact.get("raw_result"),
                "status": "candidate",
                "usable_as_premise": False,
            }
        )
    return context


def mark_transactions_consumed(
    solve_state: Mapping[str, Any],
    transaction_ids: Iterable[str],
) -> dict[str, Any]:
    updated = dict(solve_state or {})
    transactions = deepcopy(dict(updated.get("tool_transactions", {}) or {}))
    for transaction_id in transaction_ids:
        value = transactions.get(str(transaction_id))
        if isinstance(value, dict) and str(value.get("status") or "") == "MATERIALIZED":
            transactions[str(transaction_id)] = transition_transaction(value, "CONSUMED")
    updated["tool_transactions"] = transactions
    updated["tool_transaction_metrics"] = transaction_metrics(updated)
    return updated


def recover_step_submission_from_latest_artifact(
    solve_state: Mapping[str, Any],
    *,
    step_id: str,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build one candidate Step submission from the latest successful Tool Artifact.

    This is a protocol recovery operation, not a truth promotion. The returned
    text must still pass through commit_step and the Step Verifier before it
    can become a Fact.
    """

    updated = dict(solve_state or {})
    artifacts = updated.get("tool_artifacts", {}) or {}
    if not step_id or not isinstance(artifacts, Mapping):
        return updated, {}
    submitted_ids = {
        str(item)
        for item in updated.get("auto_submitted_tool_artifact_ids", []) or []
        if str(item).strip()
    }
    candidates = [
        item
        for item in artifacts.values()
        if isinstance(item, Mapping)
        and str(item.get("step_id") or "").strip() == step_id
        and str(item.get("status") or "").strip().lower() == "candidate"
    ]
    if not candidates:
        return updated, {}
    # Never walk backwards into stale helper output. If the newest Artifact
    # was already submitted, recovery has no new evidence to contribute.
    artifact = candidates[-1]
    artifact_id = str(artifact.get("artifact_id") or "").strip()
    if artifact_id in submitted_ids:
        return updated, {}
    result_text = _tool_result_text(artifact.get("raw_result"))
    if result_text:
        updated["auto_submitted_tool_artifact_ids"] = [
            *sorted(submitted_ids),
            artifact_id,
        ]
        return updated, {
            "step_id": step_id,
            "result": result_text,
            "status": "success",
            "source_tool_artifact_id": artifact_id,
            "source_transaction_id": str(artifact.get("transaction_id") or ""),
        }
    return updated, {}


def current_attempt_id(solve_state: Mapping[str, Any], step_id: str) -> str:
    plan = solve_state.get("plan_state", {}) or {}
    steps = plan.get("steps", {}) if isinstance(plan, Mapping) else {}
    step = steps.get(step_id, {}) if isinstance(steps, Mapping) else {}
    return str(step.get("current_attempt_id") or "") if isinstance(step, Mapping) else ""


def _tool_result_text(raw_result: Any) -> str:
    if isinstance(raw_result, Mapping):
        for key in ("result", "content", "answer", "output"):
            value = raw_result.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
        return ""
    return str(raw_result or "").strip()


def problem_id_from_state(state: Mapping[str, Any]) -> str:
    metadata = state.get("metadata", {}) or {}
    if not isinstance(metadata, Mapping):
        metadata = {}
    return str(metadata.get("problem_id") or metadata.get("idx") or "problem_unknown")


def idempotency_key(
    *,
    problem_id: str,
    step_id: str,
    attempt_id: str,
    tool_name: str,
    arguments: Mapping[str, Any],
) -> str:
    payload = {
        "problem_id": str(problem_id or ""),
        "step_id": str(step_id or ""),
        "attempt_id": str(attempt_id or ""),
        "tool_name": str(tool_name or ""),
        "arguments": arguments,
    }
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _new_transaction(
    *,
    transaction_id: str,
    idempotency_key_value: str,
    problem_id: str,
    step_id: str,
    attempt_id: str,
    request_id: str,
    tool_call_id: str,
    tool_name: str,
    arguments: Mapping[str, Any],
) -> dict[str, Any]:
    created_at = _now()
    return {
        "transaction_id": transaction_id,
        "idempotency_key": idempotency_key_value,
        "problem_id": str(problem_id or ""),
        "step_id": str(step_id or ""),
        "attempt_id": str(attempt_id or ""),
        "request_id": str(request_id or ""),
        "request_ids": [str(request_id or "")],
        "tool_call_id": str(tool_call_id or request_id or ""),
        "tool_name": str(tool_name or ""),
        "arguments": deepcopy(dict(arguments or {})),
        "status": "CREATED",
        "raw_result": None,
        "artifact_id": "",
        "error_code": "",
        "error": "",
        "retryable": False,
        "reuse_count": 0,
        "created_at": created_at,
        "updated_at": created_at,
        "status_history": [{"status": "CREATED", "timestamp": created_at}],
    }


def _schema_validate(value: Any, position: int) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        return _error("SCHEMA_VALIDATION_FAILED", f"tool intent {position} must be an object", layer="schema")
    tool_name = str(value.get("tool_name") or "").strip()
    if not tool_name:
        return _error("INVALID_ARGUMENTS", f"tool intent {position} has no tool_name", layer="schema")
    arguments = value.get("arguments")
    if not isinstance(arguments, Mapping):
        return _error("INVALID_ARGUMENTS", f"arguments for '{tool_name}' must be an object", layer="schema", tool_name=tool_name)
    try:
        json.dumps(arguments, ensure_ascii=False, sort_keys=True)
    except (TypeError, ValueError) as exc:
        return _error("SCHEMA_VALIDATION_FAILED", f"arguments for '{tool_name}' are not JSON serializable: {exc}", layer="schema", tool_name=tool_name)
    return {}


def _semantic_precheck(
    arguments: Mapping[str, Any],
    *,
    solve_state: Mapping[str, Any],
    request_id: str,
    tool_name: str,
) -> dict[str, Any]:
    fact_ids = _explicit_ids(arguments, singular="fact_id", plural="fact_ids")
    facts = solve_state.get("fact_ledger", {}) or {}
    for fact_id in fact_ids:
        fact = facts.get(fact_id) if isinstance(facts, Mapping) else None
        if not (
            isinstance(fact, Mapping)
            and str(fact.get("status") or "").lower() == "verified"
            and bool(fact.get("active", True))
        ):
            return _error(
                "DEPENDENCY_INVALID",
                f"tool intent references unavailable verified Fact '{fact_id}'",
                layer="semantic",
                request_id=request_id,
                tool_name=tool_name,
                fact_id=fact_id,
            )

    artifact_ids = _explicit_ids(arguments, singular="artifact_id", plural="artifact_ids")
    tool_artifacts = solve_state.get("tool_artifacts", {}) or {}
    plan = solve_state.get("plan_state", {}) or {}
    plan_artifacts = plan.get("artifacts", {}) if isinstance(plan, Mapping) else {}
    for artifact_id in artifact_ids:
        artifact = None
        if isinstance(tool_artifacts, Mapping):
            artifact = tool_artifacts.get(artifact_id)
        if artifact is None and isinstance(plan_artifacts, Mapping):
            artifact = plan_artifacts.get(artifact_id)
        invalid = not isinstance(artifact, Mapping) or str(
            artifact.get("status") or ""
        ).lower() in {"rejected", "revoked", "superseded", "archived"}
        if invalid:
            return _error(
                "TOOL_EVIDENCE_INVALID",
                f"tool intent references unavailable Artifact '{artifact_id}'",
                layer="semantic",
                request_id=request_id,
                tool_name=tool_name,
                artifact_id=artifact_id,
            )

    expected_output = str(arguments.get("expected_output") or "")
    if any(pattern.search(expected_output) for pattern in _FINAL_ANSWER_ANCHORS):
        return _error(
            "TOOL_EVIDENCE_INVALID",
            "expected_output hard-codes an unverified final answer",
            layer="semantic",
            request_id=request_id,
            tool_name=tool_name,
        )
    return {}


def _explicit_ids(value: Any, *, singular: str, plural: str) -> list[str]:
    found: list[str] = []
    if isinstance(value, Mapping):
        for key, item in value.items():
            normalized = str(key or "").strip().lower()
            if normalized == singular:
                found.extend([str(item).strip()] if str(item).strip() else [])
            elif normalized == plural:
                source = item if isinstance(item, (list, tuple, set)) else [item]
                found.extend(str(entry).strip() for entry in source if str(entry).strip())
            else:
                found.extend(_explicit_ids(item, singular=singular, plural=plural))
    elif isinstance(value, (list, tuple)):
        for item in value:
            found.extend(_explicit_ids(item, singular=singular, plural=plural))
    return list(dict.fromkeys(found))


def _execution_error_code(result: Mapping[str, Any]) -> str:
    explicit = str(result.get("error_code") or "").strip().upper()
    if explicit:
        return explicit
    error_type = str(result.get("error_type") or "").strip().lower()
    return {
        "tool_not_allowed": "TOOL_NOT_FOUND",
        "tool_not_active": "TOOL_NOT_ACTIVE",
        "invalid_arguments": "INVALID_ARGUMENTS",
        "arguments_must_be_object": "INVALID_ARGUMENTS",
        "arguments_must_be_json_serializable": "INVALID_ARGUMENTS",
        "duplicate_failed_request": "TOOL_DUPLICATE_FAILED_REQUEST",
        "tool_failed_or_timed_out": "TOOL_EXECUTION_FAILED",
    }.get(error_type, "TOOL_EXECUTION_FAILED")


def _error(error_code: str, message: str, *, layer: str, **details: Any) -> dict[str, Any]:
    return {
        "error_code": str(error_code or "").strip().upper(),
        "message": str(message or "").strip(),
        "recoverable": True,
        "suggested_action": "deterministic_runtime_recovery",
        "details": {"validation_layer": layer, **details},
        "increments_math_failure": False,
        "affects_math_state": False,
        "replan_allowed": False,
    }


def _has_result(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, tuple, dict, set)):
        return bool(value)
    return True


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


__all__ = [
    "TOOL_TRANSACTION_STATES",
    "ToolTransactionInvariantError",
    "allowed_tools_for_state",
    "assert_tool_transaction_invariants",
    "current_attempt_id",
    "enforce_tool_transaction_invariants",
    "idempotency_key",
    "mark_transactions_consumed",
    "recover_step_submission_from_latest_artifact",
    "materialize_transaction",
    "problem_id_from_state",
    "register_tool_intents",
    "remaining_tool_calls_for_state",
    "transaction_result_for_reuse",
    "transaction_metrics",
    "transition_transaction",
    "unconsumed_transaction_context",
]

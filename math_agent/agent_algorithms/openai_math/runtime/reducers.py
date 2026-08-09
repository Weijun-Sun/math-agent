"""Explicit channel reducers for the canonical local SolveState."""

from __future__ import annotations

from copy import deepcopy
import json
from typing import Any, Mapping

from .state_schema import IMMUTABLE_IDENTITY_FIELDS, canonicalize_solve_state


class StateReducerError(ValueError):
    """A node proposed an update that violates state ownership semantics."""


APPEND_ONLY_CHANNELS = frozenset(
    {
        "artifacts",
        "facts",
        "failed_methods",
        "failed_strategies",
        "failed_strategy_ledger",
        "failure_ledger",
        "runtime_errors",
        "unknown_causes",
        "counterexamples",
        "route_history",
    }
)

MERGE_CHANNELS = frozenset(
    {
        "tool_transactions",
        "tool_transaction_index",
        "tool_evidence",
        "tool_artifacts",
        "fact_ledger",
        "working_fact_ledger",
        "conclusions",
        "verified_conclusions",
        "working_conclusions",
        "failed_conclusions",
        "unresolved_conclusions",
        "step_reasoning_rounds",
        "step_tool_call_counts",
        "graph_stall_counts",
        "step_verification_failures",
        "step_failure_reason_types",
        "claim_review_history",
    }
)

RUNTIME_ERROR_CODES = frozenset(
    {
        "TIMEOUT",
        "REQUEST_TIMEOUT",
        "RATE_LIMIT",
        "RATE_LIMITED",
        "PROTOCOL_PARSE_ERROR",
        "INVALID_ACTION",
        "INVALID_ARGUMENT",
        "INVALID_ARGUMENTS",
        "INVALID_REQUEST",
        "ACTION_NOT_ALLOWED",
        "TOOL_NOT_ALLOWED",
        "TOOL_NOT_ACTIVE",
        "TOOL_NOT_FOUND",
        "UNKNOWN_TOOL",
        "DUPLICATE_CALL",
        "TOOL_DUPLICATE_FAILED_REQUEST",
        "TOOL_EXECUTION_ERROR",
        "TOOL_EXECUTION_FAILED",
        "TOOL_RESULT_MISSING",
        "OUTPUT_SCHEMA_VIOLATION",
        "BUDGET_EXHAUSTED",
        "STALE_GRAPH_VERSION",
        "API_ERROR",
        "TRANSPORT_ERROR",
        "WORKFLOW_ERROR",
        "STALE_RESULT",
        "MATERIALIZATION_ERROR",
        "HARNESS_INVARIANT_VIOLATION",
        "RUNTIME_ERROR",
    }
)

MATH_MUTATION_CHANNELS = frozenset(
    {
        "fact_ledger",
        "working_fact_ledger",
        "tool_artifacts",
        "solution_graph",
        "root_goal_status",
        "root_goal_closure",
        "root_obligation_closed",
        "failed_strategies",
        "failed_strategy_ledger",
        "plan_state",
        "active_plan",
    }
)


def reduce_solve_state(
    current: Mapping[str, Any] | None,
    updates: Mapping[str, Any] | None,
    *,
    problem_id: str = "",
    run_id: str = "",
) -> dict[str, Any]:
    """Apply an explicit StateUpdate using per-channel semantics.

    This reducer is intentionally compatible with the existing flat state. A
    node may return a partial update, but it cannot replace append-only history
    or immutable identity fields accidentally.
    """

    result = canonicalize_solve_state(current, problem_id=problem_id, run_id=run_id)
    patch = dict(updates or {})
    _validate_runtime_isolation(patch)
    for key, raw_value in patch.items():
        if raw_value is None:
            continue
        if key in IMMUTABLE_IDENTITY_FIELDS and result.get(key) not in (None, "", raw_value):
            raise StateReducerError(f"immutable state field cannot be overwritten: {key}")
        if key == "graph_version":
            requested = _safe_int(raw_value, result.get("graph_version", 1))
            if requested < _safe_int(result.get("graph_version"), 1):
                raise StateReducerError("graph_version must be monotonic")
            result[key] = requested
        elif key in APPEND_ONLY_CHANNELS:
            result[key] = _append_unique(result.get(key), raw_value)
        elif key in MERGE_CHANNELS:
            result[key] = _merge_mapping(result.get(key), raw_value, key)
        else:
            result[key] = deepcopy(raw_value)
    return canonicalize_solve_state(result, problem_id=problem_id, run_id=run_id)


def _validate_runtime_isolation(patch: Mapping[str, Any]) -> None:
    error = patch.get("runtime_error") or patch.get("runtime_failure")
    if not isinstance(error, Mapping):
        return
    code = str(error.get("error_code") or error.get("code") or "").upper()
    if code not in RUNTIME_ERROR_CODES:
        return
    illegal = sorted(MATH_MUTATION_CHANNELS.intersection(patch))
    if illegal:
        raise StateReducerError(
            f"runtime error {code} cannot mutate math channels: {', '.join(illegal)}"
        )


def _append_unique(current: Any, value: Any) -> list[Any]:
    existing = list(current) if isinstance(current, list) else []
    incoming = value if isinstance(value, list) else [value]
    for item in incoming:
        marker = _marker(item)
        if not any(_marker(previous) == marker for previous in existing):
            existing.append(deepcopy(item))
    return existing


def _merge_mapping(current: Any, value: Any, key: str) -> dict[str, Any]:
    if not isinstance(value, Mapping):
        raise StateReducerError(f"channel {key} requires a mapping update")
    result = deepcopy(dict(current or {})) if isinstance(current, Mapping) else {}
    result.update(deepcopy(dict(value)))
    return result


def _marker(value: Any) -> str:
    try:
        return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    except (TypeError, ValueError):
        return repr(value)


def _safe_int(value: Any, default: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return int(default)


__all__ = ["StateReducerError", "reduce_solve_state"]

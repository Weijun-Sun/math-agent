"""Canonical SolveState projections kept compatible with legacy flat fields."""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Mapping


IMMUTABLE_IDENTITY_FIELDS = frozenset({"original_problem", "problem_id", "run_id"})

MATH_STATE_FIELDS = frozenset(
    {
        "problem",
        "problem_spec",
        "root_obligations",
        "root_goal_spec",
        "root_goal_status",
        "root_goal_closure",
        "plan_state",
        "active_plan",
        "steps",
        "fact_ledger",
        "working_fact_ledger",
        "tool_artifacts",
        "solution_graph",
        "failed_strategies",
        "failed_strategy_ledger",
        "best_available_candidates",
        "root_obligation_closed",
        "root_closure_fact_ids",
    }
)

RUNTIME_STATE_FIELDS = frozenset(
    {
        "current_phase",
        "current_node",
        "next_node",
        "request_count",
        "used_tool_calls",
        "used_reasoning_rounds",
        "model_request_failures",
        "step_reasoning_rounds",
        "step_tool_call_counts",
        "remaining_budget",
        "runtime_errors",
        "runtime_failures",
        "protocol_errors",
        "timeout_count",
        "rate_limit_count",
        "last_request_id",
        "execution_status",
        "retry_count",
        "cooldown",
        "graph_stall_counts",
        "graph_invariant_issues",
    }
)

CONTEXT_STATE_FIELDS = frozenset(
    {
        "context_version",
        "llm_context",
        "conversation_messages",
        "loaded_skills",
        "loaded_tools",
        "active_tools",
        "context_policy",
    }
)


def _pick(state: Mapping[str, Any], keys: set[str] | frozenset[str]) -> dict[str, Any]:
    return {
        key: deepcopy(state[key])
        for key in keys
        if key in state and state[key] not in (None, "", [], {})
    }


def identity_from_state(
    state: Mapping[str, Any],
    *,
    problem_id: str = "",
    run_id: str = "",
) -> dict[str, str]:
    metadata = state.get("metadata", {})
    metadata = metadata if isinstance(metadata, Mapping) else {}
    return {
        "problem_id": str(
            state.get("problem_id")
            or problem_id
            or metadata.get("problem_id")
            or metadata.get("idx")
            or "problem_unknown"
        ),
        "run_id": str(
            state.get("run_id")
            or run_id
            or metadata.get("run_id")
            or metadata.get("session_id")
            or state.get("session_id")
            or "run_unknown"
        ),
        "session_id": str(state.get("session_id") or metadata.get("session_id") or ""),
    }


def canonicalize_solve_state(
    state: Mapping[str, Any] | None,
    *,
    problem_id: str = "",
    run_id: str = "",
) -> dict[str, Any]:
    """Add canonical projections without duplicating legacy domain objects.

    Existing nodes still read the flat fields. The projections are generated
    from those fields at reducer boundaries, so they are views rather than a
    second mutable store.
    """

    value = deepcopy(dict(state or {}))
    identity = identity_from_state(value, problem_id=problem_id, run_id=run_id)
    value["problem_id"] = identity["problem_id"]
    value["run_id"] = identity["run_id"]
    value.setdefault("original_problem", str(value.get("problem") or ""))
    value["identity"] = identity
    value["math_state"] = _pick(value, MATH_STATE_FIELDS)
    value["runtime_state"] = _pick(value, RUNTIME_STATE_FIELDS)
    value["context_state"] = _pick(value, CONTEXT_STATE_FIELDS)
    value["graph_version"] = max(1, _safe_int(value.get("graph_version"), 1))
    return value


def _safe_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


__all__ = [
    "CONTEXT_STATE_FIELDS",
    "IMMUTABLE_IDENTITY_FIELDS",
    "MATH_STATE_FIELDS",
    "RUNTIME_STATE_FIELDS",
    "canonicalize_solve_state",
    "identity_from_state",
]

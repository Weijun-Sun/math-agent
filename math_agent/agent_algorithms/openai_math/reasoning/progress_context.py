"""Build the compact state snapshot sent on later reasoning rounds."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class ToolResultSummary:
    tool_id: str
    tool_name: str
    result: str
    status: str


@dataclass
class ReasoningContext:
    problem: str = ""
    recent_tool_results: list[ToolResultSummary] = field(default_factory=list)
    remaining_budget: dict[str, int] = field(default_factory=dict)
    verified_facts: list[str] = field(default_factory=list)
    verified_conclusions: list[dict[str, Any]] = field(default_factory=list)
    failed_conclusions: list[dict[str, Any]] = field(default_factory=list)
    hard_constraints: list[str] = field(default_factory=list)
    current_strategy: str = ""
    active_hypothesis: str = ""
    failed_strategies: list[dict[str, Any]] = field(default_factory=list)
    counterexamples: list[dict[str, Any]] = field(default_factory=list)
    proof_obligations: list[dict[str, Any]] = field(default_factory=list)
    unresolved_obligations: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def build(state: dict[str, Any]) -> ReasoningContext:
    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    if not isinstance(solve_state, dict):
        solve_state = {}

    tool_evidence = solve_state.get("tool_evidence", {}) or {}
    records = tool_evidence.values() if isinstance(tool_evidence, dict) else tool_evidence
    recent_tool_results = [
        ToolResultSummary(
            tool_id=str(item.get("tool_id") or ""),
            tool_name=str((item.get("source") or {}).get("name") or ""),
            result=_clip(item.get("result"), 1200),
            status=str(item.get("status") or "unknown"),
        )
        for item in list(records)[-3:]
        if isinstance(item, dict) and (item.get("source") or {}).get("type") == "tool"
    ]
    remaining = dict(solve_state.get("remaining_budget", {}) or {})
    return ReasoningContext(
        problem=_clip(state.get("problem"), 6000),
        recent_tool_results=recent_tool_results,
        remaining_budget={
            key: _safe_int(remaining.get(key), 0)
            for key in ("tool_calls", "reasoning_rounds", "reroutes")
            if key in remaining
        },
        verified_facts=list(solve_state.get("verified_facts", []) or []),
        verified_conclusions=list((solve_state.get("verified_conclusions", {}) or {}).values())
        if isinstance(solve_state.get("verified_conclusions", {}), dict)
        else list(solve_state.get("verified_conclusions", []) or []),
        failed_conclusions=list((solve_state.get("failed_conclusions", {}) or {}).values())
        if isinstance(solve_state.get("failed_conclusions", {}), dict)
        else list(solve_state.get("failed_conclusions", []) or []),
        hard_constraints=list(solve_state.get("hard_constraints", []) or []),
        current_strategy=str(solve_state.get("current_strategy", "") or ""),
        active_hypothesis=str(solve_state.get("active_hypothesis", "") or ""),
        failed_strategies=list(solve_state.get("failed_strategies", []) or []),
        counterexamples=list(solve_state.get("counterexamples", []) or []),
        proof_obligations=list(solve_state.get("proof_obligations", []) or []),
        unresolved_obligations=list(solve_state.get("unresolved_obligations", []) or []),
    )


def diagnostics(context: ReasoningContext) -> dict[str, Any]:
    return {
        "recent_tool_result_count": len(context.recent_tool_results),
        "verified_fact_count": len(context.verified_facts),
        "failed_strategy_count": len(context.failed_strategies),
        "proof_obligation_count": len(context.proof_obligations),
    }


def _clip(value: Any, limit: int) -> str:
    text = str(value or "").strip()
    return text if len(text) <= limit else text[:limit] + "..."


def _safe_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


__all__ = ["ToolResultSummary", "ReasoningContext", "build", "diagnostics"]

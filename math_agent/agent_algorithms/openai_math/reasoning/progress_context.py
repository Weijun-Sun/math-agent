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
    )


def diagnostics(context: ReasoningContext) -> dict[str, Any]:
    return {"recent_tool_result_count": len(context.recent_tool_results)}


def _clip(value: Any, limit: int) -> str:
    text = str(value or "").strip()
    return text if len(text) <= limit else text[:limit] + "..."


def _safe_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


__all__ = ["ToolResultSummary", "ReasoningContext", "build", "diagnostics"]

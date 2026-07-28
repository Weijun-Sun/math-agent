# OpenAI-Math 求解进度上下文：从 SolveState 构造每轮发送给模型的只读状态快照。
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class ToolEvidenceSummary:
    evidence_id: str
    tool_name: str
    result: str
    verified: bool


@dataclass
class FailureSummary:
    stage: str
    reason: str
    recoverable: bool


@dataclass
class ReasoningContext:
    problem_summary: str = ""
    current_goal: str = ""
    current_method: str = ""
    verified_facts: list[str] = field(default_factory=list)
    recent_tool_evidence: list[ToolEvidenceSummary] = field(default_factory=list)
    latest_failure: FailureSummary | None = None
    repair_hint: str = ""
    remaining_budget: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def build(state: dict[str, Any]) -> ReasoningContext:
    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    if not isinstance(solve_state, dict):
        solve_state = {}
    parsed = solve_state.get("parsed", {}) or {}
    if not isinstance(parsed, dict):
        parsed = {}
    problem_spec = solve_state.get("problem_spec", {}) or {}
    if not isinstance(problem_spec, dict):
        problem_spec = {}

    method_history = [
        item
        for item in list(solve_state.get("method_history", []) or [])
        if isinstance(item, dict) and str(item.get("method") or "").strip()
    ]
    tool_evidence = solve_state.get("tool_evidence", {}) or {}
    tool_evidence_record_items = tool_evidence.values() if isinstance(tool_evidence, dict) else tool_evidence
    recent_tool_evidence = [
        ToolEvidenceSummary(
            evidence_id=str(item.get("evidence_id") or ""),
            tool_name=str((item.get("source") or {}).get("name") or ""),
            result=_clip(item.get("result"), 1200),
            verified=bool(item.get("verified", False)),
        )
        for item in list(tool_evidence_record_items)[-3:]
        if isinstance(item, dict) and (item.get("source") or {}).get("type") == "tool"
    ]
    verified_conclusions = solve_state.get("verified_conclusions", {}) or {}
    verified_items = verified_conclusions.values() if isinstance(verified_conclusions, dict) else verified_conclusions
    verified_facts = [
        _clip(item.get("content"), 600)
        for item in list(verified_items)[-8:]
        if isinstance(item, dict) and str(item.get("content") or "").strip()
    ]
    errors = [item for item in list(solve_state.get("errors", []) or []) if isinstance(item, dict)]
    latest_failure = None
    if errors:
        item = errors[-1]
        latest_failure = FailureSummary(
            stage=str(item.get("stage") or item.get("type") or solve_state.get("current_phase") or "unknown"),
            reason=_clip(item.get("message") or item.get("reason") or item.get("error_code"), 400),
            recoverable=bool(item.get("recoverable", True)),
        )
    policy_artifact = solve_state.get("policy_artifact", {}) or {}
    if not isinstance(policy_artifact, dict):
        policy_artifact = {}
    current_method = str(policy_artifact.get("method") or "").strip()
    if current_method.lower() == "unknown":
        current_method = ""
    if not current_method and method_history:
        current_method = str(method_history[-1].get("method") or "").strip()

    return ReasoningContext(
        problem_summary=_clip(problem_spec.get("raw_problem") or state.get("raw_problem"), 6000),
        current_goal=_clip(parsed.get("target") or problem_spec.get("target"), 600),
        current_method=current_method,
        verified_facts=verified_facts,
        recent_tool_evidence=recent_tool_evidence,
        latest_failure=latest_failure,
        repair_hint=_clip(solve_state.get("repair_hint"), 500),
        remaining_budget={
            key: _safe_int(dict(solve_state.get("remaining_budget", {}) or {}).get(key), 0)
            for key in ("tool_calls", "reasoning_rounds", "reroutes")
            if key in dict(solve_state.get("remaining_budget", {}) or {})
        },
    )


def record_method(
    history: list[dict[str, Any]],
    artifact: dict[str, Any],
    *,
    round_id: int,
) -> list[dict[str, Any]]:
    method = str(artifact.get("method") or "").strip()
    if not method or method.lower() == "unknown":
        method = _infer_method(artifact)
    if not method:
        return list(history)
    entry = {
        "method": method,
        "status": str(artifact.get("status") or "partial"),
        "round_id": round_id,
        "reason": _clip(artifact.get("decision_summary"), 300),
    }
    updated = [item for item in history if isinstance(item, dict)]
    if updated and updated[-1] == entry:
        return updated
    return [*updated, entry][-6:]


def _infer_method(artifact: dict[str, Any]) -> str:
    tool_names = [
        str(item.get("tool_name") or "").strip()
        for item in list(artifact.get("tool_requests", []) or [])
        if isinstance(item, dict) and str(item.get("tool_name") or "").strip()
    ]
    if tool_names:
        return f"调用工具：{', '.join(tool_names)}"

    conclusion_types = [
        str(item.get("conclusion_type") or item.get("role") or "").strip()
        for item in list(artifact.get("conclusions", []) or [])
        if isinstance(item, dict) and str(item.get("conclusion_type") or item.get("role") or "").strip()
    ]
    if conclusion_types:
        return f"提交结论：{', '.join(dict.fromkeys(conclusion_types))}"
    return ""


def diagnostics(context: ReasoningContext) -> dict[str, Any]:
    return {
        "has_current_method": bool(context.current_method),
        "verified_fact_count": len(context.verified_facts),
        "recent_tool_evidence_count": len(context.recent_tool_evidence),
        "has_latest_failure": context.latest_failure is not None,
    }


def _clip(value: Any, limit: int) -> str:
    text = str(value or "").strip()
    return text if len(text) <= limit else text[:limit] + "..."


def _safe_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


__all__ = [
    "FailureSummary",
    "ToolEvidenceSummary",
    "ReasoningContext",
    "build",
    "diagnostics",
    "record_method",
]

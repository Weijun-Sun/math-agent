"""Build the compact state snapshot sent on later reasoning rounds."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class SolveStepSummary:
    """One compact completed step retained for later reasoning turns."""

    step: int
    subproblem: str
    tool_name: str
    result: str
    status: str
    result_status: str = ""
    usable: bool = False
    request_id: str = ""
    error_type: str = ""
    error: str = ""
    retryable: bool = False


@dataclass
class ReasoningContext:
    problem: str = ""
    target: str = ""
    route_history: list[dict[str, Any]] = field(default_factory=list)
    solve_progress: list[SolveStepSummary] = field(default_factory=list)
    current_status: dict[str, Any] = field(default_factory=dict)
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

    raw_progress = solve_state.get("solve_progress", []) or []
    solve_progress: list[SolveStepSummary] = []
    if isinstance(raw_progress, list):
        for index, item in enumerate(raw_progress, start=1):
            if not isinstance(item, dict):
                continue
            solve_progress.append(
                SolveStepSummary(
                    step=_safe_int(item.get("step"), index),
                    request_id=_clip(item.get("request_id"), 100),
                    subproblem=_clip(item.get("subproblem"), 600),
                    tool_name=_clip(item.get("tool_name"), 100),
                    result=_clip(item.get("result"), 800),
                    status=_clip(item.get("status"), 60),
                    result_status=_clip(item.get("result_status"), 60),
                    usable=bool(item.get("usable", False)),
                    error_type=_clip(item.get("error_type"), 100),
                    error=_clip(item.get("error"), 600),
                    retryable=bool(item.get("retryable", False)),
                )
            )
    remaining = dict(solve_state.get("remaining_budget", {}) or {})
    route_history = _compact_route_history(solve_state.get("route_history", []) or [])
    latest = solve_progress[-1] if solve_progress else None
    current_status = {
        "completed_step_count": len(solve_progress),
        "latest_completed_step": latest.step if latest else 0,
        "latest_subproblem": latest.subproblem if latest else "",
        "latest_result": latest.result if latest else "",
        "next_instruction": (
            "Continue from the latest completed step and solve only the next unresolved subproblem."
            if latest
            else "Start by identifying the first necessary subproblem."
        ),
    }
    return ReasoningContext(
        problem=_clip(state.get("problem") or solve_state.get("problem"), 6000),
        target=_clip((state.get("parsed", {}) or {}).get("target"), 1200),
        route_history=route_history,
        solve_progress=solve_progress,
        current_status=current_status,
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
        "solve_progress_count": len(context.solve_progress),
        "verified_fact_count": len(context.verified_facts),
        "failed_strategy_count": len(context.failed_strategies),
        "proof_obligation_count": len(context.proof_obligations),
    }


def build_message_context(
    state: dict[str, Any],
    *,
    parsed: Any,
    route: Any,
    rule_context: Any,
    active_tools: list[str],
    recent_limit: int = 4,
) -> dict[str, Any]:
    """Build the stable five-part payload for one reasoning request.

    The original problem and current skill remain explicit on every turn. The
    compact state contains durable facts, while recent interaction is limited
    to the latest tool steps so it does not become a second full transcript.
    """

    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    if not isinstance(solve_state, dict):
        solve_state = {}

    raw_problem = state.get("problem") or solve_state.get("problem") or ""
    parsed_payload = {
        "problem_type": str(getattr(parsed, "problem_type", "") or ""),
        "subfield_candidates": list(getattr(parsed, "subfield_candidates", []) or []),
        "variables": list(getattr(parsed, "variables", []) or []),
        "conditions": list(getattr(parsed, "conditions", []) or []),
        "target": str(getattr(parsed, "target", "") or ""),
        "domain": str(getattr(parsed, "domain", "") or ""),
        "answer_type": str(getattr(parsed, "answer_type", "") or ""),
    }
    route_payload = {
        "subject": str(getattr(route, "subject", "") or ""),
        "subfield": str(getattr(route, "subfield", "") or ""),
        "methods": list(getattr(route, "methods", []) or []),
        "fallback_methods": list(getattr(route, "fallback_methods", []) or []),
        "rules": list(getattr(route, "rules", []) or []),
        "task_type": str(getattr(route, "task_type", "") or ""),
        "skill_name": str(getattr(route, "skill_name", "") or ""),
        "reference_files": list(getattr(route, "reference_files", []) or []),
        "verifier_profile": str(getattr(route, "verifier_profile", "") or ""),
        "skill_confidence": float(getattr(route, "skill_confidence", 0.0) or 0.0),
        "secondary_domains": list(getattr(route, "secondary_domains", []) or []),
        "skill_review_required": bool(getattr(route, "skill_review_required", False)),
    }
    skill_payload = {
        **route_payload,
        "active_tools": list(dict.fromkeys(str(item).strip() for item in active_tools if str(item).strip())),
        "rule_context": {
            "applicable_rules": _compact_rules(getattr(rule_context, "applicable_rules", [])),
            "forbidden_steps": [str(item) for item in getattr(rule_context, "forbidden_steps", []) or []],
        },
        "reference_text": str(getattr(rule_context, "reference_text", "") or ""),
    }

    raw_progress = solve_state.get("solve_progress", []) or []
    progress_items = [item for item in raw_progress if isinstance(item, dict)] if isinstance(raw_progress, list) else []
    recent_items = progress_items[-max(0, int(recent_limit)):]
    route_history = _compact_route_history(solve_state.get("route_history", []) or [])

    compact_state = {
        "current_goal": str(
            solve_state.get("current_goal")
            or solve_state.get("policy_decision_summary")
            or ""
        ).strip(),
        "verified_facts": _compact_evidence(solve_state.get("tool_evidence", {}), verified=True),
        "usable_results": _compact_evidence(
            solve_state.get("tool_evidence", {}), verified=False, usable_only=True
        ),
        "unverified_results": _compact_evidence(
            solve_state.get("tool_evidence", {}), verified=False, exclude_usable=True
        ),
        "failed_results": _compact_evidence(solve_state.get("tool_evidence", {}), verified=False, failed_only=True),
        "completed_step_count": len(progress_items),
        "route_history": route_history,
        "unresolved_goals": list(solve_state.get("unresolved_goals", []) or []),
        "repair_hint": str(solve_state.get("repair_hint") or "").strip(),
        "hard_constraints": list(solve_state.get("hard_constraints", []) or []),
        "current_strategy": str(solve_state.get("current_strategy", "") or ""),
        "active_hypothesis": str(solve_state.get("active_hypothesis", "") or ""),
        "failed_strategies": list(solve_state.get("failed_strategies", []) or []),
        "counterexamples": list(solve_state.get("counterexamples", []) or []),
        "proof_obligations": list(solve_state.get("proof_obligations", []) or []),
        "unresolved_obligations": list(solve_state.get("unresolved_obligations", []) or []),
    }

    recent = [
        {
            "step": _safe_int(item.get("step"), index),
            "action": {
                "type": "tool_call",
                "request_id": _clip(item.get("request_id"), 100),
                "tool_name": _clip(item.get("tool_name"), 100),
                "subproblem": _clip(item.get("subproblem"), 600),
            },
            "result": {
                "status": _clip(item.get("status"), 60),
                "result_status": _clip(item.get("result_status"), 60),
                "usable": bool(item.get("usable", False)),
                "content": _clip(item.get("result"), 1000),
                **(
                    {
                        "error_type": _clip(item.get("error_type"), 100),
                        "error": _clip(item.get("error"), 600),
                        "retryable": bool(item.get("retryable", False)),
                    }
                    if str(item.get("status") or "").lower() == "failed"
                    else {}
                ),
            },
        }
        for index, item in enumerate(recent_items, start=max(1, len(progress_items) - len(recent_items) + 1))
    ]
    return {
        "Q_original": {
            "problem": str(raw_problem),
            "parsed": parsed_payload,
        },
        "S_skill": skill_payload,
        "M_compact": compact_state,
        "R_recent": recent,
    }


def _compact_evidence(
    value: Any,
    *,
    verified: bool,
    include_failed: bool = False,
    failed_only: bool = False,
    usable_only: bool = False,
    exclude_usable: bool = False,
) -> list[dict[str, Any]]:
    records = value.values() if isinstance(value, dict) else value if isinstance(value, list) else []
    compact: list[dict[str, Any]] = []
    for item in records:
        if not isinstance(item, dict):
            continue
        is_verified = bool(item.get("verified")) and str(item.get("status") or "").lower() == "success"
        is_usable = bool(item.get("usable"))
        status = str(item.get("status") or "").lower()
        if failed_only and status != "failed":
            continue
        if (verified and not is_verified) or (not verified and is_verified):
            continue
        if usable_only and not is_usable:
            continue
        if exclude_usable and is_usable:
            continue
        if status == "failed" and not include_failed and not failed_only:
            continue
        result = item.get("result")
        if isinstance(result, dict) and "result" in result:
            result = result.get("result")
        record = {
            "tool_id": str(item.get("tool_id") or ""),
            "source": (item.get("source") or {}).get("name", "") if isinstance(item.get("source"), dict) else "",
            "status": str(item.get("status") or ""),
            "result_status": str(item.get("result_status") or ""),
            "usable": is_usable,
            "subproblem": _clip(item.get("subproblem"), 1200),
            "content": _clip(result, 1200),
        }
        if status == "failed":
            error_type = str(item.get("error_type") or "").strip()
            retryable = bool(item.get("retryable", False))
            record.update(
                {
                    "error_type": error_type,
                    "error": _clip(item.get("error"), 600),
                    "retryable": retryable,
                    "recommended_action": _failure_action(error_type, retryable),
                }
            )
        compact.append(record)
    return compact


def _failure_action(error_type: str, retryable: bool) -> str:
    normalized = str(error_type or "").strip().lower()
    if normalized in {"invalid_arguments", "arguments_must_be_object", "arguments_must_be_json_serializable"}:
        return "correct_arguments_and_retry"
    if normalized in {"tool_not_active", "tool_not_allowed", "tool_not_found", "tool_is_internal"}:
        return "request_reroute"
    if normalized == "tool_failed_or_timed_out":
        return "call_solve_local_goal"
    return "retry_once_or_call_solve_local_goal" if retryable else "call_solve_local_goal"


def _compact_rules(value: Any) -> list[dict[str, Any] | str]:
    rules = value if isinstance(value, list) else []
    compact: list[dict[str, Any] | str] = []
    for rule in rules:
        if isinstance(rule, dict):
            compact.append(
                {
                    key: rule[key]
                    for key in ("name", "form", "conditions")
                    if key in rule
                }
            )
        else:
            compact.append(str(rule))
    return compact


def _clip(value: Any, limit: int) -> str:
    if value is None:
        text = ""
    elif isinstance(value, (dict, list, tuple, bool, int, float)):
        text = json.dumps(value, ensure_ascii=False, default=str)
    else:
        text = str(value).strip()
    return text if len(text) <= limit else text[:limit] + "..."


def _safe_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _compact_route_history(value: Any) -> list[dict[str, Any]]:
    """Keep route evolution readable without exposing unrelated runtime state."""

    if not isinstance(value, list):
        return []
    compact: list[dict[str, Any]] = []
    for index, item in enumerate(value, start=1):
        if not isinstance(item, dict):
            continue
        route = item.get("route", {})
        if not isinstance(route, dict):
            route = {}
        compact.append(
            {
                "step": _safe_int(item.get("step"), index),
                "event": _clip(item.get("event"), 40),
                "route": {
                    "subject": _clip(route.get("subject"), 80),
                    "subfield": _clip(route.get("subfield"), 120),
                    "methods": [str(x) for x in (route.get("methods", []) or [])][:4],
                    "fallback_methods": [str(x) for x in (route.get("fallback_methods", []) or [])][:4],
                    "rules": [str(x) for x in (route.get("rules", []) or [])][:6],
                    "tools": [str(x) for x in (route.get("tools", []) or [])][:8],
                },
                **(
                    {"reason": _clip(item.get("reason"), 240)}
                    if item.get("reason")
                    else {}
                ),
                **(
                    {"requested_tool": _clip(item.get("requested_tool"), 100)}
                    if item.get("requested_tool")
                    else {}
                ),
            }
        )
    return compact


__all__ = ["ReasoningContext", "SolveStepSummary", "build", "build_message_context", "diagnostics"]

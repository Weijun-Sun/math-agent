# OpenAI-Math 状态契约：定义图状态以及节点共享的状态读写操作。
from __future__ import annotations

import operator
from typing import Annotated, Any, Dict, Iterable, TypedDict

from math_agent.agent_algorithms.openai_math.constants import CONCLUSION_TYPES_REQUIRING_EVIDENCE
from math_agent.mathmcp import protocol as mathmcp_protocol
from math_agent.schemas import MathState, MethodRoute, ParsedProblem, ProblemPart, RouteDecision, RuleContext


class OpenAIMathGraphState(TypedDict, total=False):
    """LangGraph 外层状态；阶段数据统一存放在 ``solve_state``。"""

    raw_problem: str
    idx: Any
    session_id: str
    protocol_version: str
    solve_state: Dict[str, Any]
    trace: Annotated[list[Dict[str, Any]], operator.add]
    final_response: str
    structured_result: Dict[str, Any]


NodeResult = Dict[str, Any]


def safe_int(value: Any, default: int = 1) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item).strip() for item in value if str(item).strip()]


def parts_from_data(value: Any) -> list[ProblemPart]:
    if not isinstance(value, list):
        return []
    parts: list[ProblemPart] = []
    for index, item in enumerate(value, start=1):
        if not isinstance(item, dict):
            continue
        parts.append(
            ProblemPart(
                id=safe_int(item.get("id"), index),
                label=str(item.get("label") or ""),
                target=str(item.get("target") or "unknown"),
                answer_type=str(item.get("answer_type") or "expression"),
            )
        )
    return parts


def initial_solve_state(problem: str, metadata: Dict[str, Any], session_id: str = "") -> Dict[str, Any]:
    max_tool_calls = safe_int(metadata.get("max_tool_calls"), 0)
    max_reasoning_rounds = safe_int(metadata.get("max_reasoning_rounds"), 0)
    max_reroutes = safe_int(metadata.get("max_reroutes"), 0)
    return {
        "protocol_version": mathmcp_protocol.PROTOCOL_VERSION,
        "session_id": session_id or str(metadata.get("session_id") or ""),
        "current_phase": "initialize",
        "problem_spec": {"idx": metadata.get("idx", 0), "raw_problem": problem},
        "route": {},
        "active_capabilities": [],
        "active_tools": [],
        "loaded_tools": [],
        "loaded_skills": [],
        "tool_evidence": {},
        "conclusions": {},
        "verified_conclusions": {},
        "failed_conclusions": {},
        "unresolved_conclusions": {},
        "max_tool_calls": max_tool_calls,
        "used_tool_calls": 0,
        "max_reasoning_rounds": max_reasoning_rounds,
        "used_reasoning_rounds": 0,
        "max_reroutes": max_reroutes,
        "used_reroutes": 0,
        "verification_status": "pending",
        "_evidence_seq": 0,
        "_conclusion_seq": 0,
        "remaining_budget": {
            "tool_calls": max_tool_calls,
            "reasoning_rounds": max_reasoning_rounds,
            "reroutes": max_reroutes,
        },
        "conversation_messages": [],
        "method_history": [],
        "subproblems": [],
        "required_evidence": [],
    }


def state_scope(state: OpenAIMathGraphState) -> Dict[str, Any]:
    solve_state = state.get("solve_state", {})
    return solve_state if isinstance(solve_state, dict) else {}


def state_value(state: OpenAIMathGraphState, key: str, default: Any = None) -> Any:
    if isinstance(state, dict) and key in state:
        value = state.get(key)
        if value not in (None, "", [], {}):
            return value
    value = state_scope(state).get(key, default)
    return default if value in (None, "", [], {}) else value


def merge_solve_state(solve_state: Dict[str, Any] | None, **updates: Any) -> Dict[str, Any]:
    merged = dict(solve_state or {})
    mapping_fields = {"tool_evidence", "conclusions", "verified_conclusions", "failed_conclusions", "unresolved_conclusions"}
    for key, value in updates.items():
        if value is None:
            continue
        if key in mapping_fields:
            current = dict(merged.get(key, {}) or {})
            if isinstance(value, dict):
                current.update(value)
            merged[key] = current
        else:
            merged[key] = value
    for key in mapping_fields:
        merged.setdefault(key, {})
    merged.setdefault("remaining_budget", {})
    merged.setdefault("_evidence_seq", 0)
    merged.setdefault("_conclusion_seq", 0)
    return merged


def refresh_remaining_budget(solve_state: Dict[str, Any]) -> Dict[str, Any]:
    refreshed = dict(solve_state or {})
    remaining = dict(refreshed.get("remaining_budget", {}) or {})
    for key, max_key, used_key in (
        ("tool_calls", "max_tool_calls", "used_tool_calls"),
        ("reasoning_rounds", "max_reasoning_rounds", "used_reasoning_rounds"),
        ("reroutes", "max_reroutes", "used_reroutes"),
    ):
        if max_key in refreshed:
            remaining[key] = max(0, safe_int(refreshed.get(max_key), 0) - safe_int(refreshed.get(used_key), 0))
    refreshed["remaining_budget"] = remaining
    return refreshed


def commit_tool_evidence(
    solve_state: Dict[str, Any] | None,
    *,
    request_id: str,
    source: Dict[str, Any],
    status: str,
    result: Any,
    result_type: str = "",
    verified: bool = False,
    error: str = "",
    phase: str = "",
    count_tool_call: bool = False,
) -> tuple[Dict[str, Any], Dict[str, Any]]:
    updated = merge_solve_state(solve_state)
    sequence = safe_int(updated.get("_evidence_seq"), 0) + 1
    updated["_evidence_seq"] = sequence
    evidence_record = mathmcp_protocol.build_tool_evidence(
        evidence_id=f"evidence_{sequence:03d}",
        request_id=request_id,
        source=source,
        status=status,
        result=result,
        result_type=result_type,
        verified=verified,
        error=error or None,
    ).to_dict()
    evidence_record["phase"] = phase
    tool_evidence = dict(updated.get("tool_evidence", {}) or {})
    tool_evidence[evidence_record["evidence_id"]] = evidence_record
    updated["tool_evidence"] = tool_evidence
    if count_tool_call:
        updated["used_tool_calls"] = safe_int(updated.get("used_tool_calls"), 0) + 1
        updated = refresh_remaining_budget(updated)
    return updated, evidence_record


def normalize_conclusion_type(value: Any) -> str:
    return mathmcp_protocol.normalize_conclusion_type(value) or "logical"


def commit_conclusion(
    solve_state: Dict[str, Any] | None,
    *,
    part_id: int,
    content: str,
    role: str,
    conclusion_type: str,
    evidence_ids: Iterable[str] | None = None,
    depends_on: Iterable[str] | None = None,
    status: str = "unresolved",
    verification_kind: str = "",
    conclusion_id: str = "",
) -> tuple[Dict[str, Any], Dict[str, Any]]:
    updated = merge_solve_state(solve_state)
    if not conclusion_id:
        sequence = safe_int(updated.get("_conclusion_seq"), 0) + 1
        updated["_conclusion_seq"] = sequence
        conclusion_id = f"conclusion_{sequence:03d}"
    normalized_type = normalize_conclusion_type(conclusion_type)
    normalized_role = str(role or "").strip().lower() or (
        "computed" if normalized_type in CONCLUSION_TYPES_REQUIRING_EVIDENCE else "inferred"
    )
    conclusion = mathmcp_protocol.build_conclusion(
        conclusion_id=conclusion_id,
        part_id=part_id,
        content=content,
        role=normalized_role,
        conclusion_type=normalized_type,
        evidence_ids=evidence_ids,
        depends_on=depends_on,
        status=status,
        verification_kind=verification_kind or normalized_type,
    ).to_dict()
    state_for_validation = dict(updated)
    evidence_valid = mathmcp_protocol.validate_conclusion(conclusion, state_for_validation)
    if status == "verified" and not evidence_valid:
        conclusion["status"] = "unresolved"
    conclusions = dict(updated.get("conclusions", {}) or {})
    conclusions[conclusion_id] = conclusion
    updated["conclusions"] = conclusions
    bucket_name = {
        "verified": "verified_conclusions",
        "failed": "failed_conclusions",
    }.get(conclusion["status"], "unresolved_conclusions")
    bucket = dict(updated.get(bucket_name, {}) or {})
    bucket[conclusion_id] = conclusion
    updated[bucket_name] = bucket
    return updated, conclusion


def route_from_dict(data: Dict[str, Any]) -> RouteDecision:
    subroutes = [
        MethodRoute(method=str(item.get("method", "")), priority=float(item.get("priority", 0.0)))
        for item in data.get("subroutes", [])
        if isinstance(item, dict) and item.get("method")
    ]
    return RouteDecision(
        subject=str(data.get("subject", "general")),
        subfield=str(data.get("subfield", "general")),
        difficulty=str(data.get("difficulty", "easy")),
        rule_priority=list(data.get("rule_priority", [])),
        candidate_count=safe_int(data.get("candidate_count"), 1),
        verifier_enabled=bool(data.get("verifier_enabled", True)),
        verifier_profile=str(data.get("verifier_profile", "llm_judge")),
        answer_format=str(data.get("answer_format", "auto")),
        part_count=safe_int(data.get("part_count"), 1),
        is_multi_part=bool(data.get("is_multi_part", False)),
        part_formats=list(data.get("part_formats", [])),
        subroutes=subroutes,
        need_tools=list(data.get("need_tools", [])),
        fallback=list(data.get("fallback", [])),
        subject_candidates=list(data.get("subject_candidates", [])),
        method_candidates=list(data.get("method_candidates", [])),
        skills=list(data.get("skills", [])),
        knowledge_cards=list(data.get("knowledge_cards", [])),
        verifiers=list(data.get("verifiers", [])),
        budgets=dict(data.get("budgets", {})),
        capabilities=list(data.get("capabilities", [])),
        required_evidence=list(data.get("required_evidence", [])),
    )


def route_from_graph_state(state: OpenAIMathGraphState) -> RouteDecision:
    data = state_value(state, "route", {}) or {}
    return route_from_dict(data if isinstance(data, dict) else {})


def parsed_problem_from_graph_state(state: OpenAIMathGraphState) -> ParsedProblem:
    data = state_value(state, "parsed", {}) or {}
    if not isinstance(data, dict):
        data = {}
    parts = parts_from_data(data.get("parts"))
    if not parts:
        parts = [ProblemPart(id=1, label="", target=str(data.get("target", "unknown")), answer_type="expression")]
    return ParsedProblem(
        problem_type=string_list(data.get("problem_type")),
        variables=string_list(data.get("variables")),
        conditions=string_list(data.get("conditions")),
        target=str(data.get("target", "unknown")),
        domain=str(data.get("domain", "unknown")),
        difficulty=str(data.get("difficulty", "easy")),
        possible_methods=string_list(data.get("possible_methods")),
        parts=parts,
        part_count=safe_int(data.get("part_count"), len(parts) or 1),
        is_multi_part=bool(data.get("is_multi_part", len(parts) > 1)),
        answer_format=str(data.get("answer_format", "multi_part" if len(parts) > 1 else "single")),
    )


def rule_context_from_graph_state(state: OpenAIMathGraphState) -> RuleContext:
    data = state_value(state, "rule_context", {}) or {}
    if not isinstance(data, dict):
        data = {}
    return RuleContext(
        applicable_rules=list(data.get("applicable_rules", [])),
        forbidden_steps=list(data.get("forbidden_steps", [])),
    )


def facts_from_parsed(parsed: ParsedProblem) -> list[str]:
    facts: list[str] = []
    if parsed.problem_type:
        facts.append(f"problem_type={','.join(parsed.problem_type[:5])}")
    if parsed.variables:
        facts.append(f"variables={','.join(parsed.variables[:8])}")
    facts.extend(f"condition={condition}" for condition in parsed.conditions[:6])
    if parsed.target:
        facts.append(f"target={parsed.target}")
    if parsed.part_count > 1:
        facts.append(f"part_count={parsed.part_count}")
    return facts


def math_state_from_graph_state(state: OpenAIMathGraphState) -> MathState:
    return MathState(
        parsed=dict(state_value(state, "parsed", {}) or {}),
        routes=list(state_value(state, "routes", []) or []),
        rules=list(state_value(state, "rules", []) or []),
        active_tools=list(state_value(state, "active_tools", []) or []),
        capabilities=list(state_value(state, "capabilities", []) or []),
        loaded_tools=list(state_value(state, "loaded_tools", []) or []),
        required_evidence=list(state_value(state, "required_evidence", []) or []),
        verified_facts=list(state_value(state, "verified_facts", []) or []),
        conclusions=list(state_value(state, "conclusions", []) or []),
        verified_conclusions=list(state_value(state, "verified_conclusions", []) or []),
        failed_conclusions=list(state_value(state, "failed_conclusions", []) or []),
        latest_tool_evidence=list(state_value(state, "latest_tool_evidence", []) or []),
        attempts=list(state_value(state, "attempts", []) or []),
        candidate_pool=list(state_value(state, "candidate_pool", []) or []),
        best_observed_candidate=state_value(state, "best_observed_candidate") or None,
        verified_solution=state_value(state, "verified_solution") or None,
        verification_report=dict(state_value(state, "verification_report", {}) or {}),
        budgets=dict(state_value(state, "budgets", {}) or {}),
        solve_state=dict(state_value(state, "solve_state", {}) or {}),
        policy_action=str(state_value(state, "policy_action", "") or ""),
        policy_plan=list(state_value(state, "policy_plan", []) or []),
        policy_current_step=safe_int(state_value(state, "policy_current_step"), 0),
        policy_decision_summary=str(state_value(state, "policy_decision_summary", "") or ""),
        tool_feedback=list(state_value(state, "tool_feedback", []) or []),
        errors=list(state_value(state, "errors", []) or []),
    )


def state_summary(state: MathState | None) -> Dict[str, Any]:
    """Build compact diagnostics without exposing environment internals."""

    if state is None:
        return {}
    return {
        "parsed_problem_type": state.parsed.get("problem_type", []),
        "latest_subject": state.routes[-1].get("subject", "general") if state.routes else "general",
        "latest_subfield": state.routes[-1].get("subfield", "general") if state.routes else "general",
        "route_count": len(state.routes),
        "rule_context_count": len(state.rules),
        "attempt_count": len(state.attempts),
        "candidate_pool_count": len(state.candidate_pool),
        "error_count": len(state.errors),
        "has_verified_solution": state.verified_solution is not None,
        "best_observed_candidate_id": (
            state.best_observed_candidate.get("candidate_id") if state.best_observed_candidate else None
        ),
        "active_tools_count": len(state.active_tools),
        "verified_conclusions_count": len(state.verified_conclusions),
        "failed_conclusions_count": len(state.failed_conclusions),
        "verification_report": state.verification_report,
        "budgets": state.budgets,
        "policy_action": state.policy_action,
        "tool_feedback_count": len(state.tool_feedback),
    }


__all__ = [
    "OpenAIMathGraphState",
    "NodeResult",
    "commit_conclusion",
    "commit_tool_evidence",
    "facts_from_parsed",
    "initial_solve_state",
    "math_state_from_graph_state",
    "merge_solve_state",
    "normalize_conclusion_type",
    "parsed_problem_from_graph_state",
    "refresh_remaining_budget",
    "route_from_dict",
    "route_from_graph_state",
    "rule_context_from_graph_state",
    "safe_int",
    "state_summary",
    "state_scope",
    "state_value",
    "string_list",
]

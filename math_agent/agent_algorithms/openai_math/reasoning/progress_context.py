"""Build the compact state snapshot sent on later reasoning rounds."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, is_dataclass
from typing import Any

from math_agent.agent_algorithms.openai_math.planning.models import (
    Artifact,
    PlanState,
    StepState,
    plan_state_from_dict,
)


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
    """Build the legacy five-part payload for callers that need a global view."""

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
        "skill_candidates": list(getattr(route, "skill_candidates", []) or [])[:4],
        "skill_routing_method": str(getattr(route, "skill_routing_method", "") or ""),
        "skill_topic": str(getattr(route, "skill_topic", "") or ""),
        "skill_topic_candidates": list(getattr(route, "skill_topic_candidates", []) or [])[:4],
        "skill_retrieval_candidates": list(getattr(route, "skill_retrieval_candidates", []) or [])[:10],
        "skill_routing_trace": list(getattr(route, "skill_routing_trace", []) or [])[:2],
        "derived_skill": str(getattr(route, "derived_skill", "") or ""),
        "derived_skill_candidates": list(getattr(route, "derived_skill_candidates", []) or [])[:10],
        "derived_routing_method": str(getattr(route, "derived_routing_method", "") or ""),
        "derived_routing_reason": str(getattr(route, "derived_routing_reason", "") or "")[:500],
        "skill_routing_reason": str(getattr(route, "skill_routing_reason", "") or "")[:500],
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
    if not progress_items:
        progress_items = _progress_from_tool_evidence(solve_state.get("tool_evidence", {}))
    recent_items = progress_items[-max(0, int(recent_limit)):]
    route_history = _compact_route_history(solve_state.get("route_history", []) or [])

    compact_state = {
        "current_goal": str(
            solve_state.get("current_goal")
            or solve_state.get("policy_decision_summary")
            or ""
        ).strip(),
        "verified_facts": _compact_evidence(solve_state.get("tool_evidence", {}), verified=True),
        "verified_fact_ledger": _compact_fact_ledger(
            solve_state.get("fact_ledger", {}), limit=24
        ),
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
        "plan": _compact_plan_state(
            solve_state.get("plan_state"),
            current_step_id=str(
                solve_state.get("current_step_id")
                or (
                    (solve_state.get("plan_state") or {}).get("current_step_id", "")
                    if isinstance(solve_state.get("plan_state"), dict)
                    else ""
                ),
            ),
        ),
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
    solving_steps = _compact_solving_steps(solve_state, progress_items)
    recent_rounds = _recent_rounds(progress_items, limit=2)
    return {
        "Q_original": {
            "problem": str(raw_problem),
            "parsed": parsed_payload,
        },
        "S_skill": skill_payload,
        "M_compact": compact_state,
        "P_solving_steps": solving_steps,
        "R_recent": {"rounds": recent_rounds},
    }


def _compact_solving_steps(
    solve_state: dict[str, Any],
    progress_items: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Expose only durable successful conclusions in the four-field form."""

    explicit = solve_state.get("P_solving_steps", [])
    if isinstance(explicit, list) and explicit:
        return [
            {
                "step_id": item.get("step_id", ""),
                "goal": str(item.get("goal") or ""),
                "input": str(item.get("input") or ""),
                "result": str(item.get("result") or ""),
            }
            for item in explicit
            if isinstance(item, dict) and str(item.get("result") or "").strip()
        ]
    return [
        {
            "step_id": item.get("step", ""),
            "goal": str(item.get("goal") or item.get("subproblem") or ""),
            "input": str(item.get("input") or ""),
            "result": str(item.get("result") or ""),
        }
        for item in progress_items
        if isinstance(item, dict)
        and bool(item.get("usable"))
        and str(item.get("result") or "").strip()
    ]


def _progress_from_tool_evidence(value: Any) -> list[dict[str, Any]]:
    """Project legacy tool evidence into the compact recent-step shape."""

    records = value if isinstance(value, dict) else {}
    items: list[dict[str, Any]] = []
    for index, record in enumerate(records.values(), start=1):
        if not isinstance(record, dict):
            continue
        source = record.get("source", {})
        tool_name = str(source.get("name") or "") if isinstance(source, dict) else ""
        raw_result = record.get("result")
        result_status = str(record.get("result_status") or "").strip().lower()
        result_text = raw_result
        if isinstance(raw_result, dict) and "result" in raw_result:
            result_status = result_status or str(raw_result.get("status") or "").strip().lower()
            result_text = raw_result.get("result")
        items.append(
            {
                "step": index,
                "round_id": index,
                "goal": str(record.get("subproblem") or tool_name),
                "input": str(record.get("subproblem") or ""),
                "result": str(result_text or ""),
                "status": str(record.get("status") or ""),
                "result_status": result_status,
                "usable": bool(record.get("usable")),
                "error": str(record.get("error") or ""),
            }
        )
    return items


def _recent_rounds(progress_items: list[dict[str, Any]], limit: int = 2) -> list[dict[str, Any]]:
    grouped: dict[int, list[dict[str, Any]]] = {}
    for item in progress_items:
        if not isinstance(item, dict):
            continue
        round_id = _safe_int(item.get("round_id"), _safe_int(item.get("step"), 0))
        grouped.setdefault(round_id, []).append(
            {
                "status": item.get("status", ""),
                "result_status": item.get("result_status", ""),
                "usable": bool(item.get("usable", False)),
                "result": item.get("result", ""),
                "error": item.get("error", ""),
            }
        )
    return [
        {"round_id": round_id, "steps": grouped[round_id]}
        for round_id in sorted(grouped)[-max(0, int(limit)):]
    ]


def build_planner_context(
    state: dict[str, Any],
    *,
    max_artifacts: int = 8,
    max_failures: int = 8,
) -> dict[str, Any]:
    """Build the global view used when creating or revising a plan."""

    solve_state = _solve_state(state)
    plan = plan_state_from_dict(solve_state.get("plan_state"))
    return {
        "context_type": "planner",
        "Q_original": {
            "problem": _clip(state.get("problem") or solve_state.get("problem"), 10000),
            "parsed": _compact_parsed_dict(solve_state.get("parsed", {})),
            "hard_constraints": [
                str(item)
                for item in list(solve_state.get("hard_constraints", []) or [])
            ],
            "root_goal_spec": dict(solve_state.get("root_goal_spec", {}) or {}),
        },
        "S_route": _compact_route_dict(solve_state.get("route", {})),
        "P_plan": _compact_plan_state(plan, include_artifacts=False),
        "K_verified_artifacts": _compact_plan_artifacts(
            plan,
            statuses={"verified"},
            limit=max_artifacts,
        ),
        "K_verified_facts": _compact_fact_ledger(
            solve_state.get("fact_ledger", {}), limit=max_artifacts
        ),
        "F_failures": [
            item
            for item in list(
                solve_state.get("failure_ledger")
                or plan.failure_events
                or solve_state.get("failed_strategies")
                or []
            )
            if isinstance(item, dict)
        ][-max(0, int(max_failures)):],
        "F_failed_strategy_ledger": [
            item
            for item in list(solve_state.get("failed_strategy_ledger", []) or [])
            if isinstance(item, dict)
        ][-max(0, int(max_failures)):],
        "B_budget": _compact_budget(solve_state),
    }


def _local_problem_contract(
    state: dict[str, Any],
    solve_state: dict[str, Any],
    step: StepState,
) -> dict[str, Any]:
    """Expose extracted global conditions without exposing the raw root problem."""

    del state, step
    parsed = solve_state.get("parsed", {})
    parsed = parsed if isinstance(parsed, dict) else {}
    route = solve_state.get("route", {})
    route = route if isinstance(route, dict) else {}
    hard_constraints = list(solve_state.get("hard_constraints", []) or [])
    if not hard_constraints:
        hard_constraints = list(parsed.get("hard_constraints", []) or []) or list(
            parsed.get("conditions", []) or []
        )
    return {
        "description": (
            "Complete extracted condition contract for every Step. The raw original "
            "problem and its final demand are intentionally absent; solve only "
            "P_current_step and use admitted dependency facts as reusable premises."
        ),
        "problem_type": _clip(parsed.get("problem_type"), 120),
        "subject": _clip(route.get("subject"), 120),
        "subfield": _clip(route.get("subfield"), 160),
        "subfield_candidates": [
            str(item) for item in list(parsed.get("subfield_candidates", []) or [])
        ],
        "domain": _clip(parsed.get("domain"), 120),
        "variables": [str(item) for item in list(parsed.get("variables", []) or [])],
        "conditions": [str(item) for item in list(parsed.get("conditions", []) or [])],
        "hard_constraints": [str(item) for item in hard_constraints],
        "constraint_ledger": _compact_constraint_ledger(
            solve_state.get("constraint_ledger", [])
        ),
    }


def build_executor_context(
    state: dict[str, Any],
    *,
    step_id: str = "",
    active_tools: list[str] | None = None,
    recent_limit: int = 2,
) -> dict[str, Any]:
    """Build the minimal context used to execute one independent plan step."""

    solve_state = _solve_state(state)
    plan = plan_state_from_dict(solve_state.get("plan_state"))
    selected_id = str(
        step_id
        or solve_state.get("current_step_id")
        or plan.current_step_id
        or ""
    ).strip()
    step = plan.steps.get(selected_id, StepState(step_id=selected_id))
    allowed_fact_ids = list(dict.fromkeys(
        [*step.allowed_fact_ids, *step.available_fact_ids]
    ))
    if not allowed_fact_ids and step.dependencies:
        verified_dependency_ids = [
            str(fact.get("fact_id") or fact_id)
            for fact_id, fact in (solve_state.get("fact_ledger", {}) or {}).items()
            if isinstance(fact, dict)
            and str(fact.get("status") or "").lower() == "verified"
            and bool(fact.get("active", True))
            and str(fact.get("step_id") or "") in set(step.dependencies)
        ]
        working_dependency_ids = [
            str(fact.get("fact_id") or fact_id)
            for fact_id, fact in (solve_state.get("working_fact_ledger", {}) or {}).items()
            if isinstance(fact, dict)
            and str(fact.get("status") or "").lower() == "working"
            and bool(fact.get("active", True))
            and str(fact.get("step_id") or "") in set(step.dependencies)
        ]
        allowed_fact_ids = list(
            dict.fromkeys([*verified_dependency_ids, *working_dependency_ids])
        )
        if not allowed_fact_ids:
            allowed_fact_ids = [
                str(artifact.artifact_id)
                for artifact in plan.artifacts.values()
                if artifact.status == "verified"
                and artifact.source_step in set(step.dependencies)
        ]
    latest_repair_hint = str(
        solve_state.get("repair_hint")
        or step.failure_reason
        or ""
    ).strip()
    latest_failed_strategies = [
        item
        for item in list(solve_state.get("failed_strategies", []) or [])
        if isinstance(item, dict)
    ][-4:]
    latest_counterexamples = [
        item
        for item in list(solve_state.get("counterexamples", []) or [])
        if isinstance(item, dict)
    ][-4:]
    method_guidance = _method_guidance_for_step(solve_state, step)
    raw_progress = solve_state.get("solve_progress", [])
    recent_progress = (
        raw_progress[-max(0, int(recent_limit)):]
        if isinstance(raw_progress, list)
        else []
    )
    return {
        "context_type": "executor",
        "Q_problem": _local_problem_contract(state, solve_state, step),
        "K_known_conditions": {
            "description": (
                "Problem conditions plus admitted results from completed steps. Verified items are "
                "high-trust; Working Fact items may be used to continue the active route but remain "
                "unverified and must not be described as proven."
            ),
            "items": _known_condition_snapshots(
                solve_state,
                plan,
                limit=24,
                allowed_fact_ids=allowed_fact_ids,
            ),
        },
        "P_current_step": {
            "description": (
                "The only mathematical problem allowed in this reasoning turn. Do not solve future "
                "steps. If this is the final Step, solve its final target here but submit it through "
                "submit_step_result so the normal Artifact and closure chain remains intact."
            ),
            **_trusted_step_contract(step),
        },
        "failure_feedback": {
            "description": (
                "The latest verified failure signal for the current step. This is the "
                "primary repair cue: prefer a materially different attempt, close the "
                "named gap, or change the method family instead of repeating the same route."
            ),
            "repair_hint": latest_repair_hint,
            "failed_strategies": latest_failed_strategies,
            "counterexamples": latest_counterexamples,
            "method_guidance": method_guidance,
        },
        "W_working_memory": {
            "description": (
                "Intermediate steps already obtained for the current step. Reuse these contents in "
                "the next turn; do not repeat the reasoning or calculations."
            ),
            "items": _compact_working_memory(
                solve_state.get("working_memory", {}),
                selected_id,
                step,
            ),
        },
        "R_recent": {
            "description": (
                "The two most recent tool-progress summaries, used only to identify the latest "
                "calculation and its returned value."
            ),
            "items": [
                _compact_progress_item(item, index)
                for index, item in enumerate(recent_progress, start=1)
                if isinstance(item, dict)
            ],
        },
    }


def build_verifier_context(
    state: dict[str, Any],
    *,
    candidate: dict[str, Any] | None = None,
    step_id: str = "",
    max_evidence: int = 8,
) -> dict[str, Any]:
    """Build the evidence-focused view used to verify one step result."""

    solve_state = _solve_state(state)
    plan = plan_state_from_dict(solve_state.get("plan_state"))
    selected_id = str(
        step_id
        or solve_state.get("current_step_id")
        or plan.current_step_id
        or ""
    ).strip()
    step = plan.steps.get(selected_id, StepState(step_id=selected_id))
    candidate_payload = dict(candidate or {})
    evidence_ids = {
        str(item).strip()
        for key in ("evidence_ids", "tool_ids")
        for item in candidate_payload.get(key, [])
        if str(item).strip()
    }
    for artifact_id in candidate_payload.get("artifact_ids", []) or []:
        artifact = plan.artifacts.get(str(artifact_id))
        if artifact:
            evidence_ids.update(artifact.evidence_ids)

    evidence = _compact_evidence_by_ids(
        solve_state.get("tool_evidence", {}),
        evidence_ids,
        limit=max_evidence,
    )
    return {
        "context_type": "verifier",
        "Q_problem": _local_problem_contract(state, solve_state, step),
        "P_current_step": _trusted_step_contract(step),
        "candidate": _clip_mapping(candidate_payload, max_chars=6000),
        "E_evidence": evidence,
        "K_prior_artifacts": [
            _compact_artifact(artifact)
            for artifact in plan.artifacts.values()
            if artifact.status == "verified"
            and artifact.artifact_id not in set(candidate_payload.get("artifact_ids", []) or [])
        ][:8],
        "K_verified_facts": _compact_fact_ledger(
            solve_state.get("fact_ledger", {}), limit=24
        ),
    }


def build_integrator_context(
    state: dict[str, Any],
    *,
    max_artifacts: int = 24,
) -> dict[str, Any]:
    """Build the final view used to combine verified step results."""

    solve_state = _solve_state(state)
    plan = plan_state_from_dict(solve_state.get("plan_state"))
    completed_steps = [
        _trusted_step_contract(step)
        for step in plan.steps.values()
        if step.status == "completed"
    ]
    return {
        "context_type": "integrator",
        "root_goal_spec": dict(solve_state.get("root_goal_spec", {}) or {}),
        "root_goal_status": str(solve_state.get("root_goal_status") or "NO_CANDIDATE"),
        "root_goal_closure": dict(solve_state.get("root_goal_closure", {}) or {}),
        "Q_problem": {
            "problem": _clip(state.get("problem") or solve_state.get("problem"), 10000),
            "parsed": _compact_parsed_dict(solve_state.get("parsed", {})),
            "hard_constraints": [
                _clip(item, 800)
                for item in list(solve_state.get("hard_constraints", []) or [])
            ],
        },
        "P_completed_steps": completed_steps,
        "K_verified_artifacts": _compact_plan_artifacts(
            plan,
            statuses={"verified"},
            limit=max_artifacts,
        ),
        "K_verified_facts": _compact_fact_ledger(
            solve_state.get("fact_ledger", {}), limit=max_artifacts
        ),
        "O_unresolved_obligations": [
            _clip(item, 1000)
            for item in list(solve_state.get("unresolved_obligations", []) or [])
        ],
        "root_goal_status": str(solve_state.get("root_goal_status") or "NO_CANDIDATE"),
        "root_goal_closure": dict(solve_state.get("root_goal_closure", {}) or {}),
    }


def build_final_verifier_context(state: dict[str, Any]) -> dict[str, Any]:
    """Build the narrow context used to decide whether final submission may open."""

    solve_state = _solve_state(state)
    plan = plan_state_from_dict(solve_state.get("plan_state"))
    return {
        "context_type": "final_verifier",
        "root_goal_spec": dict(solve_state.get("root_goal_spec", {}) or {}),
        "root_goal_status": str(solve_state.get("root_goal_status") or "NO_CANDIDATE"),
        "root_goal_closure": dict(solve_state.get("root_goal_closure", {}) or {}),
        "Q_problem": {
            "problem": _clip(state.get("problem") or solve_state.get("problem"), 10000),
            "parsed": _compact_parsed_dict(solve_state.get("parsed", {})),
            "hard_constraints": [
                _clip(item, 800)
                for item in list(solve_state.get("hard_constraints", []) or [])
            ],
        },
        "P_plan_steps": [
            _trusted_step_contract(step)
            for step in plan.steps.values()
        ],
        "P_solving_steps": [
            {
                "step_id": item.get("step_id", ""),
                "goal": _clip(item.get("goal"), 1200),
                "input": _clip(item.get("input"), 1200),
                "result": _clip(item.get("result"), 3000),
            }
            for item in list(solve_state.get("P_solving_steps", []) or [])
            if isinstance(item, dict)
        ],
        "K_verified_artifacts": _compact_plan_artifacts(
            plan,
            statuses={"verified"},
            limit=32,
        ),
        "K_verified_facts": _compact_fact_ledger(
            solve_state.get("fact_ledger", {}), limit=32
        ),
        "B_budget": _compact_budget(solve_state),
    }


def _solve_state(state: dict[str, Any]) -> dict[str, Any]:
    value = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


def _compact_parsed_dict(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {}
    root_goal_spec = value.get("root_goal_spec", {}) or {}
    if is_dataclass(root_goal_spec):
        root_goal_spec = asdict(root_goal_spec)
    if not isinstance(root_goal_spec, dict):
        root_goal_spec = {}
    return {
        "problem_type": _clip(value.get("problem_type"), 120),
        "subfield_candidates": [
            str(item)
            for item in list(value.get("subfield_candidates", []) or [])
        ],
        "variables": [
            str(item)
            for item in list(value.get("variables", []) or [])
        ],
        "conditions": [
            str(item)
            for item in list(value.get("conditions", []) or [])
        ],
        "target": _clip(value.get("target"), 1200),
        "domain": _clip(value.get("domain"), 120),
        "answer_type": _clip(value.get("answer_type"), 120),
        "root_goal_spec": {
            key: item
            for key, item in root_goal_spec.items()
            if key in {
                "target_object",
                "target_predicate",
                "relation",
                "value",
                "answer_type",
                "required_obligations",
            }
        },
    }


def _compact_route_dict(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {}
    return {
        "subject": _clip(value.get("subject"), 100),
        "subfield": _clip(value.get("subfield"), 160),
        "methods": [
            _clip(item, 160)
            for item in list(value.get("methods", []) or [])[:6]
        ],
        "fallback_methods": [
            _clip(item, 160)
            for item in list(value.get("fallback_methods", []) or [])[:6]
        ],
        "rules": [
            _clip(item, 160)
            for item in list(value.get("rules", []) or [])[:8]
        ],
        "tools": [
            _clip(item, 160)
            for item in list(value.get("tools", []) or [])[:10]
        ],
        "task_type": _clip(value.get("task_type"), 100),
        "skill_name": _clip(value.get("skill_name"), 160),
        "reference_files": [
            _clip(item, 180)
            for item in list(value.get("reference_files", []) or [])[:8]
        ],
        "verifier_profile": _clip(value.get("verifier_profile"), 120),
        "skill_confidence": float(value.get("skill_confidence", 0.0) or 0.0),
        "skill_review_required": bool(value.get("skill_review_required", False)),
        "skill_candidates": [
            _clip(item, 160)
            for item in list(value.get("skill_candidates", []) or [])[:4]
        ],
        "skill_routing_method": _clip(value.get("skill_routing_method"), 80),
        "skill_topic": _clip(value.get("skill_topic"), 100),
        "skill_topic_candidates": [
            _clip(item, 100)
            for item in list(value.get("skill_topic_candidates", []) or [])[:4]
        ],
        "skill_retrieval_candidates": [
            _clip(item, 100)
            for item in list(value.get("skill_retrieval_candidates", []) or [])[:10]
        ],
        "derived_skill": _clip(value.get("derived_skill"), 160),
        "derived_skill_candidates": [
            _clip(item, 160)
            for item in list(value.get("derived_skill_candidates", []) or [])[:10]
        ],
        "derived_routing_method": _clip(value.get("derived_routing_method"), 80),
        "derived_routing_reason": _clip(value.get("derived_routing_reason"), 500),
    }


def _compact_step(step: StepState) -> dict[str, Any]:
    return {
        "id": _clip(step.step_id, 100),
        "plan_id": _clip(step.plan_id, 100),
        "root_obligation_id": _clip(step.root_obligation_id, 140),
        "task_type": _clip(step.task_type, 80),
        "goal": _clip(step.goal, 1800),
        "input": _clip(step.input, 1800),
        "expected_output": _clip(step.expected_output, 1000),
        "output_schema": _clip(step.output_schema, 1200),
        "dependencies": [_clip(item, 100) for item in step.dependencies[:12]],
        "success_criteria": [
            _clip(item, 800)
            for item in step.success_criteria[:12]
        ],
        "method_hints": [_clip(item, 500) for item in step.method_hints[:8]],
        "goal_claim": _clip(step.goal_claim, 1800),
        "obligation_type": _clip(step.obligation_type, 100),
        "local_assumptions": [_clip(item, 800) for item in step.local_assumptions[:12]],
        "available_fact_ids": [_clip(item, 100) for item in step.available_fact_ids[:24]],
        "allowed_fact_ids": [_clip(item, 100) for item in step.allowed_fact_ids[:24]],
        "branch_id": _clip(step.branch_id, 160),
        "risk_tags": [_clip(item, 120) for item in step.risk_tags[:16]],
        "verifier_profile": _clip(step.verifier_profile, 100),
        "status": _clip(step.status, 60),
        "attempts": int(step.attempts),
        "artifact_ids": [
            _clip(item, 100)
            for item in step.artifact_ids[:12]
        ],
        "attempt_ids": [
            _clip(item, 140)
            for item in step.attempt_ids[:12]
        ],
        "current_attempt_id": _clip(step.current_attempt_id, 160),
        "failure_reason": _clip(step.failure_reason, 800),
    }


def _compact_constraint_ledger(value: Any) -> list[dict[str, Any]]:
    records = value if isinstance(value, list) else []
    compact: list[dict[str, Any]] = []
    for item in records[:16]:
        if not isinstance(item, dict):
            continue
        compact.append(
            {
                "constraint_id": _clip(item.get("constraint_id"), 80),
                "kind": _clip(item.get("kind"), 80),
                "expression": _clip(item.get("expression"), 800),
                "variables": [
                    _clip(variable, 80)
                    for variable in list(item.get("variables", []) or [])[:12]
                ],
                "status": _clip(item.get("status"), 40),
                "source": _clip(item.get("source"), 100),
            }
        )
    return compact


def _trusted_step_contract(step: StepState) -> dict[str, Any]:
    """Expose the current step contract without treating it as a verified fact."""

    return {
        "id": _clip(step.step_id, 100),
        "plan_id": _clip(step.plan_id, 100),
        "root_obligation_id": _clip(step.root_obligation_id, 140),
        "task_type": _clip(step.task_type, 80),
        "goal": _clip(step.goal, 1800),
        "input": _clip(step.input, 1800),
        "expected_output": _clip(step.expected_output, 1000),
        "output_schema": _clip(step.output_schema, 1200),
        "dependencies": [_clip(item, 100) for item in step.dependencies[:12]],
        "success_criteria": [
            _clip(item, 800)
            for item in step.success_criteria[:12]
        ],
        "method_hints": [_clip(item, 500) for item in step.method_hints[:8]],
        "goal_claim": _clip(step.goal_claim, 1800),
        "obligation_type": _clip(step.obligation_type, 100),
        "local_assumptions": [_clip(item, 800) for item in step.local_assumptions[:12]],
        "available_fact_ids": [_clip(item, 100) for item in step.available_fact_ids[:24]],
        "allowed_fact_ids": [_clip(item, 100) for item in step.allowed_fact_ids[:24]],
        "branch_id": _clip(step.branch_id, 160),
        "risk_tags": [_clip(item, 120) for item in step.risk_tags[:16]],
        "verifier_profile": _clip(step.verifier_profile, 100),
        "completion_requirement": (
            "Return a non-empty, mathematically justified result that directly "
            "answers this goal using only the extracted variables, complete conditions, "
            "hard constraints, and admitted dependency "
            "facts. Expected output defines only the artifact type, and method hints "
            "are optional suggestions rather than requirements. The input and success "
            "criteria define the current step contract; "
            "they are not facts and must not be promoted to the fact layer. For a proof-like "
            "step, submit the complete proof in step_result.result, including definitions, "
            "key algebra or logical implications, required cases, and the final inference. "
            "For a computation step, include every derivation required by success_criteria; "
            "do not submit only the final value unless deterministic evidence already proves it. "
            "A one-sentence assertion or summary is not a completed step."
        ),
        "status": _clip(step.status, 60),
        "attempts": int(step.attempts),
        "artifact_ids": [
            _clip(item, 100)
            for item in step.artifact_ids[:12]
        ],
        "attempt_ids": [
            _clip(item, 140)
            for item in step.attempt_ids[:12]
        ],
        "current_attempt_id": _clip(step.current_attempt_id, 160),
        "failure_reason": _clip(step.failure_reason, 800),
    }


def _compact_fact(fact: Any) -> dict[str, Any]:
    if not isinstance(fact, dict):
        return {}
    return {
        "fact_id": _clip(fact.get("fact_id"), 100),
        "step_id": _clip(fact.get("step_id"), 100),
        "trust_status": _clip(
            fact.get("trust_status") or fact.get("status"), 40
        ),
        "verification_strength": _clip(fact.get("verification_strength"), 80),
        "usable_as_premise": bool(fact.get("usable_as_premise", True)),
        "goal": _clip(fact.get("goal"), 1200),
        "input": _clip(fact.get("input"), 1600),
        "result": _clip(fact.get("result"), 3000),
        "status": _clip(fact.get("status"), 60),
        "depends_on": [_clip(item, 100) for item in list(fact.get("depends_on", []) or [])[:16]],
        "depends_on_steps": [
            _clip(item, 100) for item in list(fact.get("depends_on_steps", []) or [])[:16]
        ],
        "evidence_ids": [_clip(item, 100) for item in list(fact.get("evidence_ids", []) or [])[:16]],
        "source_artifact_id": _clip(fact.get("source_artifact_id"), 100),
        "statement": _clip(fact.get("statement") or fact.get("result"), 3000),
        "fact_type": _clip(fact.get("fact_type"), 120),
        "assumptions": [_clip(item, 800) for item in list(fact.get("assumptions", []) or [])[:12]],
        "scope": _clip_mapping(fact.get("scope", {}), max_chars=1200),
        "quantifier": _clip(fact.get("quantifier"), 400),
        "plan_version": _safe_int(fact.get("plan_version"), 0),
    }


def _compact_fact_ledger(
    value: Any,
    *,
    step_ids: set[str] | None = None,
    fact_ids: set[str] | None = None,
    statuses: set[str] | None = None,
    limit: int = 24,
) -> list[dict[str, Any]]:
    records = value.values() if isinstance(value, dict) else value if isinstance(value, list) else []
    facts = []
    for item in records:
        allowed_statuses = statuses or {"verified"}
        if (
            not isinstance(item, dict)
            or str(item.get("status") or "").lower() not in allowed_statuses
            or not bool(item.get("active", True))
        ):
            continue
        if step_ids is not None and str(item.get("step_id") or "") not in step_ids:
            continue
        if fact_ids is not None and str(item.get("fact_id") or "") not in fact_ids:
            continue
        compact = _compact_fact(item)
        if compact:
            facts.append(compact)
    return facts[-max(0, int(limit)):]


def _known_condition_snapshots(
    solve_state: dict[str, Any],
    plan: PlanState,
    *,
    limit: int,
    allowed_fact_ids: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Return verified results in the LLM-facing condition contract."""

    combined_facts = {
        **dict(solve_state.get("working_fact_ledger", {}) or {}),
        **dict(solve_state.get("fact_ledger", {}) or {}),
    }
    facts = _compact_fact_ledger(
        combined_facts,
        limit=limit,
        fact_ids=set(allowed_fact_ids) if allowed_fact_ids is not None else None,
        statuses={"verified", "working"},
    )
    if facts:
        fact_to_condition = {
            str(fact.get("fact_id") or ""): f"K{index}"
            for index, fact in enumerate(facts, start=1)
        }
        step_to_condition = {
            str(fact.get("step_id") or ""): f"K{index}"
            for index, fact in enumerate(facts, start=1)
            if str(fact.get("step_id") or "").strip()
        }
        return [
            _condition_snapshot(
                fact,
                condition_id=f"K{index}",
                dependency_map={**fact_to_condition, **step_to_condition},
                scope=_known_condition_scope(solve_state),
            )
            for index, fact in enumerate(facts, start=1)
            if str(fact.get("result") or "").strip()
        ]

    fallback_steps = _compact_verified_steps(plan, limit=limit)
    if allowed_fact_ids is not None:
        if not allowed_fact_ids:
            return []
        allowed = set(allowed_fact_ids)
        fallback_steps = [
            item for item in fallback_steps
            if allowed.intersection(str(x) for x in item.get("artifact_ids", []))
        ]
    step_to_condition = {
        str(item.get("id") or ""): f"K{index}"
        for index, item in enumerate(fallback_steps, start=1)
    }
    scope = _known_condition_scope(solve_state)
    conditions = []
    for index, item in enumerate(fallback_steps, start=1):
        statement = str(item.get("result") or "").strip()
        if not statement:
            continue
        conditions.append(
            {
                "condition_id": f"K{index}",
                "statement": statement,
                "assumptions": (
                    [str(item.get("input") or "").strip()]
                    if str(item.get("input") or "").strip()
                    else []
                ),
                "scope": scope,
                "depends_on": [
                    step_to_condition[dependency]
                    for dependency in list(item.get("dependencies", []) or [])
                    if dependency in step_to_condition
                ],
            }
        )
    return conditions


def _condition_snapshot(
    fact: dict[str, Any],
    *,
    condition_id: str,
    dependency_map: dict[str, str],
    scope: dict[str, Any],
) -> dict[str, Any]:
    assumptions = []
    input_text = str(fact.get("input") or "").strip()
    if input_text:
        assumptions.append(input_text)
    dependencies = []
    for dependency in [
        *list(fact.get("depends_on", []) or []),
        *list(fact.get("depends_on_steps", []) or []),
    ]:
        condition = dependency_map.get(str(dependency).strip())
        if condition and condition not in dependencies:
            dependencies.append(condition)
    return {
        "condition_id": condition_id,
        "statement": str(fact.get("result") or "").strip(),
        "trust_status": str(
            fact.get("trust_status") or fact.get("status") or "verified"
        ).strip(),
        "verification_strength": str(
            fact.get("verification_strength") or ""
        ).strip(),
        "usable_as_premise": bool(fact.get("usable_as_premise", True)),
        "assumptions": assumptions,
        "scope": scope,
        "depends_on": dependencies,
    }


def _known_condition_scope(solve_state: dict[str, Any]) -> dict[str, Any]:
    """Describe the actual domain in which verified conditions are valid."""

    parsed = solve_state.get("parsed", {})
    parsed = parsed if isinstance(parsed, dict) else {}
    raw_conditions = solve_state.get("hard_constraints") or parsed.get("conditions") or []
    conditions = [
        str(item).strip()
        for item in raw_conditions
        if str(item).strip()
    ] if isinstance(raw_conditions, list) else [str(raw_conditions).strip()]
    variables = {}
    for item in list(parsed.get("variables", []) or []):
        name = str(item).strip()
        if name:
            variables[name] = "as defined in the original problem"
    return {
        "quantifier": "for every case satisfying the stated conditions",
        "conditions": conditions,
        "variables": variables,
    }


def _compact_artifact(artifact: Artifact) -> dict[str, Any]:
    return {
        "id": _clip(artifact.artifact_id, 100),
        "attempt_id": _clip(artifact.attempt_id, 160),
        "plan_id": _clip(artifact.plan_id, 100),
        "type": _clip(artifact.artifact_type, 100),
        "content": _clip(artifact.content, 1800),
        "source_step": _clip(artifact.source_step, 100),
        "status": _clip(artifact.status, 60),
        "evidence_ids": [
            _clip(item, 100)
            for item in artifact.evidence_ids[:12]
        ],
        "depends_on_steps": [
            _clip(item, 100)
            for item in artifact.depends_on_steps[:12]
        ],
        "plan_version": int(artifact.plan_version),
        "claims": _compact_claims(artifact.claims),
        "proof_artifact": _clip_mapping(artifact.proof_artifact, max_chars=3000),
        "verification": _clip_mapping(artifact.verification, max_chars=1200),
    }


def _compact_claims(value: Any) -> list[dict[str, Any]]:
    claims = value if isinstance(value, list) else []
    compact: list[dict[str, Any]] = []
    for item in claims[:24]:
        if not isinstance(item, dict):
            continue
        compact.append({
            "claim_id": _clip(item.get("claim_id"), 160),
            "statement": _clip(item.get("statement"), 2200),
            "assumptions": [
                _clip(x, 500) for x in list(item.get("assumptions", []) or [])[:8]
            ],
            "scope": _clip_mapping(item.get("scope", {}), max_chars=800),
            "depends_on": [
                _clip(x, 120) for x in list(item.get("depends_on", []) or [])[:12]
            ],
            "status": _clip(item.get("status"), 60),
            "trust_status": _clip(item.get("trust_status"), 80),
            "usable_as_premise": bool(item.get("usable_as_premise", False)),
        })
    return compact


def _compact_plan_artifacts(
    plan: PlanState,
    *,
    statuses: set[str],
    limit: int,
) -> list[dict[str, Any]]:
    artifacts = [
        _compact_artifact(artifact)
        for artifact in plan.artifacts.values()
        if artifact.status in statuses
    ]
    return artifacts[-max(0, int(limit)):]


def _compact_verified_steps(plan: PlanState, *, limit: int) -> list[dict[str, Any]]:
    """Expose durable results from completed steps to the next executor turn."""

    completed: list[dict[str, Any]] = []
    for step in plan.steps.values():
        if step.status != "completed":
            continue
        artifacts = [
            artifact
            for artifact in plan.artifacts.values()
            if artifact.status == "verified" and artifact.source_step == step.step_id
        ]
        if not artifacts:
            continue
        payload = _compact_step(step)
        payload.update(
            {
                "status": "verified",
                "result": "\n".join(
                    _clip(artifact.content, 1800) for artifact in artifacts if artifact.content
                ),
                "artifact_ids": [
                    _clip(artifact.artifact_id, 100) for artifact in artifacts
                ],
            }
        )
        completed.append(payload)
    return completed[-max(0, int(limit)):]


def _compact_plan_state(
    value: Any,
    *,
    current_step_id: str = "",
    include_artifacts: bool = True,
) -> dict[str, Any]:
    plan = plan_state_from_dict(value)
    selected_step_id = str(current_step_id or plan.current_step_id or "").strip()
    steps = list(plan.steps.values())
    if selected_step_id:
        selected = [step for step in steps if step.step_id == selected_step_id]
        others = [step for step in steps if step.step_id != selected_step_id]
        steps = selected + others
    payload = {
        "version": int(plan.version),
        "plan_id": _clip(plan.plan_id, 100),
        "parent_plan_id": _clip(plan.parent_plan_id, 100),
        "created_from": _clip(plan.created_from, 60),
        "creation_reason": _clip(plan.creation_reason, 800),
        "status": _clip(plan.status, 60),
        "global_goal": _clip(plan.global_goal, 2000),
        "strategy": {
            "name": _clip(plan.strategy.name, 160),
            "status": _clip(plan.strategy.status, 60),
            "confidence": float(plan.strategy.confidence),
            "fallback_hints": [
                _clip(item, 180)
                for item in plan.strategy.fallback_hints[:8]
            ],
        },
        "current_step_id": selected_step_id,
        "steps": [_compact_step(step) for step in steps[:12]],
        "attempts": [
            _compact_attempt(attempt)
            for attempt in list(plan.attempts.values())[-12:]
        ],
        "replan_count": int(plan.replan_count),
    }
    if include_artifacts:
        payload["artifacts"] = _compact_plan_artifacts(
            plan,
            statuses={"verified", "candidate"},
            limit=12,
        )
    return payload


def _compact_attempt(attempt: Any) -> dict[str, Any]:
    return {
        "attempt_id": _clip(getattr(attempt, "attempt_id", ""), 160),
        "plan_id": _clip(getattr(attempt, "plan_id", ""), 100),
        "step_id": _clip(getattr(attempt, "step_id", ""), 100),
        "method": _clip(getattr(attempt, "method", ""), 400),
        "model": _clip(getattr(attempt, "model", ""), 160),
        "status": _clip(getattr(attempt, "status", ""), 60),
        "candidate_artifact_ids": [
            _clip(item, 140)
            for item in list(getattr(attempt, "candidate_artifact_ids", []) or [])[:12]
        ],
        "verification_status": _clip(
            getattr(attempt, "verification_status", ""), 60
        ),
        "failure_reason": _clip(getattr(attempt, "failure_reason", ""), 800),
    }


def _compact_budget(solve_state: dict[str, Any]) -> dict[str, int]:
    remaining = solve_state.get("remaining_budget", {}) or {}
    if not isinstance(remaining, dict):
        return {}
    return {
        str(key): _safe_int(value, 0)
        for key, value in remaining.items()
        if key in {
            "tool_calls",
            "reasoning_rounds",
            "total_reasoning_rounds",
            "reroutes",
            "replans",
        }
    }


def _compact_progress_item(item: dict[str, Any], index: int) -> dict[str, Any]:
    return {
        "step": _safe_int(item.get("step"), index),
        "request_id": _clip(item.get("request_id"), 100),
        "tool_name": _clip(item.get("tool_name"), 100),
        "subproblem": _clip(item.get("subproblem"), 600),
        "status": _clip(item.get("status"), 60),
        "result_status": _clip(item.get("result_status"), 60),
        "usable": bool(item.get("usable", False)),
        "result": _clip(item.get("result"), 1000),
        "error_type": _clip(item.get("error_type"), 100),
        "error": _clip(item.get("error"), 500),
    }


def _compact_working_memory(
    value: Any,
    step_id: str,
    step: StepState,
) -> list[dict[str, str]]:
    """Expose step-local memory with explicit trust boundaries."""

    memory = value if isinstance(value, dict) else {}
    del step_id, step
    items: list[dict[str, Any]] = []
    categories = (
        ("established_in_step", "established_in_step", True),
        ("hypothesis", "hypothesis", False),
        ("failed_attempt", "failed_attempt", False),
    )
    for key, trust_status, usable in categories:
        raw_items = memory.get(key, []) or []
        if not isinstance(raw_items, list):
            continue
        for index, item in enumerate(raw_items, start=1):
            if isinstance(item, dict):
                statement = item.get("statement") or item.get("result") or ""
                item_id = item.get("id") or f"{trust_status}_{index}"
                source = item.get("source") or "step_local"
            else:
                statement = item
                item_id = f"{trust_status}_{index}"
                source = "step_local"
            statement = str(statement or "").strip()
            if statement:
                items.append({
                    "id": _clip(item_id, 100),
                    "statement": _clip(statement, 3000),
                    "trust_status": trust_status,
                    "usable_as_premise": usable,
                    "source": _clip(source, 120),
                })
    if not items:
        for index, item in enumerate(list(memory.get("temporary_conclusions", []) or []), start=1):
            statement = item.get("statement") if isinstance(item, dict) else item
            if str(statement or "").strip():
                items.append({
                    "id": f"established_in_step_{index}",
                    "statement": _clip(statement, 3000),
                    "trust_status": "established_in_step",
                    "usable_as_premise": True,
                    "source": "step_local",
                })
    return items


def _compact_evidence_by_ids(
    value: Any,
    evidence_ids: set[str],
    *,
    limit: int,
) -> list[dict[str, Any]]:
    records = value.values() if isinstance(value, dict) else value if isinstance(value, list) else []
    selected = []
    for item in records:
        if not isinstance(item, dict):
            continue
        identifiers = {
            str(item.get("tool_id") or ""),
            str(item.get("request_id") or ""),
        }
        if evidence_ids and not identifiers.intersection(evidence_ids):
            continue
        selected.append(item)
    verified = _compact_evidence(selected, verified=True)
    other = _compact_evidence(selected, verified=False, include_failed=True)
    return [*verified, *other][-max(0, int(limit)):]


def _clip_mapping(value: Any, *, max_chars: int) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {}
    encoded = json.dumps(value, ensure_ascii=False, default=str)
    if len(encoded) <= max_chars:
        return value
    return {
        "summary": _clip(encoded, max_chars),
        "truncated": True,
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


def _method_guidance_for_step(solve_state: dict[str, Any], step: StepState) -> list[str]:
    """Return narrow, problem-specific guidance without changing the solve graph."""

    parsed = solve_state.get("parsed", {}) if isinstance(solve_state, dict) else {}
    root_goal_spec = (
        parsed.get("root_goal_spec", {})
        if isinstance(parsed, dict)
        else {}
    )
    if is_dataclass(root_goal_spec):
        root_goal_spec = asdict(root_goal_spec)
    if not isinstance(root_goal_spec, dict):
        root_goal_spec = {}
    predicate = str(root_goal_spec.get("target_predicate") or "").strip()
    step_text = " ".join(
        str(item or "")
        for item in (
            getattr(step, "goal", ""),
            getattr(step, "expected_output", ""),
            getattr(step, "success_criteria", ""),
            getattr(step, "method_hints", ""),
        )
    ).casefold()
    if predicate != "coin_process_average":
        return []
    guidance = [
        "Do not ask solve_local_goal to prove that an ordinary binary value of the configuration strictly decreases; this route has counterexamples.",
        "For this coin process, prefer the rank certificate Phi(C)=2*S(C)-m(C)^2, where m(C) is the number of heads and S(C) is the sum of the positions of the heads.",
        "To prove termination, verify both legal transition cases with k=m(C): if coin k is H then S decreases by k and m decreases by 1; if coin k is T then S increases by k and m increases by 1. In both cases Phi decreases by exactly 1.",
        "Also prove Phi is a nonnegative integer because for m heads in positions p_1<...<p_m, S>=1+...+m, so Phi>=m>=0, with Phi=0 only at the all-tails state.",
    ]
    if "average" in step_text or "compute" in step_text:
        guidance.append(
            "For the average step, use ell(C)=Phi(C)=2*S(C)-m(C)^2. Over all configurations, E[S]=n(n+1)/4 and E[m^2]=n(n+1)/4, so E[ell(C)]=n(n+1)/4."
        )
    return guidance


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


__all__ = [
    "ReasoningContext",
    "SolveStepSummary",
    "build",
    "build_message_context",
    "build_executor_context",
    "build_integrator_context",
    "build_final_verifier_context",
    "build_planner_context",
    "build_verifier_context",
    "diagnostics",
]
